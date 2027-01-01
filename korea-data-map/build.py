import csv,io,json,re,collections as C,openpyxl
S='stat/'  # 내려받은 원본 파일을 두는 폴더
SIDO={'11':'서울','26':'부산','27':'대구','28':'인천','29':'광주','30':'대전','31':'울산','36':'세종','41':'경기','43':'충북','44':'충남','46':'전남','47':'경북','48':'경남','50':'제주','51':'강원','52':'전북'}
LONG={'서울특별시':'서울','부산광역시':'부산','대구광역시':'대구','인천광역시':'인천','광주광역시':'광주','대전광역시':'대전','울산광역시':'울산','세종특별자치시':'세종','경기도':'경기','충청북도':'충북','충청남도':'충남','전라남도':'전남','경상북도':'경북','경상남도':'경남','제주특별자치도':'제주','제주특별자치':'제주','제주도':'제주','강원특별자치도':'강원','강원도':'강원','전북특별자치도':'전북','전라북도':'전북'}
GU={'처인구':'용인시','기흥구':'용인시','수지구':'용인시','원미구':'부천시','소사구':'부천시','오정구':'부천시','덕양구':'고양시','일산동구':'고양시','일산서구':'고양시','상당구':'청주시','서원구':'청주시','흥덕구':'청주시','청원구':'청주시'}
def unit(sd,n):
    n=n.replace('서울시','').replace('대구광역시 ','').strip(' ,')
    if sd=='세종':return '세종시'
    if sd in('경기','충북') and n in GU:return GU[n]
    m=re.match(r'(.+?시)\s*.+구$',n)
    if m and sd not in('서울','부산','대구','인천','광주','대전','울산'):n=m[1]
    if sd=='인천' and n in('중구','동구','제물포구','영종구'):return '중구·동구'
    if sd=='인천' and n in('서구','서해구','검단구'):return '서구'
    return n
g=json.load(open('sgg.json'));U={}
for f in g['features']:
    p=f['properties'];sd=SIDO[p['sig_cd'][:2]];n=unit(sd,p['sig_kor_nm']);k=sd+' '+n
    U.setdefault(k,{'sd':sd,'n':n});f['properties']={'k':k}
json.dump(g,open('u.json','w'),ensure_ascii=False)
print('지도 단위',len(U))
# 인구
r=csv.reader(io.StringIO(open(S+'f15097972.bin','rb').read().decode('cp949')));h=next(r)
old=[i for i,x in enumerate(h) if (m:=re.match(r'(\d+)세',x)) and int(m[1])>=65];print('65+열',len(old),h[-2:])
pop=C.Counter();o65=C.Counter();names=C.defaultdict(set);ym=set();tot=0
for x in r:
    a=x[2];ym.add(x[1]);tot+=int(x[5])
    sd=LONG.get(a)
    if not sd:
        sd='광주' if x[3] in('동구','서구','남구','북구','광산구') else '전남'; assert '전남' in a,a
    k=sd+' '+unit(sd,x[3] or '세종시');pop[k]+=int(x[5]);o65[k]+=sum(int(x[i] or 0) for i in old)
print('인구',ym,tot,'안맞음',[k for k in pop if k not in U],'빠짐',[k for k in U if k not in pop])
# 공장
f=list(csv.DictReader(io.StringIO(open(S+'z15105482/4.csv','rb').read().decode('cp949','replace'))))
MT=re.compile(r'\d+\s*호(?!선)|\d+\s*층|지식산업센터|아파트형');solo=C.Counter();fac=C.Counter();inside=C.Counter();dj=C.defaultdict(C.Counter);bad=C.Counter();prod=C.defaultdict(C.Counter)
KW={'금속·기계':'금속|기계|금형|철|볼트|펌프|밸브|공작|절삭|용접|판금|주물|설비|컨베이어|베어링','자동차·선박 부품':'자동차|선박|차량|조선|엔진','전기·전자':'전자|전기|반도체|PCB|LED|조명|배전|회로|통신|센서|전선|케이블|디스플레이|배터리|제어','플라스틱·고무·화학':'플라스틱|합성수지|고무|사출|필름|화학|도료|접착|비닐|PE|PVC|수지|화장품|세제|의약','식품·음료':'식품|김치|떡|빵|음료|육|두부|면류|국수|장류|고춧|커피|차류|과자|수산|김|소스|즙|주류|막걸리|사료|쌀|반찬|도시락','종이·인쇄·포장':'인쇄|종이|박스|상자|포장|지류|골판|스티커|라벨','섬유·의류':'섬유|의류|직물|원단|봉제|염색|니트|가방|신발|모자|양말|침구','가구·목재':'가구|목재|씽크|싱크|합판|문짝|의자|파렛트|팔레트','건축자재·콘크리트':'레미콘|콘크리트|아스콘|블록|벽돌|석재|창호|샤시|유리|판넬|패널|골재|시멘트'}
KW={k:re.compile(v) for k,v in KW.items()}
for x in f:
    a=x['공장주소'].replace(',',' ').split()
    if len(a)<2 or a[0] not in LONG: bad['주소불완전']+=1;continue
    sd=LONG[a[0]];n=a[1]
    if sd=='경남' and n in('마산시','진해시'):n='창원시'
    if sd=='경북' and n=='군위군':sd='대구'
    if sd=='충남' and n=='연기군':sd='세종'
    if n=='청원군':n='청주시'
    if n=='여주군':n='여주시'
    if n=='남제주군':n='서귀포시'
    if sd=='인천' and n=='남구':n='미추홀구'
    if n=='아신시':n='아산시'
    k=sd+' '+unit(sd,n)
    if k not in U: bad[k]+=1;continue
    fac[k]+=1;solo[k]+=not MT.search(x['공장주소'])
    d=x['단지명'].strip()
    if d:inside[k]+=1;dj[k][d]+=1
    for t,p in KW.items():
        if p.search(x['생산품'] or ''):prod[k][t]+=1;break
print('공장 반영',sum(fac.values()),'/',len(f),bad.most_common(25));print('공장 0',[k for k in U if not fac[k]])
# 태양광 (누적 보급용량)
wb=openpyxl.load_workbook(S+'z15014669/2.xlsx',read_only=True,data_only=True);sol={};sidot={}
ttl=[w.title for w in wb if '보급용량' in w.title];print(ttl[:3],len(ttl))
for w in wb:
    if '보급용량(발전_누적)' not in w.title:continue
    sd=w.title.rsplit('_',1)[1].strip();R=[list(r) for r in w.iter_rows(values_only=True)]
    s=lambda c:re.sub(r'\s','',str(c or ''))
    i=next(i for i,r in enumerate(R) if s(r[0])=='구분' or '구분' in map(s,r[:3]))
    j=next(j for j,r in enumerate(R) if '태양광' in map(s,r[:5]))
    assert '사업용' in map(s,R[j+1][:5]) and '자가용' in map(s,R[j+2][:5]),w.title
    first=True
    for c in range(1,len(R[i])):
        n=s(R[i][c]);
        if not n or n=='구분':continue
        v=[R[q][c] for q in(j,j+1,j+2)]
        if not isinstance(v[0],(int,float)):continue
        v=[float(z or 0) for z in v]
        if first: sidot[sd]=v;first=False;
        if first is False and sidot[sd] is v and sd!='세종':continue
        sol_k=sd+' '+unit(sd,n);sol[sol_k]=[a+b for a,b in zip(sol.get(sol_k,[0]*3),v)] if sd!='세종' else v
print('태양광 시도',{k:round(v[0]/1000) for k,v in sidot.items()},'합 MW',sum(v[0] for v in sidot.values())/1000)
for sd in sidot:
    t=sum(v[0] for k,v in sol.items() if k.startswith(sd+' '))
    if abs(t-sidot[sd][0])>1:print('합계차',sd,t,sidot[sd][0])
print('안맞음',{k:round(v[0]) for k,v in sol.items() if k not in U},'빠짐',[k for k in U if k not in sol])
out=[]
for k,u in U.items():
    s=sol.get(k)
    out.append(dict(k=k,sd=u['sd'],n=u['n'],pop=pop[k],old=o65[k],fac=fac[k],solo=solo[k],ins=inside[k],self=s and round(s[2]),biz=s and round(s[1]),dj=dj[k].most_common(4),pr=prod[k].most_common(4)))
avg=sum(x['self'] for x in out)/sum(x['solo'] for x in out)
for x in out: x['per']=round(x['self']/x['solo'],1) if x['solo'] else None; x['gap']=round(max(0,x['solo']*avg-x['self'])/1000,1)
print('전국 평균 kW/단독공장',avg,sum(x['solo'] for x in out))
for i,x in enumerate(sorted(out,key=lambda x:-x['gap'])[:25],1):print(i,x['k'],x['fac'],x['solo'],round(x['self']/1000,1),x['per'],x['gap'])
# 지도 경로
G=json.load(open('u_s.json'));P={}
def polys(g):return [g['coordinates']] if g['type']=='Polygon' else g['coordinates']
pts=[]
for f in G['features']:
    k=f['properties']['k'];L=[]
    for p in polys(f['geometry']):
        x0=min(a for a,_ in p[0]);dx=-95000 if k=='경북 울릉군' else 75000 if k=='인천 옹진군' and x0<-190000 else 0
        L.append([[((a+dx)/500,-b/500) for a,b in r] for r in p])
    P[k]=L;pts+=[q for p in L for r in p for q in r]
mx,my=min(a for a,_ in pts),min(b for _,b in pts)
W,H=max(a for a,_ in pts)-mx,max(b for _,b in pts)-my;print('크기',W,H)
def area(r):return sum(r[i][0]*r[i+1][1]-r[i+1][0]*r[i][1] for i in range(len(r)-1))/2
for x in out:
    L=P[x['k']];x['d']=''.join('M'+'L'.join(f'{a-mx:.1f},{b-my:.1f}' for a,b in r[:-1])+'Z' for p in L for r in p)
    r=max((p[0] for p in L),key=lambda r:abs(area(r)));A=area(r)
    x['c']=[round(sum((r[i][0]+r[i+1][0])*(r[i][0]*r[i+1][1]-r[i+1][0]*r[i][1]) for i in range(len(r)-1))/(6*A)-mx,1),round(sum((r[i][1]+r[i+1][1])*(r[i][0]*r[i+1][1]-r[i+1][0]*r[i][1]) for i in range(len(r)-1))/(6*A)-my,1)]
open('regions.json','w').write('[\n'+',\n'.join(json.dumps(x,ensure_ascii=False,separators=(',',':')) for x in out)+'\n]')
json.dump(out,open('data.json','w'),ensure_ascii=False)
print([x for x in out if x['k'] in('경기 용인시','경기 화성시','인천 중구·동구')])
