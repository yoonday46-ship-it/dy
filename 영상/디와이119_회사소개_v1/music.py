# 직접 만든 배경음악과 효과음 (분당 120박, 28초)
import numpy as np, wave
SR=48000; T=28; N=SR*T; L=np.zeros(N+SR*3); Rr=np.zeros(N+SR*3); rng=np.random.default_rng(119)
f=lambda m:440*2**((m-69)/12)
def put(s,t,g=1,pan=0):
    i=int(t*SR); n=min(len(s),len(L)-i); L[i:i+n]+=s[:n]*g*np.sqrt((1-pan)/2); Rr[i:i+n]+=s[:n]*g*np.sqrt((1+pan)/2)
def mar(m,d=.9):
    t=np.arange(int(d*SR))/SR; w=2*np.pi*f(m)*t
    return (np.sin(w)*np.exp(-5*t)+.35*np.sin(3.93*w)*np.exp(-16*t)+.1*np.sin(9.2*w)*np.exp(-35*t))*np.minimum(1,t/.003)*np.minimum(1,(d-t)/.05)
def pad(m,d):
    t=np.arange(int(d*SR))/SR; e=np.minimum(1,t/.35)*np.minimum(1,(d-t)/.5)
    return sum(np.sin(2*np.pi*f(m)*k*t*(1+x))/k**2 for k in(1,2,3) for x in(-.0015,.0015))*e
def bass(m,d=.42):
    t=np.arange(int(d*SR))/SR; w=2*np.pi*f(m)*t
    return (np.sin(w)+.3*np.sin(2*w))*np.minimum(1,t/.008)*np.exp(-3*t)*np.minimum(1,(d-t)/.05)
def kick():
    t=np.arange(int(.28*SR))/SR; return np.sin(2*np.pi*(48*t+5*(1-np.exp(-28*t))))*np.exp(-13*t)*np.minimum(1,(.28-t)/.03)
def shk():
    t=np.arange(int(.07*SR))/SR; n=rng.normal(size=len(t)); return np.diff(n,prepend=0)*np.exp(-60*t)
def whoosh(d=.7):
    n=int(d*SR); x=np.fft.rfft(rng.normal(size=n)); q=np.fft.rfftfreq(n,1/SR); x*=np.exp(-((np.log(q+1)-np.log(900))**2)/.9)
    s=np.fft.irfft(x,n); s/=abs(s).max(); return s*np.sin(np.pi*np.linspace(0,1,n))**2
C=[(48,[60,64,67,72]),(43,[59,62,67,74]),(45,[60,64,69,72]),(41,[60,65,69,72])]
prog=[0,1,2,3,0,1,2,3,0,1,2,3,3,0]
for b,ci in enumerate(prog):
    root,ch=C[ci]; t0=b*2; last=b==13; d=2.6 if not last else 3
    for k,m in enumerate(ch[:3]): put(pad(m-12 if k==0 else m,d),t0,.035,(-.4,.4,0)[k])
    if last:
        for k,m in enumerate([60,64,67,72,76]): put(mar(m,1.9),t0+k*.07,.24,(k-2)*.2)
        put(bass(36,1.5),t0,.3); continue
    for s,i in enumerate([0,2,1,3,2,1,3,2]):
        put(mar(ch[i]+(12 if s in(3,6) and b>=2 else 0)),t0+s*.25,.2 if s%2==0 else .14,(-.35,.35)[s%2])
    if b>=2:
        for x,g in((0,.3),(.75,.2),(1,.26),(1.5,.2)): put(bass(root-12 if root>43 else root),t0+x,g)
        for x in range(4): put(kick(),t0+x*.5,.34)
        for x in range(8): put(shk(),t0+x*.25,.05 if x%2 else .025,.25)
for t in(4,7,11,15,20,24): put(whoosh(),t-.3,.2)
for t in(16.3,16.8,17.3,20.6,21.1,21.6): put(mar(84,.5),t,.16)
x=np.stack([L,Rr],1)[:N]; x[-SR:]*=np.linspace(1,0,SR)[:,None]**1.3; x=np.tanh(x*1.2); x*=.8/abs(x).max()
w=wave.open('raw.wav','wb'); w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((x*32767).astype('<i2').tobytes());w.close()
