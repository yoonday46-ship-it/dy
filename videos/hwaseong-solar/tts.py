import sys,json,numpy as np
from scipy.io import wavfile
from supertonic import TTS
L=["대표님, 우리 공장 지붕, 비어 있지 않습니까?",
"화성시에 등록된 공장은 만 이천팔백칠십일 곳, 전국에서 가장 많습니다.",
"하지만 공장에서 직접 쓰는 태양광은, 전국 평균의 사분의 일에 그칩니다.",
"지붕에서 만든 전기를 공장에서 바로 쓰면, 밖에서 사 오는 전기가 그만큼 줄어듭니다.",
"줄어든 탄소는 에코노드가 측정하고, 에코밸류가 계산해 숫자로 남깁니다.",
"삼백 킬로와트 설비라면, 일 년에 약 백팔십일 톤을 줄일 것으로 예상됩니다.",
"상담과 현장 확인부터 설치, 인증 준비까지, 디와이 일일구가 곁에서 돕습니다.",
"전기요금 고지서와 설비 사진부터 보내 주십시오. 디와이 일일구입니다."]
if __name__=='__main__':
    t=TTS(model_dir='st3',auto_download=False);D=[6,6.5,7,7.5,7.5,7,7.5,8]
    for v in sys.argv[1].split(','):
        s=t.get_voice_style(v);o=[]
        for i,x in enumerate(L):
            w,_=t.synthesize(x,voice_style=s,total_steps=16,speed=float(sys.argv[2]),lang='ko');w=w.squeeze();k=np.where(abs(w)>.01)[0];w=w[max(0,k[0]-900):k[-1]+3000]
            wavfile.write(f'vo_{v}_{i+1}.wav',t.sample_rate,w.astype(np.float32));o.append(round(len(w)/t.sample_rate,2))
        print(v,t.sample_rate,o,flush=True)
