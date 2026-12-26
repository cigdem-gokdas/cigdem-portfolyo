#!/bin/sh
cd "$(dirname "$0")" && blender -b --factory-startup --python-exit-code 1 -P build.py -- "$@" 2>&1 | grep -v "^Fra\|^$\|Saved\|Time:\|^Blender" | tail -30
