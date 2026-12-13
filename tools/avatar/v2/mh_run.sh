#!/usr/bin/env bash
# Kullanım: tools/avatar/v2/mh_run.sh [apply] [dress] [view etiket "anahtarlar" boyut z]...
B="/c/Users/PC/AppData/Local/Microsoft/WindowsApps/blender-launcher.exe"
O=tools/avatar/out
wait_log() { for i in $(seq 1 240); do grep -q "OK\|Traceback" "$1" 2>/dev/null && return; timeout 3 tail -f /dev/null; done; }
while [ $# -gt 0 ]; do
  case "$1" in
    apply) : > $O/mh_wrap.log; "$B" -b -P tools/avatar/v2/mh_wrap.py -- apply; wait_log $O/mh_wrap.log; tail -1 $O/mh_wrap.log; shift;;
    dress) : > $O/mh_dress.log; "$B" -b -P tools/avatar/v2/mh_dress.py; wait_log $O/mh_dress.log; tail -1 $O/mh_dress.log; shift;;
    view) : > $O/mh_view.log; MHV_BLEND=${MHV_BLEND:-mh_dress.blend} MHV_SIZE=$4 MHV_Z=$5 "$B" -b -P tools/avatar/v2/mh_view.py -- "$2" "$3"; wait_log $O/mh_view.log; shift 5;;
    *) echo "?? $1"; exit 1;;
  esac
done
