#!/usr/bin/env python3
import csv,json,math,os,re,shutil,subprocess,sys,traceback,tempfile,gzip,hashlib,fcntl
from pathlib import Path
from datetime import datetime
from time import perf_counter
from contextlib import contextmanager
import numpy as np
import generate_meshes as gm
ROOT=Path(__file__).resolve().parent
DATA=ROOT.parent
CACHE=DATA/'cache'
MESHES=CACHE/'meshes'
RECIPES=json.loads((ROOT/'mesh_manifest.json').read_text())['families']
FLOAT = r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'


def read_foam(path):
    if not path.exists():
        path = path.with_name(path.name + '.gz')
    if path.suffix == '.gz':
        with gzip.open(path, 'rt') as f: text = f.read()
    else: text = path.read_text()
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)


def foam_header(name, cls='dictionary'):
    return ('FoamFile\n{\n    version 2.0;\n    format ascii;\n'
            f'    class {cls};\n    object {name};\n}}\n\n')


def write_dict(path, body, cls='dictionary'):
    path.write_text(foam_header(path.name, cls) + body + '\n')


def field_values(text, key, n, vector=False):
    """Read ASCII uniform or nonuniform scalar/vector OpenFOAM entry."""
    m = re.search(r'(?<![\w])' + re.escape(key) + r'\s+(uniform|nonuniform)\s+', text)
    if not m: raise ValueError(f'Missing {key}')
    tail = text[m.end():]
    pattern = (r'\(\s*('+FLOAT+r')\s+('+FLOAT+r')\s+('+FLOAT+r')\s*\)') if vector else FLOAT
    if m.group(1) == 'uniform':
        a = re.match(pattern, tail)
        if not a: raise ValueError(f'Bad uniform {key}')
        value = tuple(map(float,a.groups())) if vector else float(a.group())
        return [value]*n
    a = re.match(r'(?:List<\w+>\s+)?(\d+)\s*\(', tail)
    if not a or int(a.group(1)) != n: raise ValueError(f'Unexpected list size for {key}, expected {n}')
    body = tail[a.end():].split(';',1)[0]
    values = re.findall(pattern,body)
    if len(values)!=n: raise ValueError(f'{key}: parsed {len(values)}, expected {n}')
    return [tuple(map(float,v)) for v in values] if vector else list(map(float,values))


def patches(path):
    text = read_foam(path)
    # Strip FoamFile header; physical patches in this kit have flat dictionaries.
    text = re.sub(r'FoamFile\s*\{[^}]*\}', '', text, count=1)
    result = []
    for name, body in re.findall(r'([\w.:-]+)\s*\{([^{}]*)\}', text):
        count = re.search(r'\bnFaces\s+(\d+)\s*;', body)
        kind = re.search(r'\btype\s+(\w+)\s*;', body)
        if not count or not kind: raise ValueError(f'Bad boundary patch {name}')
        if kind.group(1) not in ('patch','wall'):
            raise ValueError(f'Unsupported patch type {kind.group(1)}: {name}; expected cube walls/patches')
        result.append((name,int(count.group(1))))
    if not result: raise ValueError('No boundary patches')
    return result


def exact(c, mms):
    x,y,z=c
    if mms=='sine': return math.sin(math.pi*x)*math.sin(math.pi*y)*math.sin(math.pi*z)
    return x*(1-x)+y*(1-y)+z*(1-z)+(x**4-6*x*x*y*y+y**4)/4


def scalar_list(values):
    return 'nonuniform List<scalar>\n'+str(len(values))+'\n(\n'+'\n'.join(f'{v:.17g}' for v in values)+'\n)'


def field_body(values, bc):
    inside = 'uniform 0' if values is None else scalar_list(values)
    return 'dimensions [0 0 0 0 0 0 0];\ninternalField '+inside+';\nboundaryField\n{\n'+''.join(
        f'    {name}\n    {{\n        type fixedValue;\n        value {val};\n    }}\n' for name,val in bc.items())+'}\n'


def command(case, argv, log, live=True, fatal=True):
    print('\n$ '+' '.join(map(str,argv)),flush=True)
    with (case/log).open('w') as out:
        with subprocess.Popen(argv, cwd=case, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors='replace', bufsize=1) as p:
            for line in p.stdout:
                out.write(line)
                if live: print(line,end='',flush=True)
            code=p.wait()
    content=(case/log).read_text(errors='replace')
    if fatal and (code or 'FOAM FATAL' in content):
        if not live: print(content[-3200:])
        raise RuntimeError(f'{argv[0]} failed (exit {code}); see {case/log}')
    return code,content


def setup(case, family, level, mms):
    for folder in ('0','constant','system'): (case/folder).mkdir(parents=True,exist_ok=True)
    clone(MESHES/family/level/'polyMesh',case/'constant/polyMesh')
    (case/'view.foam').touch()
    write_dict(case/'system/controlDict',f'''application laplacianFoam;
startFrom startTime;
startTime 0;
stopAt endTime;
endTime {OUTER_ITERATIONS};
deltaT 1;
writeControl timeStep;
writeInterval 1;
purgeWrite 2;
writeFormat ascii;
writePrecision 16;
writeCompression off;
timeFormat general;
timePrecision 10;
runTimeModifiable false;
libs ("libfvModels.so");
''')
    write_dict(case/'system/fvSchemes',f'''ddtSchemes {{ default steadyState; }}
gradSchemes {{ default {GRAD_SCHEME}; }}
divSchemes {{ default none; }}
laplacianSchemes {{ default Gauss {DIFFUSIVITY_INTERPOLATION} {SNGRAD_SCHEME}; }}
interpolationSchemes {{ default {INTERPOLATION_SCHEME}; }}
snGradSchemes {{ default {SNGRAD_SCHEME}; }}
''')
    write_dict(case/'system/fvSolution',f'''solvers
{{
    T
    {{
        solver PCG;
        {preconditioner()}
        tolerance {LINEAR_TOL};
        relTol {LINEAR_REL_TOL};
        maxIter {MAX_LINEAR_ITERATIONS};
    }}
}}
SIMPLE {{ nNonOrthogonalCorrectors {NONORTH_CORRECTORS}; {stop_entry()} }}
''')
    write_dict(case/'constant/physicalProperties','DT [0 2 -1 0 0 0 0] 1;')
    if mms=='polynomial':
        write_dict(case/'constant/fvModels','''manufacturedSource
{
    type semiImplicitSource;
    select all;
    volumeMode specific;
    sources
    {
        T { explicit 6; implicit 0; }
    }
}''')
    else:
        write_dict(case/'constant/fvModels','''manufacturedSource
{
    type coded;
    select all;
    field T;
    codeAddSup
    #{
        const scalar pi = 3.14159265358979323846;
        const vectorField& centres = mesh().C().primitiveField();
        const scalarField& volumes = mesh().V();
        scalarField& rhs = eqn.source();
        forAll(rhs, celli)
        {
            const vector& c = centres[celli];
            const scalar s = 3*pi*pi*sin(pi*c.x())*sin(pi*c.y())*sin(pi*c.z());
            rhs[celli] -= s*volumes[celli];
        }
    #};
}''')

def numeric_times(case):
    result=[]
    for p in case.iterdir():
        if p.is_dir() and re.fullmatch(FLOAT,p.name) and float(p.name)>0 and (p/'T').exists():
            result.append(p)
    return sorted(result,key=lambda p:float(p.name))



def initial_fields(case,n,mms):
    ctext=read_foam(case/'0/C')
    centres=field_values(ctext,'internalField',n,True)
    volumes=field_values(read_foam(case/'0/Vc' if (case/'0/Vc').is_file() else case/'0/V'),'internalField',n)
    if not all(math.isfinite(v) and v>0 for v in volumes): raise ValueError('Invalid cell volumes; cannot compute meaningful norms')
    if not math.isclose(math.fsum(volumes),1,rel_tol=1e-8,abs_tol=1e-8): raise ValueError('Expected a unit-volume cube')
    if any(not all(math.isfinite(x) and -1e-8<=x<=1+1e-8 for x in c) for c in centres): raise ValueError('Cell centres not in unit cube')
    bc={}
    for name,nf in patches(case/'constant/polyMesh/boundary'):
        if mms=='sine' or not nf: bc[name]='uniform 0'; continue
        block=re.search(r'(?<![\w.:-])'+re.escape(name)+r'\s*\{([^{}]*)\}',ctext)
        if not block: raise ValueError(f'C has no patch {name}')
        face_centres=field_values(block.group(1),'value',nf,True)
        if any(not all(-1e-8<=x<=1+1e-8 for x in c) or not any(abs(x)<1e-8 or abs(x-1)<1e-8 for x in c) for c in face_centres):
            raise ValueError(f'C boundary centres are not on the unit cube: {name}')
        bc[name]=scalar_list([exact(c,mms) for c in face_centres])
    ref=np.array([exact(c,mms) for c in centres])
    write_dict(case/'0/T',field_body(None,bc),'volScalarField')
    return ref,np.asarray(volumes)

def report(run, rows):
    previous={}
    for r in rows:
        p=previous.get(r['family'])
        if p and p['h']>r['h'] and int(r['level'][1:]) == int(p['level'][1:])+1 and p['converged'] and r['converged']:
            for k in ('L1','L2','Linf'):
                if p[k]>0 and r[k]>0:
                    r['q_'+k]=math.log(p[k]/r[k])/math.log(p['h']/r['h'])
        previous[r['family']]=r
    if not rows: return
    with (run/'convergence.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print('\n'+'='*113)
    print(f"{'family':16} {'level':5} {'cells':>7} {'h':>10} {'L1':>12} {'L2':>12} {'Linf':>12} {'q1':>7} {'q2':>7} {'qinf':>7} {'conv':>5}")
    for r in rows:
        qs=['-' if r['q_'+k]=='' else f"{r['q_'+k]:.3f}" for k in ('L1','L2','Linf')]
        print(f"{r['family']:16} {r['level']:5} {r['cells']:7d} {r['h']:10.5g} {r['L1']:12.5e} {r['L2']:12.5e} {r['Linf']:12.5e} {qs[0]:>7} {qs[1]:>7} {qs[2]:>7} {str(r['converged']):>5}")
    print('CSV:',run/'convergence.csv')


DEFAULTS=dict(family='orthogonal',max_level=2,mms='polynomial',
    GRAD_SCHEME='Gauss linear',SNGRAD_SCHEME='corrected',
    DIFFUSIVITY_INTERPOLATION='linear',INTERPOLATION_SCHEME='linear',
    MPI_RANKS=1, LINEAR_PRECONDITIONER='GAMG', GAMG_SMOOTHER='symGaussSeidel',
    LINEAR_TOL=1e-13,LINEAR_REL_TOL=0.0,MAX_LINEAR_ITERATIONS=3000,
    OUTER_ITERATIONS=30,NONORTH_CORRECTORS=1,AUTO_STOP=True,RECONSTRUCT=False,
    OUTER_RESIDUAL_TOL=1e-12,FIELD_CHANGE_TOL=1e-11)

def preconditioner():
    if LINEAR_PRECONDITIONER=='DIC': return 'preconditioner DIC;'
    return f"""preconditioner
        {{
            preconditioner GAMG;
            smoother {GAMG_SMOOTHER};
            nVcycles 1;
            nPreSweeps 2;
            nPostSweeps 2;
            nFinestSweeps 2;
            cacheAgglomeration true;
            nCellsInCoarsestLevel 10;
            directSolveCoarsest true;
            scaleCorrection false;
            tolerance {LINEAR_TOL};
            relTol 0;
        }}"""

def stop_entry():
    # Stop only when the first T solve of a pass is already at linear tolerance.
    return f'residualControl {{ T {LINEAR_TOL}; }}' if AUTO_STOP else ''

@contextmanager
def exclusive():
    with (DATA/'study.lock').open('a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError('Another study is running. Wait for it to finish.')
        yield

def clear_cache():
    with exclusive():
        if CACHE.is_symlink(): raise RuntimeError('Unexpected cache link')
        if CACHE.is_dir(): shutil.rmtree(CACHE)

def clone(src,dst):
    # Independent case files. Never share writable inodes with the cache.
    dst.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run(['cp','-a','--reflink=auto','-T',str(src),str(dst)],check=True)

@contextmanager
def publish(dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix='.build-') as d:
        staging=Path(d)/'new'
        staging.mkdir()
        yield staging
        staging.rename(dest)

def fingerprint(folder):
    digest=hashlib.sha256()
    for f in sorted(folder.iterdir()):
        if not f.is_file(): continue
        digest.update(f.name.encode())
        with f.open('rb') as fp:
            for b in iter(lambda: fp.read(1048576),b''): digest.update(b)
    digest.update((folder.parent/'mesh_info.json').read_bytes())
    return digest.hexdigest()

def geometry(case,base,n):
    raw=base/'geometry'
    hit=raw.exists()
    if not hit:
        command(case,['foamPostProcess','-funcs','(writeCellCentres writeCellVolumes)','-time','0'],'log.geometry',False)
        vol='Vc' if (case/'0/Vc').exists() else 'V'
        if not all((case/'0'/f).is_file() for f in ('C',vol)): raise RuntimeError('Missing geometry output')
        with publish(raw) as stage:
            for name in ('C',vol): clone(case/'0'/name,stage/name)
            clone(case/'log.geometry',stage/'log.geometry')
        for f in ('C','Cx','Cy','Cz',vol): (case/'0'/f).unlink(missing_ok=True)
    else: clone(raw/'log.geometry',case/'log.geometry')
    initial=base/('initial-'+mms)
    reuse=initial.exists()
    if not reuse:
        for f in ('C','Vc','V'):
            if (raw/f).exists(): clone(raw/f,case/'0'/f)
        ref,volume=initial_fields(case,n,mms)
        with publish(initial) as stage:
            np.save(stage/'reference.npy',ref)
            np.save(stage/'volume.npy',volume)
            clone(case/'0/T',stage/'T')
        for f in ('C','Vc','V'): (case/'0'/f).unlink(missing_ok=True)
    else: clone(initial/'T',case/'0/T')
    print('Geometry:', 'HIT' if hit else 'BUILT', '| initial fields:', 'HIT' if reuse else 'BUILT')
    return hit,reuse,np.load(initial/'reference.npy',mmap_mode='r'),np.load(initial/'volume.npy',mmap_mode='r')

def address(path):
    raw=read_foam(path)
    m=re.search(r'\}\s*(\d+)\s*\(([^)]*)\)',raw,re.S)
    if not m: raise ValueError('Unreadable cell addressing: '+str(path))
    vals=np.fromstring(m[2],sep=' ',dtype=np.int64)
    if vals.size!=int(m[1]): raise ValueError('Incomplete processor addressing')
    return vals

def partition(case,base,n):
    if MPI_RANKS==1: return 'serial'
    d=case/'system/decomposeParDict'
    write_dict(d,f'numberOfSubdomains {MPI_RANKS};\nmethod scotch;')
    key=hashlib.sha256(d.read_bytes()).hexdigest()[:12]
    part=base/f'scotch-{MPI_RANKS}-{key}'
    temps=part/('initial-'+mms)
    labels=[f'processor{i}' for i in range(MPI_RANKS)]
    if not part.exists():
        command(case,['decomposePar'],'log.decomposePar',False)
        with publish(part) as stage:
            seen=np.zeros(n,dtype=bool)
            for lab in labels:
                mesh=case/lab/'constant/polyMesh'
                a=address(mesh/'cellProcAddressing')
                if len(a)==0 or a.min()<0 or a.max()>=n or seen[a].any() or len(np.unique(a))!=len(a):
                    raise ValueError('Invalid or empty partition. Try fewer MPI ranks.')
                seen[a]=True
                clone(mesh,stage/lab/'constant/polyMesh')
                np.save(stage/(lab+'.npy'),a)
                clone(case/lab/'0/T',stage/temps.name/lab/'T')
            if not seen.all(): raise ValueError('MPI addressing does not cover all cells')
        result='built'
    else:
        for lab in labels:
            clone(part/lab,case/lab)
        if temps.exists():
            for lab in labels: clone(temps/lab/'T',case/lab/'0/T')
            result='hit'
        else:
            command(case,['decomposePar','-fields'],'log.fields',False)
            with publish(temps) as stage:
                for lab in labels: clone(case/lab/'0/T',stage/lab/'T')
            result='fields-only'
    print('Partition:',result,'| MPI ranks:',MPI_RANKS)
    return result

def last_residuals(log):
    pairs=re.findall(r'Solving for T,\s*Initial residual\s*=\s*('+FLOAT+r'),\s*Final residual\s*=\s*('+FLOAT+r')',log)
    return tuple(map(float,pairs[-1])) if pairs else (math.inf,math.inf)

def errors(case,n,base,ref,vol,log):
    parallel=MPI_RANKS>1
    times=numeric_times(case/'processor0' if parallel else case)
    if len(times)<2: raise RuntimeError('Need two saved passes. Inspect log.laplacianFoam')
    prev,last=[d.name for d in times[-2:]]
    if float(last)-float(prev)!=1: raise ValueError('Missing preceding pass')
    if parallel and RECONSTRUCT:
        command(case,['reconstructPar','-time',prev+','+last,'-fields','(T)'],'log.reconstructPar',False)
    direct=parallel and not RECONSTRUCT
    if direct:
        key=hashlib.sha256((case/'system/decomposeParDict').read_bytes()).hexdigest()[:12]
        part=base/f'scotch-{MPI_RANKS}-{key}'
    e1=e2=ei=change=0.
    for i in range(MPI_RANKS if direct else 1):
        lab=f'processor{i}'
        root=case/lab if direct else case
        idx=np.load(part/(lab+'.npy')) if direct else slice(None)
        target=ref[idx]
        def load(t):
            a=np.asarray(field_values(read_foam(root/t/'T'),'internalField',len(target)))
            if not np.isfinite(a).all(): raise ValueError('Nonfinite T')
            return a
        t=load(last)
        change=max(change,float(np.max(np.abs(t-load(prev)))))
        delta=t-target
        e1+=float(np.sum(vol[idx]*np.abs(delta)))
        e2+=float(np.sum(vol[idx]*delta**2))
        ei=max(ei,float(np.max(np.abs(delta))))
        if not direct:
            bc=read_foam(case/'0/T').split('boundaryField',1)[1]
            prefix='dimensions [0 0 0 0 0 0 0];\ninternalField '
            write_dict(case/last/'T_exact',prefix+scalar_list(target)+';\nboundaryField'+bc,'volScalarField')
            write_dict(case/last/'T_error',field_body(delta,{k:'uniform 0' for k,_ in patches(case/'constant/polyMesh/boundary')}),'volScalarField')
    initial,final=last_residuals(log)
    ok=initial<=OUTER_RESIDUAL_TOL and final<=1.00001*max(LINEAR_TOL,LINEAR_REL_TOL*initial) and change<=FIELD_CHANGE_TOL
    total=float(vol.sum())
    return dict(h=(total/n)**(1/3),L1=e1/total,L2=math.sqrt(e2/total),Linf=ei,q_L1='',q_L2='',q_Linf='',
        converged=ok,initial_residual=initial,final_residual=final,max_field_change=change,passes=int(float(last)),
        output='rank-local' if direct else 'global')

def study(run,level,resolution):
    case=run/family/level
    times={}
    start=perf_counter()
    def timing(key):
        nonlocal start
        now=perf_counter()
        times[key+'_s']=round(now-start,5)
        start=now
        print(f'  {key} = {times[key+"_s"]:.3f} s')
    path=MESHES/family/level
    before=(path/"mesh_info.json").stat().st_mtime_ns if (path/"mesh_info.json").is_file() else None
    n=gm.generate(MESHES,family,level,resolution)
    cached=before==(path/'mesh_info.json').stat().st_mtime_ns
    timing('mesh_and_quality')
    setup(case,family,level,mms)
    clone(path/'log.checkMesh',case/'log.checkMesh')
    check=(case/'log.checkMesh').read_text(errors='replace')
    failure=re.search(r'Failed\s+(\d+)\s+mesh checks',check)
    status='FAILED_'+failure[1] if failure else 'OK' if 'Mesh OK' in check else 'REVIEW'
    if 'FOAM FATAL' in check: status='ABORTED'
    print('checkMesh:',status,'(diagnostic only)')
    base=CACHE/'prepared'/family/level/fingerprint(path/'polyMesh')
    gh,ih,ref,vol=geometry(case,base,n)
    timing('geometry_and_setup')
    part=partition(case,base,n)
    timing('decomposition')
    argv=['laplacianFoam'] if MPI_RANKS==1 else ['mpirun','--use-hwthread-cpus','-np',str(MPI_RANKS),'laplacianFoam','-parallel']
    _,log=command(case,argv,'log.laplacianFoam')
    timing('solve')
    row=errors(case,n,base,ref,vol,log)
    timing('postprocessing')
    print(f"{family}/{level}: {n:,} cells, {row['passes']} passes, L2={row['L2']:.7e}, converged={row['converged']}")
    if not row['converged']: print('Convergence checks missed. Rates withheld. Try more passes or disable auto-stop to investigate.')
    return dict(family=family,level=level,cells=n,**row,checkMesh=status,mesh_hit=cached,geometry_hit=gh,initial_hit=ih,partition=part,ranks=MPI_RANKS,**times)

def main(settings):
    cfg={k:settings.get(k,v) for k,v in DEFAULTS.items()}
    globals().update(cfg)
    if family not in RECIPES or not 0<=max_level<len(RECIPES[family]): raise ValueError('Invalid levels')
    if not 1<=MPI_RANKS<=len(os.sched_getaffinity(0)) or OUTER_ITERATIONS<2: raise ValueError('Invalid ranks or maximum passes')
    if mms not in ('sine','polynomial'): raise ValueError('Invalid MMS')
    run=DATA/'runs'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    run.mkdir(parents=True)
    print('Run folder:',run)
    print(json.dumps(cfg,indent=2))
    (run/'settings.json').write_text(json.dumps(cfg,indent=2))
    rows=[]; failures=[]
    for level,res,_ in RECIPES[family][:max_level+1]:
        try:
            rows.append(study(run,level,res))
            report(run,rows)
        except Exception as exc:
            traceback.print_exc()
            failures.append(f'{level}: {exc}')
            (run/'failures.txt').write_text('\n'.join(failures))
            if not rows: break
    if failures: return 1
    return 0 if all(r['converged'] for r in rows) else 2

if __name__=='__main__':
    with exclusive():
        sys.exit(main(json.loads(Path(sys.argv[1]).read_text())))
