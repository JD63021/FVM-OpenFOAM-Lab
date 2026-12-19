# Poisson MMS · MathBridge FVM Lab

**[Download the Windows package · v2.2](https://github.com/JD63021/FVM-OpenFOAM-Lab/raw/refs/heads/Poisson-MMS/downloads/MathBridge_FVM_Lab_v2_2.zip)** · [First experiment](#first-experiment) · [Troubleshooting](#troubleshooting)

How much does the error fall when we halve the cell width? Use the method of manufactured solutions (MMS) to compare an OpenFOAM 12 solution against a known temperature field on a unit cube.

## Installation

Use an x64 Windows PC with virtualization enabled. The app runs inside Ubuntu 24.04 or 22.04 on WSL2 with WSLg for the graphics. Setup checks for OpenFOAM 12, Gmsh, Open MPI and the Python packages in Ubuntu. You need internet access and permission to install missing software. Meshes are generated locally.

1. Download the ZIP above. Right-click it, choose **Extract All**, and open `MathBridge_FVM_Lab_v2`. Keep the files together.
2. Double-click **`INSTALL_WINDOWS.cmd`** from your normal Windows account. Press **Y** to proceed. Review the missing packages and approve installation when prompted.
3. If WSL is new, approve the Windows administrator prompt. Restart if requested. Open Ubuntu once and create a Linux username and password. Run **`INSTALL_WINDOWS.cmd`** again. Linux hides the password as you type.
4. After setup succeeds, open **`START_FVM_LAB.cmd`**. Use this launcher each time you return.

**Optional installation check** — With no other study running, open `VERIFY_CACHE.cmd`. It runs two small polyhedral studies and checks reuse, early stopping and agreement of the error norms. With two or more CPUs it also compares MPI results with and without reconstruction. Look for the final PASS messages.

### If Ubuntu setup has not finished

Version 2.2 fixes WSL exit-code handling. Setup reports success only after the Ubuntu setup command and the Windows launcher configuration succeed. If you have an older ZIP, download and extract v2.2.

If the installer cannot start Ubuntu, open Windows PowerShell:

```powershell
wsl --list --verbose
```

If no compatible Ubuntu distribution is installed, open PowerShell as Administrator and run:

```powershell
wsl --install -d Ubuntu-24.04
```

Restart Windows if requested. Open Ubuntu from Start under your usual Windows account and finish creating your Linux username and password. Verify Ubuntu appears in the list with version 2, then double-click `INSTALL_WINDOWS.cmd` again. If Ubuntu is already installed, try opening it and check the listed distribution name instead of installing it again. For WSL installation errors, see [Microsoft's WSL installation guide](https://learn.microsoft.com/en-us/windows/wsl/install). Keep the PowerShell error output if setup still fails.

## First experiment

Click **Run convergence study** with the defaults. L0, L1 and L2 contain 512, 4,096 and 32,768 hexahedral cells. The cell width halves at each step.

| Control | Initial setting |
| --- | --- |
| Mesh family and finest level | `orthogonal`, L2 |
| Exact solution | `polynomial` |
| Gradient | `Gauss linear` |
| Normal gradient | `corrected` |
| Laplacian | `Gauss linear corrected` |
| Diffusivity and default interpolation | `linear` |
| Linear solver | PCG with GAMG and symmetric Gauss–Seidel |
| MPI ranks | 1 |

**Read the results.** Check that each row converged. Use **Plot errors** to compare the slopes and **Export CSV** to save the table. Second-order behaviour means an error drops by about a factor of four each time the cell width halves. Check each norm separately.

**Change one setting at a time.** Repeat with `polyhedral`. Keep the same mesh and change the gradient to `pointCellsLeastSquares`. Compare the two polyhedral runs. Which error norm changes most? Try `unstructured_tet` next. Use the reported cell counts and effective mesh widths because refinement ratios can differ between families.

## What the code measures

The default experiment solves $-\nabla^2 T = 6$ on the unit cube. It sets boundary values from the exact field

$$
T=x(1-x)+y(1-y)+z(1-z)+\frac{x^4-6x^2y^2+y^4}{4}.
$$

The program compares values at cell centres. L1 is the volume-weighted mean absolute error, L2 is the volume-weighted root mean square error, and Linf is the maximum absolute error. The effective width is $h=(V/N)^{1/3}$ for total volume $V$ and cell count $N$. For adjacent converged meshes the observed order is

$$
q=\frac{\log(E_{\mathrm{coarse}}/E_{\mathrm{fine}})}{\log(h_{\mathrm{coarse}}/h_{\mathrm{fine}})}.
$$

A solver can converge on an individual mesh while the spatial error still falls slowly with refinement. Compare the orders across the mesh sequence.

## Repeating a study

- **Timings** separates mesh generation and quality checks, geometry and setup, decomposition, solve and postprocessing. The cache reuses geometry and partitions for the same mesh and rank count. Raising the finest level generates only missing meshes. Each study solves its selected levels again.
- **Clear cache** preserves completed runs. Large meshes and saved runs can use considerable memory and disk space. Start at L2.
- **Reconstruct MPI fields for ParaView** creates global output for viewing. With reconstruction off, the program calculates errors directly from processor fields.
- **Open results** shows the cases, `settings.json`, `study.log` and `convergence.csv`. The Windows launcher `RUN_FROM_CMD.cmd` repeats the last GUI run settings, or uses defaults on a new installation.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Setup cannot find Ubuntu | Run `wsl -l -v` in Windows. The installer checks Ubuntu-24.04, Ubuntu-22.04 and Ubuntu, in that order. Check for WSL version 2. |
| No GUI appears | Run `wsl --update` in Windows, save any open Linux work and restart WSL. Rerun setup. |
| A mesh check fails | The app logs the diagnostic and continues if the mesh is usable. Review `log.checkMesh` before interpreting the results. |
| A rate is blank | The first level has no comparison. Later levels need two adjacent converged results. Inspect solver residuals and the field change. |
| You need help with a run | Use **Copy log** or **Save log as**. The latest log is also saved to `MathBridge_v2_latest.txt` on the Windows Desktop when accessible. Remove personal paths before sharing publicly. |

[Source and launchers](MathBridge_FVM_Lab_v2/) · [Additional setup notes](MathBridge_FVM_Lab_v2/README.txt) · [All labs](https://github.com/JD63021/FVM-OpenFOAM-Lab)

Windows ZIP SHA-256  
`44c459149424f8ff57299815c80dcf84b9d3eaf26bd77ef9590777ea516c581e`
