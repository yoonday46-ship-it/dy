import numpy as np,wave
sr=44100;N=sr*180;L=np.zeros(N+sr*6);Rr=L.copy();rng=np.random.default_rng(3)
def add(x,t,g,p=0):
    i=int(t*sr)
    if i<0 or i>=N:return
    x=x[:len(L)-i];L[i:i+len(x)]+=x*g*np.cos((p+1)*np.pi/4);Rr[i:i+len(x)]+=x*g*np.sin((p+1)*np.pi/4)
f=lambda m:440*2**((m-69)/12)
def pluck(m,d=1.6):
    t=np.arange(int(d*sr))/sr;w=f(m)*2*np.pi;return (np.sin(w*t)*np.exp(-3.2*t)+.35*np.sin(4*w*t)*np.exp(-11*t)+.12*np.sin(9.2*w*t)*np.exp(-28*t))*np.minimum(1,t/.003)
def pad(m,d):
    t=np.arange(int(d*sr))/sr;e=np.minimum(1,t/.7)*np.minimum(1,(d-t)/.9);return sum(np.sin(2*np.pi*f(m)*k*(1+dt)*t+k)/k**1.7 for k in(1,2,3) for dt in(-.0018,.0018))*e
def bass(m,d=1.1):
    t=np.arange(int(d*sr))/sr;return (np.sin(2*np.pi*f(m)*t)+.25*np.sin(4*np.pi*f(m)*t))*np.exp(-2*t)*np.minimum(1,t/.006)
tk=np.arange(int(.35*sr))/sr;kick=np.sin(2*np.pi*(48*tk+14*(1-np.exp(-tk*28))/1))*np.exp(-9*tk)
def hat():
    t=np.arange(int(.06*sr))/sr;return np.diff(rng.normal(size=len(t)+1))*np.exp(-75*t)
bt=.625;ch=[(50,[62,66,69,73]),(47,[59,62,66,69]),(43,[59,62,67,69]),(45,[57,61,64,69])]
ch2=[(43,[59,62,66,69]),(45,[61,64,69,71]),(42,[57,61,66,69]),(47,[59,62,66,71])]
pat=[0,2,1,3,2,1,3,2]
for b in range(72):
    T=b*2.5;sec=(b//8)%3;r,c=(ch2 if sec==2 else ch)[b%4]
    if b>=70:r,c=ch[0]
    for j,n in enumerate(c):add(pad(n-(12 if j==0 else 0),3.3),T,.028,(-.6,.6,-.25,.25)[j])
    low=b<4 or b in(66,67,70,71)
    if b<71:
        for s in range(8):
            if low and s%2:continue
            add(pluck(c[pat[(s+b%2*3)%8]]+12),T+s*bt/2,(.085 if s%4==0 else .058)*rng.uniform(.85,1.1),.5*np.sin(s*1.7+b))
    add(bass(r-12 if r>45 else r),T,.17)
    if not low:
        add(bass(r-12 if r>45 else r),T+2.5*bt,.11)
        for q in(0,2):add(kick,T+q*bt,.2)
        for s in range(8):add(hat(),T+s*bt/2,.012 if s%2 else .006,.3)
# transitions and item ticks
for c in(10,14.6,19.5,25,37.5,50,65,80,92.5,105,122.5,137.5,150,165):
    d=1.3;t=np.arange(int(d*sr))/sr;n=rng.normal(size=len(t));n=np.convolve(n,np.ones(24)/24,'same');add(n*np.sin(np.pi*t/d)**3,c-.65,.13)
import re
s=open('text.js').read()
for ln in s.split('\n{')[1:]:
    t0=float(re.match(r't:([\d.]+)',ln)[1])
    for m in re.finditer(r"',([\d.]+)\]",ln):add(pluck(86,.6),t0+float(m[1])+.05,.045,-.3)
add(pluck(74,3),172,.12);add(pluck(81,3),172.3,.1);add(pluck(86,4),172.6,.1)
x=np.stack([L,Rr],1)
for d,g in((.19,.22),(.31,.16),(.47,.1)):
    k=int(d*sr);y=np.zeros_like(x);y[k:]=x[:-k,::-1]*g;x=x+y
x=x[:N];x*=np.minimum(1,np.arange(N)/sr/.6)[:,None]*np.clip((180-np.arange(N)/sr)/3,0,1)[:,None]
x=np.tanh(x/np.abs(x).max()*1.3)*.8
w=wave.open('m.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(sr);w.writeframes((x*32767).astype('<i2').tobytes())
