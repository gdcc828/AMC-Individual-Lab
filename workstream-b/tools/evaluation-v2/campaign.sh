#!/bin/bash
set -eu
cd "$(dirname "$0")"
umask 077
exec python3 -B evaluate.py
