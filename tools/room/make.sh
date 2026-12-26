#!/bin/sh
# oda.glb ve oda-isik.webp: modelle, ışığı pişir, web için sıkıştır
set -e
"$(dirname "$0")/run.sh" "$@"
cd "$(dirname "$0")/../.."
npx -y @gltf-transform/cli@4.2.1 meshopt tools/room/out/oda.glb assets/oda.glb --level high
