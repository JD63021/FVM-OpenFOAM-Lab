#!/bin/bash
root=$(cd -- "$(dirname -- "$0")" && pwd)
exec env -i HOME="$HOME" USER="$(id -un)" LOGNAME="$(id -un)" TERM=xterm PATH=/usr/local/bin:/usr/bin:/bin LC_ALL=C.UTF-8 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /bin/bash --noprofile --norc -c '
    ulimit -c 0
    root=$1; config=$2; set --
    source /opt/openfoam12/etc/bashrc || exit 1
    [[ $WM_PROJECT_VERSION == 12 ]] || exit 1
    for x in checkMesh foamPostProcess decomposePar reconstructPar laplacianFoam gmsh gmshToFoam blockMesh polyDualMesh mpirun wmake; do
        command -v "$x" >/dev/null || { echo "Missing $x. Run INSTALL_WINDOWS.cmd"; exit 1; }
    done
    if [[ "$config" == --check ]]; then echo "OpenFOAM 12 and mesh commands available"; exit 0; fi
    exec /usr/bin/python3 -u "$root/engine.py" "$config"
' backend "$root" "$1"
