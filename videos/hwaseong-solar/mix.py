import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt,sosfiltfilt
from scipy.ndimage import maximum_filter1d,uniform_filter1d
SR=48000;N=57*SR;S=[0,6,12.5,19.5,27,34.5,41.5,49,57];v=np.zeros(N)
LV=[0,.6,-.6,.6,0,.9,-.2,.4]                      # 멘트별 목소리 세기(dB)
MG=[.8,1.0,.42,1.15,.8,.85,.9,1.15]               # 장면별 음악 세기
DARK=[.35,0,1,0,.25,0,.25,0]                      # 1이면 먹먹하고 차분한 음악
for i in range(8):
    sr,x=wavfile.read(f'tv_{i+1}.wav');assert sr==SR;x=sosfilt(butter(2,80,'hp',fs=SR,output='sos'),x)
    x*=.11*10**(LV[i]/20)/np.sqrt((x[abs(x)>.02]**2).mean());a=int((S[i]+(.55 if i in(0,7) else .45))*SR);assert a+len(x)<(S[i+1]-.2)*SR,(i,len(x)/SR);v[a:a+len(x)]+=x
v=np.tanh(v*1.6)/1.6
def curve(z):
    c=np.repeat(z,np.diff(np.array(S)*SR).astype(int)).astype(float);return uniform_filter1d(c,int(.7*SR))
e=uniform_filter1d(maximum_filter1d((abs(v)>.01).astype(float),int(.5*SR)),int(.3*SR))
g=lambda n:wavfile.read(n)[1]/32768
mu=g('music.wav');lo=sosfiltfilt(butter(2,650,'lp',fs=SR,output='sos'),mu,axis=0);k=curve(DARK)[:,None]
m=(mu*(1-k)+lo*1.15*k)*(curve(MG)*(1-.68*e))[:,None]*.85+g('fx.wav')*(1-.35*e)[:,None]*.8
b=v[:,None]+m
for i in range(8):
    q=slice(int(S[i]*SR),int(S[i+1]*SR));w=e[q]>.9;print(i+1,'목소리-배경 %.1f dB'%(20*np.log10(np.sqrt((v[q][w]**2).mean())/np.sqrt((m[q][w]**2).mean()))))
wavfile.write('mix.wav',SR,(np.clip(b,-1,1)*32767).astype('i2'))
