import numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt,fftconvolve
SR=48000;TOT=57.0;N=int((TOT+.5)*SR);rng=np.random.default_rng(3)
mus=np.zeros((N,2));fx=np.zeros((N,2));dry=np.zeros((N,2))
def put(buf,t,x,g=1,pan=0):
    i=int(t*SR);
    if i>=N or i<0:return
    x=x[:N-i];buf[i:i+len(x),0]+=x*g*np.sqrt((1-pan)/2);buf[i:i+len(x),1]+=x*g*np.sqrt((1+pan)/2)
f=lambda m:440*2**((m-69)/12)
tt=lambda d:np.arange(int(d*SR))/SR
def mar(m,d=.9):   # 마림바풍
    t=tt(d);F=f(m);return (np.sin(2*np.pi*F*t)*np.exp(-5*t)+.35*np.sin(2*np.pi*F*3.93*t)*np.exp(-16*t)+.12*np.sin(2*np.pi*F*9.2*t)*np.exp(-40*t))*np.minimum(1,t/.002)
def pad(m,d):
    t=tt(d);x=sum(np.sin(2*np.pi*f(m)*(1+c)*t+k)*a for k,(c,a) in enumerate(((0,1),(.003,.7),(-.003,.7),(1,.22))));return x*np.minimum(1,t/.5)*np.minimum(1,(d-t)/.5)
def bass(m,d=.45):
    t=tt(d);return (np.sin(2*np.pi*f(m)*t)+.3*np.sin(4*np.pi*f(m)*t))*np.exp(-4*t)*np.minimum(1,t/.005)
def kick():
    t=tt(.3);return np.sin(2*np.pi*(48*t+ (90/28)*(1-np.exp(-28*t))))*np.exp(-11*t)
def hat():
    t=tt(.06);x=rng.standard_normal(len(t))*np.exp(-70*t);return sosfilt(butter(2,7000,'hp',fs=SR,output='sos'),x)
def clap():
    t=tt(.18);x=rng.standard_normal(len(t))*np.exp(-26*t);return sosfilt(butter(2,[900,4500],'bp',fs=SR,output='sos'),x)
ch=[(48,[60,64,67,71]),(45,[57,60,64,67]),(41,[57,60,65,69]),(43,[59,62,67,69])]  # C Am F G, 마디 2초
mel=[[76,0,79,0,83,0,79,76],[72,0,76,0,79,76,0,72],[77,0,81,0,84,81,0,77],[74,0,79,0,83,0,86,0]]
bar=0
while bar*2<55:
    t0=bar*2.;root,c=ch[bar%4];e=.55 if bar<3 else(.8 if bar<10 else 1)
    for m in c:put(mus,t0,pad(m,2.4),.03*e+.01)
    for s in range(8):
        put(mus,t0+s*.25,mar(c[[0,2,1,3,2,1,3,2][s]]+12),.085*e,(-.35 if s%2 else .35))
        if bar>=5 and mel[bar%4][s]and bar%8!=7:put(mus,t0+s*.25,mar(mel[bar%4][s],1.2),.10,.1)
        if bar>=3:put(dry,t0+s*.25,hat(),.035 if s%2 else .018,.2)
    if bar>=3:
        for s in(0,1,2,3):put(dry,t0+s*.5,kick(),.30)
        for s in(1,3):put(dry,t0+s*.5,clap(),.09)
    for s in(0,.75,1.25):put(dry,t0+s,bass(root),.20*e)
    bar+=1
for m in(48,60,64,67,72,76):put(mus,55.999-.0,mar(m,1.4),.12)
# 효과음
def pop(p=1):
    t=tt(.12);return np.sin(2*np.pi*(420*p*t+900*p*t*t))*np.exp(-30*t)
def woosh(d=.55):
    t=tt(d);x=sosfilt(butter(2,[400,3000],'bp',fs=SR,output='sos'),rng.standard_normal(len(t)));return x*np.sin(np.pi*t/d)**2
def hop():
    t=tt(.22);return np.sin(2*np.pi*(260*t+900*t*t))*np.sin(np.pi*t/.22)
def ding(m=88):return mar(m,1.6)
S=np.cumsum([0,6,6.5,7,7.5,7.5,7,7.5])
for s in S[1:]:put(fx,s-.3,woosh(),.16)
for i in range(18):put(fx,S[1]+.05+i*.11*(1+i*.015),pop(.8+rng.random()*.6),.05,rng.uniform(-.6,.6))
put(fx,S[1]+2.1,ding(),.16)
for t in(.5,1.5):put(fx,S[2]+t,hop(),.07)
for n in range(28):put(fx,S[3]+.5+n*.075+.38,pop(.7+n*.025),.10,(n%7-3)/4)
put(fx,S[3]+3.2,ding(91),.13)
for t in(.3,1.7):put(fx,S[4]+t,pop(1),.13)
for i in range(6):put(fx,S[4]+2.9+i*.35,mar(72+[0,2,4,7,9,12][i],.5),.10)
for i in range(4):put(fx,S[5]+1.1+i*.35,mar(76+[0,3,7,12][i]),.12)
put(fx,S[5]+2.4,ding(95),.08)
for i in range(5):
    put(fx,S[6]+.5+i*1.15,pop(.9+i*.12),.16)
    if i<4:put(fx,S[6]+.5+i*1.15+.65,hop(),.07)
put(fx,S[6]+5.2,ding(91),.14);put(fx,S[7]+1.25,ding(88),.14)
ir=rng.standard_normal((int(1.3*SR),2))*np.exp(-5*tt(1.3))[:,None];ir/=np.sqrt((ir**2).sum(0))
def rev(x,w):return x+w*np.stack([fftconvolve(x[:,k],ir[:,k])[:N]for k in(0,1)],1)
mus=rev(mus,.35)+dry;fx=rev(fx,.25)
def save(n,x):
    x=x[:int(TOT*SR)];F=np.ones(len(x));k=int(.9*SR);F[-k:]=np.linspace(1,0,k)**.7;x=x*F[:,None];wavfile.write(n,SR,(np.clip(x,-1,1)*32767).astype(np.int16));print(n,abs(x).max())
save('music.wav',mus*.9);save('fx.wav',fx*.9)
