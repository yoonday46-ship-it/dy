import sys,numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from faster_whisper import WhisperModel
m=WhisperModel('wh',device='cpu',compute_type='int8',cpu_threads=1)
for i in map(int,sys.argv[1].split(',')):
    for k in range(3):
        sr,x=wavfile.read(f'tk_{i}_{k}.wav');P=[]
        for a in range(0,len(x)-2048,1024):
            w=x[a:a+2048]*np.hanning(2048)
            if np.sqrt((w**2).mean())<.02:continue
            r=np.fft.irfft(abs(np.fft.rfft(w,8192))**2);p,q=sr//420,sr//120;j=p+r[p:q].argmax()
            if r[j]>.45*r[0]:P.append((a/sr,sr/j))
        f=np.array([b for _,b in P]);T=len(x)/sr;e=[b for a,b in P if a>T-.45];c=[b for a,b in P if T-1<a<T-.45]
        s=m.transcribe(resample_poly(x,160,441).astype('f4'),language='ko',beam_size=3)[0]
        lp=[];tx=''
        for z in s:tx+=z.text;lp.append(z.avg_logprob)
        print(i,k,f'{T:.2f}s 음높이{np.median(f):.0f} 폭{12*np.std(np.log2(f)):.1f} 끝{12*np.log2(np.mean(e or [1])/np.mean(c or [1])):+.1f} 확신{np.mean(lp):.2f}',tx,flush=True)
