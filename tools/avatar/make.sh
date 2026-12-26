#!/bin/sh
# avatar.glb: modelle, dışa aktar, web için sıkıştır
set -e
"$(dirname "$0")/run.sh"
cd "$(dirname "$0")/../.."
G="npx -y @gltf-transform/cli@4.2.1"
python3 tools/avatar/slim.py tools/avatar/out/avatar.glb tools/avatar/out/a0.glb
$G resample tools/avatar/out/a0.glb tools/avatar/out/a0.glb
$G prune tools/avatar/out/a0.glb tools/avatar/out/a1.glb
$G webp tools/avatar/out/a1.glb tools/avatar/out/a2.glb --quality 88
$G meshopt tools/avatar/out/a2.glb assets/avatar.glb --level high
