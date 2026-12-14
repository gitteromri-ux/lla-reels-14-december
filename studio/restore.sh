#!/usr/bin/env bash
set -euo pipefail
# Run in a dedicated writable directory, never inside a client project.
root=$(pwd)
skill=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p vendor studio config
if [[ ! -x .post/bin/python ]]; then uv venv --python 3.12 .post; fi
uv pip install --python .post/bin/python videodb==0.5.4 elevenlabs==2.82.0 cloudinary==1.48.0 opentimelineio==0.18.1 faster-whisper==1.2.1 scenedetect==0.7.4 pyloudnorm==0.2.0 librosa==1.0.1 soundfile==0.14.0 pysubs2==1.9.1 mediapipe==1.4.0 av==16.1.0 opencv-python-headless==5.1.0.95 mcp==2.3.0 edge-tts==7.4.2 playwright==1.66.0 noisereduce==3.0.3 colour-science==0.4.7 imageio-ffmpeg==0.8.2 Pillow
if [[ -n "${1:-}" ]]; then
  if [[ ! -e hf/.hyperframes-node ]]; then
    # Preserve upstream test HTML byte-for-byte instead of converting it into LFS pointers.
    GIT_CONFIG_COUNT=4 GIT_CONFIG_KEY_0=filter.lfs.process GIT_CONFIG_VALUE_0='' \
      GIT_CONFIG_KEY_1=filter.lfs.clean GIT_CONFIG_VALUE_1=cat \
      GIT_CONFIG_KEY_2=filter.lfs.smudge GIT_CONFIG_VALUE_2=cat \
      GIT_CONFIG_KEY_3=filter.lfs.required GIT_CONFIG_VALUE_3=false \
      bash "$1/scripts/bootstrap.sh" "$root/hf"
    bash "$1/scripts/provision.sh" "$root/hf"
  fi
  export PATH="$root/hf/node/bin:$PATH"
  bash "$1/scripts/hyperframes.sh" "$root/hf" browser ensure
  bash "$1/scripts/hyperframes.sh" "$root/hf" doctor
fi
npm install --prefix studio --no-audit --no-fund remotion@4.0.549 @remotion/{cli,captions,renderer,transitions,google-fonts,media-utils}@4.0.549 playwright@1.65.1 react@19.3.1 react-dom@19.3.1 gsap@3.15.1 mcporter@0.9.0
studio/node_modules/.bin/playwright install chromium
uv pip install --python .post/bin/python otio-fcp-adapter==1.0.0 otio-cmx3600-adapter==1.0.0
npm install --prefix studio --save-exact --no-audit --no-fund three@0.187.0 @react-three/fiber@9.8.2 @remotion/{three,motion-blur,paths,shapes,noise,light-leaks,layout-utils,lottie}@4.0.549
checkout(){
  if [[ ! -d "$2/.git" ]]; then
    git init -q "$2"
    git -C "$2" fetch -q --depth 1 "https://github.com/$1.git" "$3"
    git -C "$2" checkout -q --detach FETCH_HEAD
  fi
  test "$(git -C "$2" rev-parse HEAD)" = "$3"
}
checkout opus-pro/ai-producer-plugin vendor/ai-producer-plugin ebc5470b6be4e46dc38fb585a891760fe2ebca40
checkout descriptinc/descript-mcp vendor/descript-mcp ced17af1e9ce15a3e0429831697244748e88ce9f
checkout EgiStr/motion-reel vendor/motion-reel 7752774556492f0b66e83d844e4b02eeacdbedbf
checkout itpartypattaya/reels-montage vendor/reels-montage c152dba969ae280429e2b88301cc10e862ec9079
checkout video-db/skills vendor/vdb e1c40646a9160d6c0cacfdca424f9f7a3c863bcc
checkout elevenlabs/skills vendor/voice 19f67eb4da5a6f66466f2f57baf01909d137241f
checkout remotion-dev/skills remotion-skills 95b307d6c8b2de01548b5c8f8a1e396c18c83bbd
npm install --prefix vendor/motion-reel/skills/motion-reel/template --ignore-scripts --no-audit --no-fund
if [[ ! -f config/mcporter.json ]]; then cp "$skill/references/mcporter.json" config/; fi
studio/node_modules/.bin/mcporter config list
mkdir -p whisper-tiny
for part in config.json model.bin tokenizer.json vocabulary.txt; do
  if [[ ! -s whisper-tiny/$part ]]; then
    curl -fsSL "https://huggingface.co/Systran/faster-whisper-tiny/resolve/main/$part" -o "whisper-tiny/$part"
  fi
done
echo 'dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1  whisper-tiny/model.bin' | sha256sum -c -
.post/bin/python -c 'import av,cv2,opentimelineio,pysubs2,scenedetect,mediapipe,librosa,pyloudnorm;from faster_whisper import WhisperModel;WhisperModel("whisper-tiny",device="cpu",compute_type="int8");print("Local model loaded")'
ffmpeg -version | head -1
ffprobe -version | head -1
mkdir -p whisper-small models native
test -s models/portrait.tflite || curl -fsSL https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/1/selfie_multiclass_256x256.tflite -o models/portrait.tflite
echo 'c6748b1253a99067ef71f7e26ca71096cd449baefa8f101900ea23016507e0e0  models/portrait.tflite' | sha256sum -c -
for part in config.json model.bin tokenizer.json vocabulary.txt; do
  if [[ ! -s whisper-small/$part ]]; then
    curl -fsSL "https://huggingface.co/Systran/faster-whisper-small/resolve/main/$part" -o "whisper-small/$part"
  fi
done
echo '3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671  whisper-small/model.bin' | sha256sum -c -
test -s models/face.tflite || curl -fsSL https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite -o models/face.tflite
test -s models/heb.traineddata || curl -fsSL https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/main/heb.traineddata -o models/heb.traineddata
echo 'b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f  models/face.tflite' | sha256sum -c -
echo 'dbaa827aea6bc21215638447f17783a1004987c2d0bf5573d111fee397abdae5  models/heb.traineddata' | sha256sum -c -
if [[ "$(uname -m)" == x86_64 ]] && ldd "$(find .post -name libmediapipe.so -print -quit)" | grep 'libEGL.so.1 => not found'; then
  for lib in libegl1 libgles2; do
    test -f "native/$lib.deb" || curl -fsSL "https://archive.ubuntu.com/ubuntu/pool/main/libg/libglvnd/""$lib""_1.7.0-3_amd64.deb" -o "native/$lib.deb"
  done
  echo 'cf2a6549bbc4339671901bde97c0ca41c380c5783179ef68977bf86151f03766  native/libegl1.deb' | sha256sum -c -
  echo '60113d7ec92c7ccdbd09e90b379bb9041581af3b85e28b3f250374025bb6440e  native/libgles2.deb' | sha256sum -c -
  for lib in libegl1 libgles2; do dpkg-deb -x "native/$lib.deb" native; done
fi
LD_LIBRARY_PATH="$root/native/usr/lib/x86_64-linux-gnu" .post/bin/python -c 'import mediapipe as mp; f=mp.tasks.vision.FaceDetector.create_from_model_path("models/face.tflite"); f.close()'
