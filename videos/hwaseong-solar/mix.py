import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly,butter,sosfilt
from scipy.ndimage import maximum_filter1d,uniform_filter1d
SR=48000;N=57*SR;S=np.cumsum([0,6,6.5,7,7.5,7.5,7,7.5]);v=np.zeros(N)
for i,s in enumerate(S):
    sr,x=wavfile.read(f'vo_F3_{i+1}.wav');x=resample_poly(x,160,147);x=sosfilt(butter(2,80,'hp',fs=SR,output='sos'),x)
    x*=.11/np.sqrt((x[abs(x)>.02]**2).mean());a=int((s+(.4 if i else .6))*SR);assert a+len(x)<(list(S)+[57])[i+1]*SR,(i,len(x)/SR);v[a:a+len(x)]+=x
v=np.tanh(v*1.6)/1.6
e=uniform_filter1d(maximum_filter1d((abs(v)>.01).astype(float),int(.5*SR)),int(.3*SR));d=1-.68*e
g=lambda n:wavfile.read(n)[1]/32768
m=g('music.wav')*d[:,None]*.85+g('fx.wav')*(1-.35*e)[:,None]*.8
b=v[:,None]+m
print('목소리/배경 dB',20*np.log10(np.sqrt((v[e>.9]**2).mean())/np.sqrt((m[e>.9]**2).mean())))
wavfile.write('mix.wav',SR,(np.clip(b,-1,1)*32767).astype('i2'))
