#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
exec timeout 75 /usr/bin/python3 -I -B validate.py "${1:-results}"
