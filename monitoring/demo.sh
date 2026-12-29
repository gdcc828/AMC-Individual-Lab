#!/usr/bin/env bash
set -euo pipefail
here=$(dirname -- "$(realpath -- "$0")")
control=${AMC_GUEST_CONTROL_DIR:-"$here/guest-control"}
source "$control/cml-env.sh"
export PYTHONPATH="$control${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1
if [[ -n ${AMC_DEMO_PYTHON:-} ]]; then
    exec "$AMC_DEMO_PYTHON" "$here/demo.py"
fi
source "$control/python-env.sh"
python=$(find_voip_python)
exec "$python" "$here/demo.py"
