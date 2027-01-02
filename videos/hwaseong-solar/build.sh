set -e; cd "$(dirname "$0")"
seg(){ s=$1; ffmpeg -v error -y -framerate 24 -i out$s/%04d.png -framerate 24 -i ov$s/%04d.png -filter_complex "[0]scale=1080:1920:flags=lanczos,unsharp=5:5:0.5[a];[a][1]overlay=format=auto,format=yuv420p" -c:v libx264 -threads 2 -preset fast -crf 18 -color_range tv seg$s.mp4; }
for g in "1 2" "3 4" "5 6" "7 8"; do for s in $g; do seg $s & done; wait; done
for s in 1 2 3 4 5 6 7 8; do echo "file 'seg$s.mp4'"; done > seg.txt
ffmpeg -v error -y -f concat -safe 0 -i seg.txt -i music.wav -i fx.wav -filter_complex "[1][2]amix=inputs=2:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=9,aresample=48000[m]" -map 0:v -map "[m]" -c:v copy -c:a aac -b:a 192k -movflags +faststart -t 57 final.mp4
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,r_frame_rate,nb_frames -of csv final.mp4
