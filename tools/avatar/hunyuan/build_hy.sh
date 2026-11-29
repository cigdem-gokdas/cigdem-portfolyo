#!/bin/sh
# Hunyuan büstünü MH gövdesine monte eder -> assets/avatar.glb
# Kullanım: tools/avatar/hunyuan/build_hy.sh [--bust yol.glb] [--face-json yol.json] [mount.py bayrakları]
set -e
cd "$(dirname "$0")/../../.."
mkdir -p tools/avatar/out
blender -b -P tools/avatar/hunyuan/mount.py -- --out tools/avatar/out/raw_hy.glb "$@" | grep -E "^(BUST|ARM|SKIN|CUT|TAPER|TOP|BODY|BONES|EYES|FACE_JSON|YAZILDI|OBJECTS)|Error|Traceback" || true
python3 tools/avatar/fix_skeleton.py tools/avatar/out/raw_hy.glb tools/avatar/out/fixed_hy.glb | tail -1
npx -y @gltf-transform/cli@4 optimize tools/avatar/out/fixed_hy.glb assets/avatar.glb --compress meshopt --texture-compress webp --texture-size 1024 --simplify false --join false --instance false --flatten false --palette false | tail -1
