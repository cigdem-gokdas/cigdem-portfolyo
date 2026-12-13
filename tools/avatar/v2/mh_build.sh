#!/usr/bin/env bash
# Şablon kafalı avatar: mh_export.py çıktısı (out/raw_v2.glb) -> assets/avatar.glb
# Önce: mh_wrap.py -- export/apply, mh_fit.py, mh_dt.py, mh_dress.py, mh_eyetex.py, mh_export.py
set -e
cd "$(dirname "$0")/../../.."
python tools/avatar/fix_skeleton.py tools/avatar/out/raw_v2.glb tools/avatar/out/fixed_v2.glb | tail -1
# yüz dokusu 2048: eyeliner/dudak ayrıntısı 1024'te kayboluyor
npx -y @gltf-transform/cli@4 optimize tools/avatar/out/fixed_v2.glb assets/avatar.glb \
  --compress meshopt --texture-compress webp --texture-size 2048 \
  --simplify false --join false --instance false --flatten false --palette false | tail -1
ls -la assets/avatar.glb
