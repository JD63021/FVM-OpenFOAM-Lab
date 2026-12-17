"""Exercise the installed OpenFOAM tools twice without changing user settings."""
from pathlib import Path
import csv,json,math,os,subprocess,sys,tempfile
root=Path(__file__).resolve().parent
ranks=min(2,len(os.sched_getaffinity(0)))
def study(rebuild):
    cfg=json.loads((root/'default.json').read_text())
    cfg.update(family='polyhedral',GRAD_SCHEME='pointCellsLeastSquares',max_level=1,MPI_RANKS=ranks,RECONSTRUCT=rebuild)
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'test.json'
        p.write_text(json.dumps(cfg))
        folder=None
        with subprocess.Popen([sys.executable,'-u',str(root/'runner.py'),str(p)],stdout=subprocess.PIPE,text=True,stderr=subprocess.STDOUT) as proc:
            for line in proc.stdout:
                print(line,end='',flush=True)
                if line.startswith('Run folder:'): folder=Path(line.split(':',1)[1].strip())
            if proc.wait() or not folder: sys.exit('Verification failed. See the last solver messages.')
    with (folder/'convergence.csv').open() as f: return list(csv.DictReader(f))
a,b=study(False),study(True)
if len(a)!=2 or len(b)!=2: sys.exit('Missing refinement levels')
for r,q in zip(a,b):
    if any(q[k]!='True' for k in ('mesh_hit','geometry_hit','initial_hit','converged')): sys.exit('Cache or convergence check failed')
    if ranks>1 and q['partition']!='hit': sys.exit('Partition was not reused')
    if not all(math.isclose(float(r[k]),float(q[k]),rel_tol=1e-7,abs_tol=1e-12) for k in ('L1','L2','Linf','h')):
        sys.exit('Error norms disagree. Inspect both CSV files.')
    if max(int(q['passes']),int(r['passes']))>=30: sys.exit('Early stopping was not observed. Inspect solver logs.')
print('PASS: polyhedral L0 and L1, cache reuse, early stop and matching errors.')
print('PASS: MPI partition reused and reconstruction cross-checked.' if ranks>1 else 'One CPU available. MPI was not tested.')
