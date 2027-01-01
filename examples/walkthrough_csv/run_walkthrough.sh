#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python3 "$here/walkthrough.py" "${1:-${AI_ROOM_BIN:-./ai_room}}"
