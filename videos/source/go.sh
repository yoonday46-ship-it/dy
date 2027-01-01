set -e
[ -d node_modules ] || npm ci
python3 mus.py
for k in 0 1 2 3; do node r.mjs seg $((k*1350)) $(((k+1)*1350)) 30 p$k.mp4 19 > l$k & done; wait
cat l? | grep -E 'ERR|done'
printf "file p%d.mp4\n" 0 1 2 3 > l.txt
true
ffmpeg -v error -y -f concat -i l.txt -i m.wav -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart ../디와이119_에코벨MRV_홍보영상_3분.mp4
