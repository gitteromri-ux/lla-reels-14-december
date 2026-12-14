#!/usr/bin/env bash
set -euo pipefail
S=$(cd "$(dirname "$0")" && pwd)
mode=${1:-full}
[[ "$mode" == full || "$mode" == design ]] || exit 64
if [[ "$mode" == full && ! -x .cycles/bin/python ]]; then uv venv --python 3.11 .cycles; fi
if [[ ! -x .finish/bin/python ]]; then uv venv --python 3.12 .finish; fi
if [[ "$mode" == full ]]; then UV_NO_CACHE=1 uv pip install --python .cycles/bin/python bpy==4.5.3 numpy==1.26.4; fi
UV_NO_CACHE=1 uv pip install --python .finish/bin/python opencolorio==2.6.0 openimageio==3.2.3.0 openexr==3.5.5 skia-python==144.1 fonttools==4.69.1 uharfbuzz==0.57.0 pillow==13.0.0 numpy==2.5.5
mkdir -p native
if [[ ! -e native/usr/lib/x86_64-linux-gnu/libEGL.so.1 ]]; then
  for lib in libegl1 libgles2; do
    curl -fsSL "https://archive.ubuntu.com/ubuntu/pool/main/libg/libglvnd/""$lib""_1.7.0-3_amd64.deb" -o "native/$lib.deb"
  done
  echo 'cf2a6549bbc4339671901bde97c0ca41c380c5783179ef68977bf86151f03766  native/libegl1.deb' | sha256sum -c -
  echo '60113d7ec92c7ccdbd09e90b379bb9041581af3b85e28b3f250374025bb6440e  native/libgles2.deb' | sha256sum -c -
  for lib in libegl1 libgles2; do dpkg-deb -x "native/$lib.deb" native; done
fi
export LD_LIBRARY_PATH="$PWD/native/usr/lib/x86_64-linux-gnu"
if [[ "$mode" == design ]]; then
  .finish/bin/python -c 'import skia,uharfbuzz,fontTools,OpenImageIO,PyOpenColorIO,OpenEXR,PIL'
  exit 0
fi
T=$(mktemp -d "$PWD/commission.XXXXXXXX")
.cycles/bin/python "$S/stage.py" "$T/scene" --width 216 --height 270 --samples 8
.finish/bin/python "$S/letterpress.py" /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf 'AV fit' "$T/type" --width 216 --height 270 --x 14 --baseline 244 --size 30
.finish/bin/python "$S/finish.py" "$T/scene/plate-0001.exr" "$T/check.png" --overlay "$T/type/ink.png"
test -s "$T/scene/studio.blend" && test -s "$T/type/ink.svg" && test -s "$T/check.png"
echo "$T/check.png"
