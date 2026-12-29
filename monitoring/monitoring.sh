#!/usr/bin/env bash
set -euo pipefail
here=$(dirname -- "$(realpath -- "$0")")
export AMC_UID=$(id -u) AMC_GID=$(id -g)
compose=(docker compose --project-directory "$here")
case ${1:-} in
  start)
    "${compose[@]}" up -d
    if ! systemctl --user is-active --quiet amc-v2-telemetry.service; then
      systemd-run --user --collect --unit=amc-v2-telemetry --property=Restart=on-failure \
        --setenv=AMC_DESKTOP_SSH=amc-v2-desktop --setenv=AMC_SIPC_SSH=amc-v2-sipc \
        /usr/bin/python3 -B "$here/telemetry.py"
    fi ;;
  stop)
    systemctl --user stop amc-v2-telemetry.service
    "${compose[@]}" stop ;;
  *) printf 'Usage: %s start|stop\n' "$0" >&2; exit 64 ;;
esac
