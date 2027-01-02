set -e
i=0; for ps in "1 .1" "2 .4" "1 -1.3" "2 2.0" "0 0" "1 .9" "1 -.6" "2 0"; do set -- $ps; i=$((i+1))
r=$(python3 -c "print(2**($2/12))"); ffmpeg -v error -y -i tk_${i}_$1.wav -af "rubberband=pitch=$r:formant=preserved:pitchq=quality,equalizer=f=3200:t=q:w=1:g=1.5,acompressor=threshold=-20dB:ratio=2:attack=8:release=120" -ar 48000 -c:a pcm_f32le tv_$i.wav & done; wait
