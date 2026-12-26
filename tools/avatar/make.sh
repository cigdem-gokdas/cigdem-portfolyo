#!/bin/sh
# avatar.glb: modelle, dışa aktar, web için sıkıştır
set -e
"$(dirname "$0")/run.sh"
cd "$(dirname "$0")/../.."
npx -y @gltf-transform/cli@4.2.1 meshopt tools/avatar/out/avatar.glb assets/avatar.glb --level medium
