#!/bin/bash
set -eo pipefail
cd -- "$(dirname -- "$0")"
source /etc/os-release
[[ $ID == ubuntu && ($VERSION_ID == 22.04 || $VERSION_ID == 24.04) ]] || exit 1
[[ $1 == probe ]] && exit 0
[[ $1 == install ]] || exit 2
if ! grep -qiE 'microsoft-standard|wsl2' /proc/sys/kernel/osrelease; then
    echo "WSL2 required. In Windows use wsl --set-version $WSL_DISTRO_NAME 2 and repeat setup."; exit 1
fi
[[ $(id -u) != 0 ]] || { echo 'Create and use a normal Ubuntu account with sudo access first.'; exit 1; }
[[ $(uname -m) == x86_64 ]] || { echo 'This edition targets x64 Ubuntu.'; exit 1; }
sha256sum -c SHA256SUMS
base="$HOME/.local/share/mathbridge-fvm-lab-v2"
mkdir -p "$base"
for key in gui study runner; do
    exec {fd}>"$base/$key.lock"
    flock -n "$fd" || { echo 'Close v2 and finish active studies before updating.'; exit 1; }
done
echo "Ubuntu $VERSION_ID for $(id -un)"
need=()
for pkg in python3 python3-tk python3-numpy python3-matplotlib gmsh openmpi-bin build-essential; do
    if [[ $(dpkg-query -W -f='${db:Status-Status}' "$pkg" 2>/dev/null || true) != installed ]]; then need+=("$pkg"); fi
done
if [[ ! -f /opt/openfoam12/etc/bashrc ]]; then need+=(openfoam12); fi
if (( ${#need[@]} )); then
    echo "Missing packages: ${need[*]}"
    echo 'Setup may enable Ubuntu universe and the OpenFOAM Foundation repository.'
    read -rp 'Download and install the missing packages using sudo? [y/N] ' ok
    [[ ${ok,,} == y || ${ok,,} == yes ]] || exit 1
    sudo -v
    sudo apt-get update
    sudo apt-get --no-remove install -y ca-certificates wget software-properties-common
    sudo add-apt-repository -y universe
    if [[ ! -f /opt/openfoam12/etc/bashrc ]] && ! apt-cache show openfoam12 >/dev/null 2>&1; then
        keyfile=$(mktemp)
        trap 'rm -f "$keyfile"' EXIT
        wget -O "$keyfile" https://dl.openfoam.org/gpg.key
        grep -q 'BEGIN PGP PUBLIC KEY' "$keyfile" || { echo 'Unrecognized OpenFOAM public key format'; exit 1; }
        sudo install -m 0644 "$keyfile" /usr/share/keyrings/mathbridge-of12.asc
        echo "deb [signed-by=/usr/share/keyrings/mathbridge-of12.asc] http://dl.openfoam.org/ubuntu $VERSION_CODENAME main" | sudo tee /etc/apt/sources.list.d/mathbridge-of12.list
    fi
    sudo apt-get update
    sudo apt-get --no-remove install -y "${need[@]}"
else
    echo 'Packages present. Skipping apt.'
fi
/usr/bin/python3 -c 'import numpy,matplotlib,tkinter; from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg'
bash app/backend.sh --check
if ! /usr/bin/python3 -c 'import tkinter; a=tkinter.Tk();a.withdraw();a.update();a.destroy()'; then
    echo 'WSLg display unavailable. In Windows run wsl --update, then restart WSL and repeat setup.'
    exit 1
fi
stage=$(mktemp -d "$base/.new-XXXXXX")
cp app/*.sh app/*.py app/*.json "$stage/"
/usr/bin/python3 -m compileall -q "$stage"
if [[ -e $base/app ]]; then mv "$base/app" "$base/app.before-$(date +%s)"; fi
mv "$stage" "$base/app"
echo "Installed $base/app"
