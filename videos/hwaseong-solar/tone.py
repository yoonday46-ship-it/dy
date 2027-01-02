# 멘트별 톤앤매너: (문구, 음색 섞기, 속도, 세기dB, 뒤 쉼초)
import sys,json,re,difflib,numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from supertonic import TTS
from supertonic.core import Style
W={'F5':.35};B={'F2':.35};C={'F4':.35};N={}   # 따뜻함, 밝음, 단호함, 기본 아나운서
LINES=[
 ('호기심을 여는 질문',[('대표님,',W,.98,0,.22),('우리 공장 지붕, 비어 있지 않습니까?',W,1.0,0,0)]),
 ('자신 있는 강조',[('화성시에 등록된 공장은,',C,1.12,0,.16),('만 이천팔백칠십일 곳!',C,.98,1.6,.24),('전국에서 가장 많습니다.',C,1.08,.4,0)]),
 ('차분하고 진지한 문제 제기',[('하지만, 공장에서 직접 쓰는 태양광은,',{'F5':.65},1.02,-1,.42),('전국 평균의 사분의 일에 그칩니다.',{'F5':.65},.92,-.2,0)]),
 ('밝고 시원한 해결',[('지붕에서 만든 전기를, 공장에서 바로 쓰면,',B,1.14,.6,.16),('밖에서 사 오는 전기가 그만큼 줄어듭니다.',B,1.1,.9,0)]),
 ('또렷한 전문가 설명',[('줄어든 탄소는 에코노드가 측정하고,',N,1.06,0,.2),('에코밸류가 계산해서, 숫자로 남깁니다.',N,1.04,.3,0)]),
 ('힘 있는 성과 제시',[('삼백 킬로와트 설비라면,',C,1.08,0,.22),('일 년에 약 백팔십일 톤을',C,.97,1.7,.1),('줄일 것으로 예상됩니다.',C,1.06,0,0)]),
 ('든든하고 따뜻한 약속',[('상담과 현장 확인부터, 설치, 인증 준비까지,',W,1.1,-.2,.2),('디와이 일일구가 곁에서 돕습니다.',{'F5':.5},1.0,.2,0)]),
 ('정중하고 분명한 요청',[('전기요금 고지서와 설비 사진부터 보내 주십시오.',{'F2':.45},1.08,.3,.36),('디와이 일일구입니다.',{'F2':.5},1.0,1.2,0)]),
]
D=[6,6.5,7,7.5,7.5,7,7.5,8]
if __name__=='__main__':
    t=TTS(model_dir='st3',auto_download=False,intra_op_num_threads=1);S={k:t.get_voice_style(k)for k in('F2','F3','F4','F5')};sr=t.sample_rate
    def blend(m):
        r=1-sum(m.values());f=lambda a:sum(w*getattr(S[k],a)for k,w in{'F3':r,**m}.items()).astype('f4');return Style(f('ttl'),f('dp'))
    for i in map(int,sys.argv[1].split(',')):
        for take in range(3):
            np.random.seed(100*i+take);out=[]
            for x,m,sp,g,p in LINES[i-1][1]:
                w,_=t.synthesize(x,voice_style=blend(m),total_steps=16,speed=sp*.95,lang='ko');w=w.squeeze();k=np.where(abs(w)>.01)[0];w=w[max(0,k[0]-700):k[-1]+2600].copy()
                n=500;w[:n]*=np.linspace(0,1,n);w[-n:]*=np.linspace(1,0,n)
                w*=.11/np.sqrt((w[abs(w)>.02]**2).mean())*10**(g/20);out+=[w,np.zeros(int(p*sr))]
            w=np.concatenate(out);wavfile.write(f'tk_{i}_{take}.wav',sr,w.astype('f4'));print(i,take,round(len(w)/sr,2),'/',D[i-1],flush=True)
