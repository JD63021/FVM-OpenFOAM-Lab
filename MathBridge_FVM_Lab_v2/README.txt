MathBridge FVM Lab 2.2 | Windows student edition
==============================================

INSTALL
Extract the whole folder onto a local drive. Keep the launchers together.
Double-click INSTALL_WINDOWS.cmd from your normal Windows account.
Choose Y to install v2. Review the list of missing packages and approve downloads.
For a new WSL installation, Windows may request administrator approval. Restart
if requested. Open Ubuntu once, create your Linux username and password, then
run INSTALL_WINDOWS.cmd again. The Linux sudo password is invisible when typed.
Use Windows PowerShell to check the registered distributions:
    wsl --list --verbose
If Ubuntu is absent and the automatic WSL setup failed, run PowerShell as
Administrator and use:
    wsl --install -d Ubuntu-24.04
Complete Ubuntu initialization under your normal Windows account. Make sure
the distribution is listed with version 2 before repeating the MathBridge
setup. If the Windows installation fails, retain the complete error message.
The corrected v2.2 launcher checks that WSL returned exactly zero before
reporting success. Both positive and negative error codes indicate failure.
After setup, open START_FVM_LAB.cmd. Create a shortcut to this file if desired.
RUN_FROM_CMD.cmd runs the last v2 GUI configuration or the default if none exists.

Target: Windows x64 with WSL2, hardware virtualization, WSLg and Ubuntu 24.04
or 22.04. Setup looks for Ubuntu-24.04, Ubuntu-22.04, then Ubuntu. These are WSL
registration names. For a custom distribution name, use a standard registration
or adapt the CMD scripts. For WSL1, follow the conversion prompt. If Linux GUI
apps fail, run wsl --update in Windows, close other Linux work and restart WSL.
Internet and sudo access are needed for missing packages. Some managed PCs
restrict WSL or installation. Packages are shared inside the chosen distribution.
No Windows Python, Gmsh or FreeCAD installation is required.

FIRST VERIFICATION
Run VERIFY_CACHE.cmd with other v2 studies closed. This starts two small
polyhedral L0-L1 studies, using two ranks if available. The second one requests
reconstruction. It checks for early termination, geometry and partition reuse,
and matching norms. Inspect the final PASS messages. Both studies are retained.
One CPU permits a serial check only. Verification does not change GUI settings.
This is a local functional check, not proof of spatial accuracy for every scheme.

TEACHING EXERCISE
Start with the default orthogonal L0-L2 study, polynomial solution, Gauss linear
gradient and corrected normal gradient. Compare the error norms across levels.
Switch to polyhedral L0-L2 and run again. Then change only the gradient to
pointCellsLeastSquares. Compare the two polyhedral runs using Export CSV and
Timings. Select L3 to add one mesh.
Previously selected levels are solved afresh so every row uses the same scheme.
Seeding the new version starts a fresh cache. It does not modify v1.

Mesh families: hex blockMesh N=8,16,32,64,96. Gmsh unstructured tet N=8,16,32,64.
Dual polyhedral N=8,16,32,64,110. N controls the precursor spacing 1/N.
Actual counts vary by Gmsh version. Generation is serial and the largest dual
mesh can require many GB of memory. On small machines stay with L2.
The single-region conversion removes unused Gmsh zones before and after
dualization. checkMesh is diagnostic. Review warnings in log.checkMesh and CSV.
Unusable meshes, missing fields, invalid volumes or solver errors are reported.

Poisson problem on the unit cube with fixed values from the exact solution.
Polynomial T=x(1-x)+y(1-y)+z(1-z)+(x^4-6x^2 y^2+y^4)/4, -laplacian(T)=6.
Sine T=sin(pi*x)sin(pi*y)sin(pi*z), source=3*pi^2*T_exact. This optional
mode uses a coded source that OpenFOAM can compile separately for each case.
The default polynomial uses the installed solver with no custom compilation.
Absolute L1 and L2 are volume-weighted at cell centres. Linf is max |error|.
h=(sum(V)/Ncells)^(1/3). Rates are log error ratios divided by log h ratios.
Unconverged or missing adjacent pairs do not receive a rate. With auto-stop,
SIMPLE residualControl uses T's absolute tolerance. A separate final check
verifies the last residuals and change between the last two saved solutions.
If convergence fails, inspect logs, raise the cap or disable automatic stopping.

STORAGE AND TIMING
v2 lives in ~/.local/share/mathbridge-fvm-lab-v2/ within the chosen Ubuntu.
Each run has native OpenFOAM cases, per-run study.log, settings.json and
convergence.csv. Use Open results or Save log as. The Desktop log is
MathBridge_v2_latest.txt when accessible, including redirected desktops.
A Linux latest.txt is always attempted. New runs replace the latest log.
Clear cache requires confirmation and preserves saved runs. Results include
their own mesh copies and take disk space independently of the cache.
The first use of each mesh stores quality diagnostics, centre/volume fields,
reference values and boundary conditions. Scotch partitions use mesh content,
rank count and decomposition settings. A changed MMS can use only the fields
phase of decomposePar. Cache hits still require file copying and validation.
Times are wall seconds. Partition time includes restoring processor files.
Mesh time includes the geometry quality audit. Setup includes copying the
case and loading initial fields. Postprocessing includes any reconstruction.
Without reconstruction, norms use each rank's cellProcAddressing and T.
For unified ParaView fields enable reconstruction before running. Serial
cases always have global fields. Keep WSL running until a study finishes.

The v2 installer is independent of the original application. It uses the
distribution's packages. Check and solver logs provide diagnostics if a package
or tool fails. No automatic uninstall or edits to your shell startup files.
