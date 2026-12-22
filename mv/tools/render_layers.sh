#!/bin/zsh
# 达芬奇分层素材：V1 画面底层（H.264 4K）、V2 地名（ProRes 4444 带透明）、V3 HUD 与文字（ProRes 4444 带透明），
# 加音频分轨（混音 / 开头配音 / 音乐），都和成片同长 7854 帧 = 261.8 s。
cd "$(dirname "$0")/.."
mkdir -p out/layers
LOG=out/layers/render.log
: > $LOG
R="npx remotion render src/index.ts Lat30Film --scale=2 --muted --concurrency=6 --chrome-mode=headless-shell --gl=angle --timeout=120000 --log=error"
echo "$(date '+%H:%M:%S') base" >> $LOG
eval $R out/layers/V1_画面底层_4K.mp4 --codec=h264 --crf=14 --pixel-format=yuv420p --props="'{\"layer\":\"base\"}'" >> $LOG 2>&1 || exit 1
for L in labels hud; do
  N=$([ $L = labels ] && echo V2_地名_4K_alpha || echo V3_HUD与文字_4K_alpha)
  echo "$(date '+%H:%M:%S') $L" >> $LOG
  eval $R out/layers/$N.mov --codec=prores --prores-profile=4444 --pixel-format=yuva444p10le --image-format=png --props="'{\"layer\":\"$L\"}'" >> $LOG 2>&1 || exit 1
done
echo "$(date '+%H:%M:%S') audio" >> $LOG
ffmpeg -v error -y -i out/full/北纬30_MV_4K_v4.mp4 -vn -c:a pcm_s24le -ar 48000 out/layers/A1_混音.wav
ffmpeg -v error -y -i public/lat30/vo_open.wav -af "adelay=1000|1000,apad,atrim=0:261.8" -ar 48000 -ac 2 -c:a pcm_s24le out/layers/A2_开头配音.wav
ffmpeg -v error -y -i public/lat30/release.wav -af "adelay=7800|7800,apad,atrim=0:261.8" -ar 48000 -ac 2 -c:a pcm_s24le out/layers/A3_音乐.wav
echo "$(date '+%H:%M:%S') done" >> $LOG
