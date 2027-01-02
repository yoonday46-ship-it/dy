cd "$(dirname "$0")"
( for s in 2 5 8; do TH=2 v/bin/python scene.py $s out$s 1 0 1 50 12; done ) >r1.log 2>&1 &
( for s in 4 7 1; do TH=1 v/bin/python scene.py $s out$s 1 0 1 50 12; done ) >r2.log 2>&1 &
( for s in 3 6; do TH=1 v/bin/python scene.py $s out$s 1 0 1 50 12; done ) >r3.log 2>&1 &
wait
