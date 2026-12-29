#!/usr/bin/env bash
set -euo pipefail
id=unified-v2-january-2027-iol-final3
root=$PWD
entry=$root/automation/unified_v2/final3.py
log=$root/.private/$id.log
action=${1:-}
[[ $action == launch || $action == resume ]]
shift
test -f "$entry"
umask 077
touch "$log"
exec systemd-run --user --unit="$id" --working-directory="$root" \
  --property=Type=exec --property=Restart=no --property=KillMode=control-group \
  --property=OOMPolicy=kill --property=MemoryAccounting=yes --property=MemoryHigh=6G \
  --property=TimeoutStopSec=720s --property=UMask=0077 \
  --property="EnvironmentFile=$HOME/.config/thki-proxy/environment" \
  --setenv="PATH=$HOME/.opencode/bin:$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin" \
  --property="StandardOutput=append:$log" --property=StandardError=inherit \
  --property="ExecStopPost=/usr/bin/python3 -B $entry service-stop" \
  /usr/bin/python3 -B "$entry" supervise "$action" --approve "$id" "$@"
