#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
case "$1" in boot|stage|check|20|60|100) sha256sum --quiet -c PROTOCOL.sha256 ;; esac
control=$(realpath ../../../monitoring/guest-control)
source "$control/cml-env.sh"
source "$control/python-env.sh"
export PYTHONPATH="$control"
exec "$(find_voip_python)" -B acquire.py "$@"
