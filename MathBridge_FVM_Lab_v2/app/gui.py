#!/usr/bin/env python3
"""Small Tk interface for the Poisson MMS backend."""
import csv, json, math, os, queue, signal, subprocess, threading, tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox, filedialog
import shutil,sys
import engine
from windows_log import logfile, winpath
ROOT=Path(__file__).resolve().parent
MANIFEST=json.loads((ROOT/'mesh_manifest.json').read_text())
FAMILIES=MANIFEST['families']
GRADS=['Gauss linear','Gauss cubic','Gauss skewCorrected linear','leastSquares','edgeCellsLeastSquares','pointCellsLeastSquares','cellLimited Gauss linear 1','cellLimited leastSquares 1']
SN=['corrected','orthogonal','uncorrected','limited corrected 0.33','limited corrected 0.5','limited corrected 1','faceCorrected']
INTERP=['linear','midPoint','cubic','skewCorrected linear']
class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('MathBridge FVM Lab 2 — Poisson MMS'); self.geometry(f'{min(1240,self.winfo_screenwidth()-40)}x{min(920,self.winfo_screenheight()-88)}'); self.minsize(780,560)
        style=ttk.Style(self); style.configure('.',font=('DejaVu Sans',11)); style.configure('Treeview',rowheight=28,font=('DejaVu Sans',11)); style.configure('Treeview.Heading',font=('DejaVu Sans',11,'bold'))
        self.process=None; self.events=queue.Queue(); self.runfolder=None; self.rows=[]; self.vars={}; self.protocol('WM_DELETE_WINDOW',self.close)
        ttk.Label(self,text='MathBridge | FVM Numerical Laboratory',font=('DejaVu Sans',20,'bold')).pack(anchor='w',padx=14,pady=(10,0))
        self.logfile=logfile()
        panel=ttk.Frame(self,padding=8); panel.pack(fill='x',padx=10)
        for c in (1,3): panel.columnconfigure(c,weight=1)
        def field(row,col,key,label,default,options=None):
            ttk.Label(panel,text=label).grid(row=row,column=col,sticky='w',padx=4,pady=3)
            v=tk.StringVar(value=str(default)); self.vars[key]=v
            w=ttk.Combobox(panel,textvariable=v,values=options,state='readonly',width=22) if options is not None else ttk.Entry(panel,textvariable=v,width=22)
            w.grid(row=row,column=col+1,sticky='ew',padx=4,pady=3); return w
        first=engine.DEFAULTS['family']
        fam=field(0,0,'family','Mesh family',first,list(FAMILIES)); self.level=field(0,2,'level','Finest level','',[]); fam.bind('<<ComboboxSelected>>',self.levels)
        field(1,0,'mms','Exact solution','polynomial',['polynomial','sine']); field(1,2,'MPI_RANKS','MPI ranks',1,list(range(1,len(os.sched_getaffinity(0))+1)))
        field(2,0,'GRAD_SCHEME','Gradient',engine.DEFAULTS['GRAD_SCHEME'],GRADS); field(2,2,'SNGRAD_SCHEME','Normal gradient','corrected',SN)
        field(3,0,'DIFFUSIVITY_INTERPOLATION','Diffusivity interp.','linear',INTERP); field(3,2,'INTERPOLATION_SCHEME','Default interp.','linear',INTERP)
        field(4,0,'LINEAR_PRECONDITIONER','PCG preconditioner','GAMG',['GAMG','DIC']); field(4,2,'GAMG_SMOOTHER','GAMG smoother','symGaussSeidel',['symGaussSeidel','GaussSeidel'])
        field(5,0,'LINEAR_TOL','Absolute tolerance','1e-13'); field(5,2,'LINEAR_REL_TOL','Relative tolerance','0')
        field(6,0,'OUTER_ITERATIONS','Maximum passes','30'); field(6,2,'NONORTH_CORRECTORS','Extra correctors','1')
        self.auto=tk.BooleanVar(value=True)
        self.rebuild=tk.BooleanVar(value=False)
        ttk.Checkbutton(panel,text="Stop at convergence",variable=self.auto).grid(row=7,column=1,sticky="w")
        ttk.Checkbutton(panel,text="Reconstruct MPI fields for ParaView",variable=self.rebuild).grid(row=7,column=3,sticky="w")
        self.levels(); buttons=ttk.Frame(self); buttons.pack(fill='x',padx=14,pady=6)
        self.runbutton=ttk.Button(buttons,text='Run convergence study',command=self.run); self.runbutton.pack(side='left',padx=3)
        self.stopbutton=ttk.Button(buttons,text='Stop',command=self.stop,state='disabled'); self.stopbutton.pack(side='left',padx=3)
        for label,fn in [('Plot errors',self.plot),('Export CSV',self.export),('Open results',self.open_results)]: ttk.Button(buttons,text=label,command=fn).pack(side='left',padx=3)
        ttk.Button(buttons,text='Clear cache',command=self.clear).pack(side='left',padx=3)
        tools=ttk.Frame(self); tools.pack(fill='x',padx=14)
        for label,fn in [('Copy log',self.copy_log),('Open log',self.open_log),('Save log as…',self.save_log),('Timings',self.timings)]:
            ttk.Button(tools,text=label,command=fn).pack(side='left',padx=3)
        self.status=tk.StringVar(value='Ready. First run generates the selected meshes.'); ttk.Label(self,textvariable=self.status).pack(anchor='w',padx=14)
        panes=ttk.Panedwindow(self,orient='vertical'); panes.pack(fill='both',expand=True,padx=14,pady=8)
        logframe=ttk.Frame(panes); panes.add(logframe,weight=2); self.log=tk.Text(logframe,height=9,wrap='char',font=('DejaVu Sans Mono',10)); scroll=ttk.Scrollbar(logframe,command=self.log.yview); self.log.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); self.log.pack(fill='both',expand=True); self.log.configure(state='disabled')
        tableframe=ttk.Frame(panes); panes.add(tableframe,weight=1); self.cols=('level','cells','h','L1','L2','Linf','q_L1','q_L2','q_Linf','converged'); self.table=ttk.Treeview(tableframe,columns=self.cols,show='headings',height=5)
        for c in self.cols: self.table.heading(c,text=c); self.table.column(c,width=90,minwidth=55,anchor='center')
        bar=ttk.Scrollbar(tableframe,command=self.table.yview); bar.pack(side='right',fill='y'); self.table.configure(yscrollcommand=bar.set)
        xbar=ttk.Scrollbar(tableframe,orient='horizontal',command=self.table.xview); xbar.pack(side='bottom',fill='x'); self.table.configure(xscrollcommand=xbar.set)
        self.table.pack(fill='both',expand=True); self.after(80,self.poll)
    def levels(self,event=None):
        family=self.vars['family'].get(); vals=[]
        for l,resolution,n in FAMILIES[family]:
            if MANIFEST.get('generated'):
                meta=engine.MESHES/family/l/'mesh_info.json'
                if meta.is_file():
                    try: n=json.loads(meta.read_text())['cells']; label=f'{n:,} cells (cached)'
                    except (OSError,ValueError,KeyError): label=f'h nominal=1/{resolution}'
                elif family=='orthogonal': label=f'{int(resolution)**3:,} cells'
                else: label=f'h nominal=1/{resolution}'
            else: label=f'{n:,} cells'
            vals.append(f'{l} — {label}')
        self.level.configure(values=vals); self.vars['level'].set(vals[min(2,len(vals)-1)])
    def run(self):
        if self.process is not None: return
        try:
            cfg={k:v.get() for k,v in self.vars.items() if k!='level'}; cfg['max_level']=self.level.current()
            for k in ('MPI_RANKS','OUTER_ITERATIONS','NONORTH_CORRECTORS'): cfg[k]=int(cfg[k])
            for k in ('LINEAR_TOL','LINEAR_REL_TOL'): cfg[k]=float(cfg[k])
            if not (math.isfinite(cfg['LINEAR_TOL']) and cfg['LINEAR_TOL']>0 and math.isfinite(cfg['LINEAR_REL_TOL']) and 0<=cfg['LINEAR_REL_TOL']<1 and cfg['OUTER_ITERATIONS']>=2 and cfg['NONORTH_CORRECTORS']>=0): raise ValueError('Invalid tolerance or iteration count')
            cfg.update(AUTO_STOP=self.auto.get(),RECONSTRUCT=self.rebuild.get(),OUTER_RESIDUAL_TOL=max(1e-12,cfg['LINEAR_TOL']),FIELD_CHANGE_TOL=1e-11,GAMG_VCYCLES=1)
            if cfg['MPI_RANKS']<1 or cfg['MPI_RANKS']>len(os.sched_getaffinity(0)): raise ValueError('MPI ranks exceed available logical CPUs')
            if cfg['LINEAR_PRECONDITIONER']=='GAMG' and cfg['GAMG_SMOOTHER']=='GaussSeidel' and not messagebox.askyesno('PCG caution','Forward Gauss-Seidel may make the preconditioner nonsymmetric. Continue?'): return
            config=engine.DATA/'gui_settings.json'; config.write_text(json.dumps(cfg,indent=2))
            self.process=subprocess.Popen([sys.executable,'-u',str(ROOT/'runner.py'),str(config)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',bufsize=1,start_new_session=True)
        except Exception as e: messagebox.showerror('Cannot run',str(e)); return
        self.runfolder=None; self.rows=[]; self.table.delete(*self.table.get_children()); self.log.configure(state='normal'); self.log.delete('1.0','end'); self.log.configure(state='disabled'); self.runbutton.configure(state='disabled'); self.stopbutton.configure(state='normal'); self.status.set('Generating missing meshes / running…' if MANIFEST.get('generated') else 'Running…'); proc=self.process
        def worker():
            for line in proc.stdout: self.events.put(('line',line))
            self.events.put(('done',proc.wait()))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        lines=[]; done=None
        for _ in range(500):
            try: kind,val=self.events.get_nowait()
            except queue.Empty: break
            if kind=='line':
                lines.append(val)
                if 'Run folder:' in val: self.runfolder=Path(val.split('Run folder:',1)[1].strip())
            else: done=val
        if lines:
            self.log.configure(state='normal'); self.log.insert('end',''.join(lines)); self.log.see('end'); self.log.configure(state='disabled')
        if done is not None:
            self.process=None; self.runbutton.configure(state='normal'); self.stopbutton.configure(state='disabled'); self.status.set('Completed' if done==0 else f'Run ended with code {done}; inspect log (2 = nonconverged).'); self.read_results()
            old=self.level.current(); self.levels(); self.level.current(old)
        self.after(80,self.poll)
    def stop(self):
        if self.process is None: return
        proc=self.process; self.status.set('Stopping…')
        try: os.killpg(proc.pid,signal.SIGTERM)
        except ProcessLookupError: pass
        def escalate():
            if self.process is proc:
                try: os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError: pass
        self.after(3000,escalate)
    def close(self):
        if self.process is not None:
            if not messagebox.askyesno('Exit','Stop current simulation and exit?'): return
            self.stop(); self.after(3500,self.destroy)
        else: self.destroy()
    def read_results(self):
        if not self.runfolder or not (self.runfolder/'convergence.csv').is_file(): return
        with (self.runfolder/'convergence.csv').open() as f: self.rows=list(csv.DictReader(f))
        for r in self.rows:
            vals=[]
            for c in self.cols:
                val=r.get(c,'')
                if c in ('h','L1','L2','Linf') and val: val=f'{float(val):.4g}'
                elif c.startswith('q_') and val: val=f'{float(val):.3f}'
                vals.append(val)
            self.table.insert('', 'end',values=vals)
    def clear(self):
        if self.process is not None: return messagebox.showwarning('Busy','Stop the current run first.')
        if messagebox.askyesno('Clear v2 cache','Delete all v2 generated meshes, geometry, fields and MPI partitions? Saved runs will remain available.'):
            try:
                engine.clear_cache()
                self.levels()
                self.status.set('Cache cleared. Saved studies retained.')
            except Exception as exc: messagebox.showerror('Cache',str(exc))
    def copy_log(self):
        text=self.log.get('1.0','end-1c')
        if not text: return messagebox.showinfo('Log','Start a run first.')
        try:
            subprocess.run(['clip.exe'],input=text.encode('utf-16le'),timeout=10,check=True)
        except Exception:
            self.clipboard_clear()
            self.clipboard_append(text)
        self.status.set('Log copied')
    def open_log(self):
        if not self.logfile.exists(): return messagebox.showinfo('Log','Start a run first.')
        try: subprocess.Popen(['notepad.exe',winpath(self.logfile)])
        except Exception as exc: messagebox.showinfo('Log',str(self.logfile)+' — '+str(exc))
    def save_log(self):
        dest=filedialog.asksaveasfilename(initialfile='MathBridge_run.txt',defaultextension='.txt',initialdir=str(self.logfile.parent))
        if dest:
            try: Path(dest).write_text(self.log.get('1.0','end-1c'),encoding='utf-8')
            except OSError as exc: messagebox.showerror('Save',str(exc))
    def timings(self):
        if not self.rows: return messagebox.showinfo('Timings','Complete a study first.')
        w=tk.Toplevel(self); w.title('Wall time in seconds')
        cols=['level','mesh_and_quality_s','geometry_and_setup_s','decomposition_s','solve_s','postprocessing_s','passes','partition']
        t=ttk.Treeview(w,columns=cols,show='headings',height=len(self.rows))
        for key,title in zip(cols,['Level','Mesh + QA','Geometry + setup','Partition','Solve','Postprocess','Passes','Partition reuse']):
            t.heading(key,text=title); t.column(key,width=max(64,len(title)*10+12),anchor='center')
        for r in self.rows: t.insert('','end',values=[r[k] for k in cols])
        t.pack(fill='both',expand=True)
    def export(self):
        if not self.rows: return messagebox.showinfo('Results','No completed results to export.')
        dest=filedialog.asksaveasfilename(defaultextension='.csv',initialfile='convergence.csv',filetypes=[('CSV','*.csv')]);
        if dest: shutil.copy2(self.runfolder/'convergence.csv',dest)
    def open_results(self):
        folder=self.runfolder or engine.DATA/'runs'; folder.mkdir(exist_ok=True)
        try: subprocess.Popen(['explorer.exe',subprocess.check_output(['wslpath','-w',str(folder)],text=True).strip()])
        except (OSError,subprocess.CalledProcessError): messagebox.showinfo('Results',str(folder))
    def plot(self):
        if not self.rows: return messagebox.showinfo('Plot','No completed results.')
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg,NavigationToolbar2Tk
        w=tk.Toplevel(self); w.title('Spatial convergence'); w.geometry('850x650'); fig=Figure(figsize=(7,5),dpi=100); ax=fig.add_subplot(111)
        good=[r for r in self.rows if r.get('converged','').lower()=='true']
        if not good: w.destroy(); return messagebox.showinfo('Plot','No converged levels.')
        h=[float(r['h']) for r in good]
        for k in ('L1','L2','Linf'): ax.loglog(h,[float(r[k]) for r in good],'-o',label=k)
        ref=float(good[0]['L2']); ax.loglog(h,[ref*(x/h[0]) for x in h],'--',label='O(h)'); ax.loglog(h,[ref*(x/h[0])**2 for x in h],':',label='O(h²)'); ax.invert_xaxis(); ax.set_xlabel('Effective mesh size h'); ax.set_ylabel('Absolute error'); ax.grid(True,which='both',alpha=.3); ax.legend(); fig.tight_layout(); canvas=FigureCanvasTkAgg(fig,master=w); canvas.draw(); canvas.get_tk_widget().pack(fill='both',expand=True); NavigationToolbar2Tk(canvas,w).update()
if __name__=='__main__':
    import fcntl
    gui_lock=(engine.DATA/'gui.lock').open('a')
    try: fcntl.flock(gui_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: sys.exit('MathBridge v2 is already open.')
    App().mainloop()
