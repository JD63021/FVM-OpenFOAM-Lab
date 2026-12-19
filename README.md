# FVM OpenFOAM Lab

Hands-on finite volume exercises from **MathBridge**. Each lab has its own branch with the code, a download and a short experiment.

## Lab 1 · Poisson equation on a unit cube

What happens to the numerical error when we halve the cell width? Solve a problem with a known exact solution, measure the order of convergence and compare hexahedral, tetrahedral and polyhedral meshes.

**[Download the Windows package · v2.2](https://github.com/JD63021/FVM-OpenFOAM-Lab/raw/refs/heads/Poisson-MMS/downloads/MathBridge_FVM_Lab_v2_2.zip)** · **[Installation and lab instructions](https://github.com/JD63021/FVM-OpenFOAM-Lab/tree/Poisson-MMS#installation)**

1. Extract the ZIP. Open the folder named `MathBridge_FVM_Lab_v2` and run `INSTALL_WINDOWS.cmd`.
2. Approve installation of missing dependencies. On a first-time WSL installation, restart Windows if requested, open Ubuntu and finish creating your Linux username and password, then run the installer again.
3. Open `START_FVM_LAB.cmd` and click **Run convergence study**. Keep the default orthogonal mesh for your first run.

The Windows x64 package runs OpenFOAM 12 inside Ubuntu on WSL2 with WSLg. Internet access is required for missing packages. Use the download above for the app. The main branch contains this lab index.
