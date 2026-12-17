"""Generate reproducible unit-cube meshes on demand inside the OF12 environment."""
import json, re, shutil, subprocess, tempfile, os
from pathlib import Path

FIELDS=('points','faces','owner','neighbour','boundary')
RECIPE_VERSION=2
CONTROL='''FoamFile { version 2.0; format ascii; class dictionary; object controlDict; }
application blockMesh;
startFrom startTime; startTime 0; stopAt endTime; endTime 1; deltaT 1;
writeControl timeStep; writeInterval 1; writeFormat ascii; writePrecision 16;
writeCompression off; runTimeModifiable false;
'''

def hex_dict(n):
    return '''FoamFile { version 2.0; format ascii; class dictionary; object blockMeshDict; }
convertToMeters 1;
vertices ((0 0 0) (1 0 0) (1 1 0) (0 1 0) (0 0 1) (1 0 1) (1 1 1) (0 1 1));
blocks (hex (0 1 2 3 4 5 6 7) (%d %d %d) simpleGrading (1 1 1));
edges ();
boundary
(
 xmin { type patch; faces ((0 4 7 3)); }
 xmax { type patch; faces ((1 2 6 5)); }
 ymin { type patch; faces ((0 1 5 4)); }
 ymax { type patch; faces ((3 7 6 2)); }
 zmin { type patch; faces ((0 3 2 1)); }
 zmax { type patch; faces ((4 5 6 7)); }
);
mergePatchPairs ();
''' % (n,n,n)

def gmsh_geo(n):
    h=1/n
    return f'''SetFactory("OpenCASCADE");
Box(1) = {{0, 0, 0, 1, 1, 1}};
Mesh.MeshSizeMin = {h:.17g};
Mesh.MeshSizeMax = {h:.17g};
Mesh.MeshSizeFromCurvature = 0;
Mesh.Algorithm = 6;
Mesh.Algorithm3D = 1;
Mesh.ElementOrder = 1;
Mesh.Optimize = 1;
Mesh.MshFileVersion = 2.2;
Mesh.Binary = 0;
General.NumThreads = 1;
''' + ''.join(f'Physical Surface("side{i}", {100+i}) = {{{i}}};\n' for i in range(1,7)) + 'Physical Volume("domain", 201) = {1};\n'

def command(case, argv, logfile, nonfatal=False):
    print('\n$ '+' '.join(argv),flush=True)
    lines=[]
    with (case/logfile).open('w') as log:
        with subprocess.Popen(argv,cwd=case,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',bufsize=1) as proc:
            for line in proc.stdout:
                log.write(line); lines.append(line); print(line,end='',flush=True)
            code=proc.wait()
    text=''.join(lines)
    if not nonfatal and ('FOAM FATAL' in text or code):
        raise RuntimeError(f'{argv[0]} failed ({code}); see {case/logfile}')
    if nonfatal and (code or 'FOAM FATAL' in text):
        print('checkMesh exit',code,'(diagnostic only)')
    return text

def strip_zones(mesh):
    # Temporary single-region cube only. Its source uses select all.
    for kind in ('cellZones','pointZones','faceZones'):
        for ext in ('','.gz'):
            p=mesh/(kind+ext)
            if p.is_file():
                p.unlink()
                print('Removed unused zone:',p.name)

def complete(path):
    return all((path/f).is_file() or (path/(f+'.gz')).is_file() for f in FIELDS)

def generate(cache, family, level, resolution):
    n=int(resolution)
    if family not in ('orthogonal','unstructured_tet','polyhedral') or n<2: raise ValueError('Unsupported mesh recipe')
    cache=Path(cache); parent=cache/family; parent.mkdir(parents=True,exist_ok=True)
    dest=parent/level
    spec={'recipe_version':RECIPE_VERSION,'family':family,'resolution':n,'openfoam':os.environ.get('WM_PROJECT_VERSION'),'dual_angle':30 if family=='polyhedral' else None}
    if family!='orthogonal':
        spec['gmsh_version']=subprocess.check_output(['gmsh','-version'],stderr=subprocess.STDOUT,text=True).strip()
    spec['build']=os.environ.get('WM_OPTIONS','')
    if dest.exists():
        try:
            info=json.loads((dest/'mesh_info.json').read_text())
            if (complete(dest/'polyMesh') and (dest/'log.checkMesh').is_file()
                and info.get('recipe')==spec and info['cells']>0):
                print(f"Using cached {family}/{level}: {info['cells']:,} cells",flush=True)
                return info['cells']
        except (OSError,ValueError,KeyError):
            pass
        print('Incomplete or changed recipe. Rebuilding this level.')
        import time
        dest.rename(parent/('.previous-'+level+'-'+str(time.time_ns())))
    print(f'Generating {family}/{level}, nominal resolution {n}',flush=True)
    # Build in a temporary directory, publish only after successful conversion.
    with tempfile.TemporaryDirectory(prefix=f'.{level}_',dir=parent) as tmp:
        work=Path(tmp); (work/'system').mkdir(); (work/'constant').mkdir()
        (work/'system/controlDict').write_text(CONTROL)
        if family=='orthogonal':
            (work/'system/blockMeshDict').write_text(hex_dict(n))
            command(work,['blockMesh'],'log.blockMesh')
        else:
            (work/'cube.geo').write_text(gmsh_geo(n))
            command(work,['gmsh','cube.geo','-3','-nt','1','-format','msh2','-o','cube.msh'],'log.gmsh')
            command(work,['gmshToFoam','cube.msh'],'log.gmshToFoam')
            strip_zones(work/'constant/polyMesh')
            if family=='polyhedral':
                command(work,['polyDualMesh','30','-overwrite'],'log.polyDualMesh')
        mesh=work/'constant/polyMesh'
        strip_zones(mesh)
        if not complete(mesh): raise RuntimeError('Generator did not write a complete polyMesh')
        log=command(work,['checkMesh','-allGeometry','-allTopology'],'log.checkMesh',nonfatal=True)
        m=re.search(r'^\s*cells:\s*(\d+)',log,re.M)
        if not m:
            import gzip
            header = (open(mesh/'owner','rb') if (mesh/'owner').exists() else gzip.open(mesh/'owner.gz','rb'))
            with header: m=re.search(r'nCells\s*[:=]\s*(\d+)',header.read(65536).decode('latin1'))
        if m:
            actual=int(m.group(1))
        else:
            # Last resort for ASCII meshes whose owner file lacks the nCells note.
            import gzip
            highest=-1
            for name in ('owner','neighbour'):
                stream=open(mesh/name,'rt') if (mesh/name).exists() else gzip.open(mesh/(name+'.gz'),'rt')
                with stream:
                    raw=re.sub(r'/\*.*?\*/|//[^\n]*','',stream.read(),flags=re.S)
                labels=re.search(r'\}\s*\d+\s*\(([^)]*)\)',raw,re.S)
                if not labels: raise RuntimeError('Cannot determine a valid cell count')
                highest=max(highest,max(map(int,labels[1].split()),default=-1))
            actual=highest+1
        if actual<=0 or (family=='orthogonal' and actual!=n**3): raise RuntimeError(f'Unexpected cell count {actual}')
        publish=work/'publish'; publish.mkdir(); out=publish/'polyMesh'; out.mkdir()
        for f in FIELDS:
            p=mesh/f
            if not p.is_file(): p=mesh/(f+'.gz')
            shutil.move(str(p),out/p.name)
        for p in work.glob('log.*'): shutil.copy2(p,publish/p.name)
        for p in (work/'cube.geo',work/'system/blockMeshDict'):
            if p.is_file(): shutil.copy2(p,publish/p.name)
        (publish/'mesh_info.json').write_text(json.dumps({'recipe':spec,'cells':actual},indent=2)+'\n')
        publish.rename(dest)
    print(f'Generated {family}/{level}: {actual:,} actual cells (cached)',flush=True)
    return actual
