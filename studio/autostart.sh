#!/usr/bin/env bash
set -euo pipefail
# Usage: autostart.sh RUNTIME design|3d|video|full [VP_SKILL HYPERFRAMES_SKILL]
S=$(cd "$(dirname "$0")" && pwd)
root=${1:?dedicated runtime required}
mode=${2:?mode required}
V=${3:-}
H=${4:-}
case "$mode" in
  video|full) [[ -f "$V/scripts/restore.sh" && -f "$V/scripts/verify.py" && -f "$H/scripts/hyperframes.sh" ]] || { echo 'Load current VP and HyperFrames directories first' >&2; exit 64; };;
  design|3d) ;;
  *) exit 64;;
esac
mkdir -p "$root"
cd "$root"
exec 9>.gita-studio.lock
flock -w 600 9
export LD_LIBRARY_PATH="$PWD/native/usr/lib/x86_64-linux-gnu"
if [[ -x hf/node/bin/node ]]; then export PATH="$PWD/hf/node/bin:$PATH"; fi
design(){
  [[ -x .finish/bin/python ]] && .finish/bin/python -c 'import skia,uharfbuzz,fontTools,OpenImageIO,OpenEXR,PIL,PyOpenColorIO as c; c.Config.CreateFromBuiltinConfig("studio-config-v5.0.0_aces-v2.1_ocio-v2.6"); assert skia.Surface(8,8).makeImageSnapshot()'
}
cycles(){
  design && [[ -x .cycles/bin/python ]] && .cycles/bin/python -c 'import bpy; assert bpy.app.version[:2]==(4,5) and bpy.app.build_options.cycles'
}
video(){
  [[ -x .post/bin/python && -s whisper-small/model.bin && -s models/face.tflite && -s models/portrait.tflite && -s hf/.hyperframes-node && -x studio/node_modules/.bin/remotion ]] &&
  ffprobe -version >/dev/null && ffmpeg -version >/dev/null &&
  .post/bin/python -c 'import cv2,av,mediapipe,faster_whisper,librosa,pysubs2,opentimelineio as o; assert av.__version__=="16.1.0" and {"cmx_3600","fcp_xml"}<=set(o.adapters.available_adapter_names())' &&
  (cd studio && node -e 'const fs=require("fs"); for(const m of ["remotion","@remotion/three","three","playwright"])require.resolve(m);if(!fs.existsSync(require("playwright").chromium.executablePath()))process.exit(1)') &&
  bash "$H/scripts/hyperframes.sh" "$PWD/hf" --version >/dev/null
}
ensure(){
  local kind=$1
  if "$kind" 2>".gita-$kind.log"; then echo "$kind: reused"; return; fi
  echo "$kind: preparing"
  case "$kind" in
    design) bash "$S/commission.sh" design ;;
    cycles) bash "$S/commission.sh" full ;;
    video) bash "$V/scripts/restore.sh" "$H"; export PATH="$PWD/hf/node/bin:$PATH"; .post/bin/python "$V/scripts/verify.py" ;;
  esac
  "$kind" || { echo "$kind: not ready" >&2; exit 1; }
  echo "$kind: verified"
}
case "$mode" in
  design) ensure design ;;
  3d) ensure cycles ;;
  video) ensure design; ensure video ;;
  full) ensure cycles; ensure video ;;
esac
echo "READY $mode $PWD"
