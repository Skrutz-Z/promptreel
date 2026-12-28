#!/usr/bin/env sh
# Starts Promptreel and replaces any earlier copy on the same port.
cd "$(dirname "$0")"
PYTHONPATH="$PWD/src" exec python3 -m promptreel serve --port 8770 "$@"
