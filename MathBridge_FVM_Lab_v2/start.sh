#!/bin/bash
set -e
cd "$HOME/.local/share/mathbridge-fvm-lab-v2/app"
case "$1" in
   gui) exec /usr/bin/python3 gui.py ;;
   terminal) exec /usr/bin/python3 -u runner.py ;;
   verify) exec /usr/bin/python3 -u verify.py ;;
esac
