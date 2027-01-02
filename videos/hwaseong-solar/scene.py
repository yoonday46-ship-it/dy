import bpy,sys,os,time,json,math,random
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
# python scene.py 장면번호 출력폴더 시작 끝 간격 배율 샘플
sc=int(sys.argv[1]); out=sys.argv[2]; a,b,step,pct,spp=map(int,sys.argv[3:8])
T=json.load(open('timing.json')); FPS=T['fps']; END=int(T['dur'][sc-1]*FPS)
if b<=0:b=END
os.makedirs(out,exist_ok=True); random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene; C=S.collection
def lin(h):
    v=[int(h[i:i+2],16)/255 for i in(0,2,4)]
    return tuple(x/12.92 if x<=.04045 else((x+.055)/1.055)**2.4 for x in v)
M={}
def mat(h,rough=.65,emit=0):
    k=(h,rough,emit)
    if k in M:return M[k]
    m=bpy.data.materials.new(h);m.use_nodes=True;p=m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value=(*lin(h),1);p.inputs['Roughness'].default_value=rough
    if emit:p.inputs['Emission Color'].default_value=(*lin(h),1);p.inputs['Emission Strength'].default_value=emit
    M[k]=m;return m
WALL,CREAM,ROOF,NAVY,CELL,GREEN,DKG,ORG,YEL,SKIN,STEEL,ROAD,GLOW=mat('F4EEE2'),mat('E6DCC8'),mat('5E8FA8'),mat('1F3A5F'),mat('12305E',.18),mat('9CCB86'),mat('4F9A5B'),mat('F0813A'),mat('FFC93C',.4),mat('F6C9A0'),mat('C9D3DA',.35),mat('B9BDC2'),mat('FFB21E',.4,4)
WIN=mat('8EC6E6',.15); LIT=mat('FFD27A',.4,1.6); BLK=mat('15181C',.3); WHITE=mat('FFFFFF',.4)
root=bpy.data.objects.new('root',None);C.objects.link(root)
def fin(o,m,par,bevel=0,smooth=False,seg=3):
    if m:o.data.materials.append(m)
    if bevel:q=o.modifiers.new('b','BEVEL');q.width=bevel;q.segments=seg;q.limit_method='ANGLE'
    if smooth or bevel:
        for p in o.data.polygons:p.use_smooth=True
        if bevel:o.modifiers.new('w','WEIGHTED_NORMAL')
    o.parent=par or root;return o
def box(loc,dim,m,bevel=.05,par=None):
    x,y,z=[d/2 for d in dim]
    me=bpy.data.meshes.new('box');v=[(i*x,j*y,k*z)for i in(-1,1)for j in(-1,1)for k in(-1,1)]
    me.from_pydata(v,[],[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)])
    o=bpy.data.objects.new('box',me);C.objects.link(o);o.location=loc;return fin(o,m,par,bevel)
def prism(prof,w,m,loc,bevel=.05,par=None):   # prof: (y,z) 반시계, x방향 폭 w
    n=len(prof);v=[(-w/2,y,z)for y,z in prof]+[(w/2,y,z)for y,z in prof]
    f=[tuple(range(n))[::-1],tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n)for i in range(n)]
    me=bpy.data.meshes.new('pr');me.from_pydata(v,[],f);o=bpy.data.objects.new('pr',me);C.objects.link(o);o.location=loc
    import bmesh;bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
    return fin(o,m,par,bevel)
def cyl(loc,r,h,m,bevel=.05,par=None,v=64,r2=None,base=False):
    import bmesh;bm=bmesh.new();bmesh.ops.create_cone(bm,cap_ends=True,segments=v,radius1=r,radius2=r if r2 is None else r2,depth=h)
    if base:bmesh.ops.translate(bm,vec=(0,0,h/2),verts=bm.verts)
    me=bpy.data.meshes.new('cy');bm.to_mesh(me);bm.free();o=bpy.data.objects.new('cy',me);C.objects.link(o);o.location=loc
    return fin(o,m,par,bevel,True)
def sph(loc,r,m,par=None,scale=None):
    import bmesh;bm=bmesh.new();bmesh.ops.create_uvsphere(bm,u_segments=32,v_segments=16,radius=r)
    me=bpy.data.meshes.new('sp');bm.to_mesh(me);bm.free();o=bpy.data.objects.new('sp',me);C.objects.link(o);o.location=loc
    if scale:o.scale=scale
    return fin(o,m,par,0,True)
def empty(loc,par=None):
    o=bpy.data.objects.new('e',None);C.objects.link(o);o.location=loc;o.parent=par or root;return o
def key(o,p,f,v):setattr(o,p,v);o.keyframe_insert(p,frame=f)
def s2f(s):return 1+s*FPS
def pop(o,t,d=.45,full=1):   # 톡 튀어나오는 등장
    fs=(full,)*3 if not hasattr(full,'__len__') else full
    key(o,'scale',s2f(t),(0.001,)*3);key(o,'scale',s2f(t+d*.6),[x*1.12 for x in fs]);key(o,'scale',s2f(t+d),fs)
def tree(x,y,s=1,par=None):
    e=empty((x,y,0),par);e.scale=(s,)*3
    cyl((0,0,.2),.06,.4,mat('A9754B'),0,e,12);sph((0,0,.62),.34,DKG,e,(1,1,1.15));sph((.12,-.08,.9),.22,GREEN,e);return e
def island(r=5.2,top=GREEN):
    cyl((0,0,-.25),r,.5,top,.16,v=128);cyl((0,0,-.85),r*.97,.8,mat('D9B48C'),.2,v=128,r2=r*.97);return
# 태양광 패널 메시(공유)
def panelmesh(w=.62,h=.78):
    import bmesh;me=bpy.data.meshes.new('panel');bm=bmesh.new()
    def q(cx,cy,cz,dx,dy,dz,mi):
        r=bmesh.ops.create_cube(bm,size=1);bmesh.ops.scale(bm,vec=(dx,dy,dz),verts=r['verts']);bmesh.ops.translate(bm,vec=(cx,cy,cz),verts=r['verts'])
        for f in {f for v in r['verts'] for f in v.link_faces}:f.material_index=mi
    q(0,0,0,w,h,.05,0)
    for i in range(3):
        for j in range(4):q((i-1)*w*.305,(j-1.5)*h*.23,.026,w*.28,h*.205,.012,1)
    bm.to_mesh(me);bm.free();me.materials.append(STEEL);me.materials.append(CELL);return me
PM=panelmesh()
def panel(loc,par,s=1):
    o=bpy.data.objects.new('panel',PM);C.objects.link(o);o.parent=par;o.location=loc;o.scale=(s,)*3;return o
def person(loc,par=None,s=1):
    e=empty(loc,par);e.scale=(s,)*3
    cyl((0,0,.42),.25,.5,NAVY,.1,e,32,.2);
    for k in(-1,1):cyl((.1*k,0,.1),.085,.24,mat('2B2F36'),.03,e,20)
    box((0,-.21,.5),(.2,.06,.22),ORG,.02,e)
    sph((0,0,.88),.24,SKIN,e);sph((0,.01,.98),.265,YEL,e,(1,1,.78));cyl((0,-.06,.955),.31,.045,YEL,.02,e,40)
    for k in(-1,1):sph((.085*k,-.222,.865),.03,BLK,e)
    arms=[]
    for k in(-1,1):
        p=empty((.235*k,0,.6),e);cyl((0,0,-.14),.065,.3,NAVY,.03,p,16);sph((0,0,-.31),.075,SKIN,p);p.rotation_euler=(0,-.3*k,0);arms.append(p)
    return e,arms
def factory(par,lit=False,panels=None,npx=7,npy=4,loc=(0,0,0)):
    e=empty(loc,par)
    box((0,0,.04),(6.9,5.2,.08),ROAD,.03,e)
    w=5;prism([(-1.6,0),(1.6,0),(1.6,2.9),(-1.6,1.75)],w,WALL,(-.5,.3,.08),.05,e)
    for y,z in((-1.62,.25),):box((-.5,.3+y,.08+z),(w+.06,.06,.34),ROOF,.02,e)
    tilt=math.atan2(1.15,3.2);re=empty((-.5,.3,.08+2.325+.06),e);re.rotation_euler=(tilt,0,0)
    box((0,0,0),(w+.35,3.75,.13),ROOF,.04,re)
    g=LIT if lit else WIN
    box((-1.75,-1.34,.75),(1.5,.08,1.25),STEEL,.03,e)
    for i in range(5):box((-1.75,-1.385,.3+i*.23),(1.4,.03,.025),mat('9AA8B2'),0,e)
    for i in range(4):box((-.35+i*.62,-1.33,1.2),(.46,.07,.5),g,.02,e)
    box((.58,-1.34,.47),(.5,.07,.78),NAVY,.02,e)
    # 사무동
    box((2.55,-.35,.75),(1.25,2.0,1.5),ORG if False else mat('F3B27A'),.06,e);box((2.55,-.35,1.53),(1.38,2.12,.1),WHITE,.03,e)
    for z in(.5,1.08):
        for x in(2.28,2.82):box((x,-1.37,z),(.38,.06,.34),g,.02,e)
    cyl((2.5,1.2,1.5),.2,3.0,mat('E9E2D4'),.03,e,40);cyl((2.5,1.2,2.75),.215,.28,ORG,.02,e,40)
    ps=[]
    if panels:
        for j in range(npy):
            for i in range(npx):ps.append(panel(((i-(npx-1)/2)*.69,(j-(npy-1)/2)*.87,.11),re))
    return e,ps,re
def truck(par,loc,rz=0):
    e=empty(loc,par);e.rotation_euler=(0,0,rz)
    box((.25,0,.52),(1.1,.6,.66),WHITE,.04,e);box((-.52,0,.4),(.4,.56,.46),ORG,.06,e);box((-.68,0,.5),(.12,.46,.2),WIN,.02,e)
    for x in(-.5,.1,.6):
        for y in(-.28,.28):
            c=cyl((x,y,.14),.14,.1,BLK,.02,e,24);c.rotation_euler=(math.pi/2,0,0)
    return e
anchors={}
cd=bpy.data.cameras.new('cam');cam=bpy.data.objects.new('cam',cd);C.objects.link(cam);S.camera=cam;cd.lens=50;cd.clip_end=300
tgt=bpy.data.objects.new('t',None);C.objects.link(tgt);c=cam.constraints.new('TRACK_TO');c.target=tgt;c.track_axis='TRACK_NEGATIVE_Z';c.up_axis='UP_Y'
cd.shift_y=.10
def camkey(t,az,el,dist,tg=(0,0,1)):
    A,E=math.radians(az),math.radians(el);f=s2f(t)
    key(cam,'location',f,(tg[0]+dist*math.cos(E)*math.sin(A),tg[1]-dist*math.cos(E)*math.cos(A),tg[2]+dist*math.sin(E)));key(tgt,'location',f,tg)
D=T['dur'][sc-1]
SUN=(3.2,'FFF3DC',(.75,.15,-.75)); AMB=('DCEBFA',.75); BG=('D9ECF8','FBF7EC')
def scenery():
    for x,y,s in((-4.2,2.2,1.2),(-4.5,-.6,.9),(4.3,1.9,1.15),(4.5,-.2,.85),(-2.9,3.7,1),(2.6,3.9,1.1)):tree(x,y,s)
def deliveries(t0=0):
    k=truck(root,(-4.2,-3.1,0),math.pi)
    return k
if sc==1:
    island();factory(root);scenery();SUN=(2.8,'FFE3BD',(.95,.1,-.95));BG=('F6E4D3','FDF8EC')
    k=truck(root,(4,-3.3,0),0);key(k,'location',1,(4.2,-3.2,0));key(k,'location',s2f(2.6),(1.9,-3.2,0))
    p,ar=person((-.6,-3.3,0),s=1.25);p.rotation_euler=(0,0,0)
    # 지붕을 올려다봄
    key(p,'rotation_euler',s2f(1.2),(0,0,0));key(p,'rotation_euler',s2f(1.8),(0,0,2.7))
    for i in range(3):
        key(p,'location',s2f(2.2+i*.5),(-.6,-3.3,0));key(p,'location',s2f(2.45+i*.5),(-.6,-3.3,.28))
    key(p,'location',s2f(3.7),(-.6,-3.3,0))
    key(ar[1],'rotation_euler',s2f(1.9),(0,-.3,0));key(ar[1],'rotation_euler',s2f(2.3),(0,-2.6,0))
    camkey(0,-34,22,35,(0,0,1));camkey(D,8,34,27,(0,0,1.3))
elif sc==2:
    N=13;gap=1.55
    box((0,0,-.3),(N*gap+1.2,N*gap+1.2,.6),GREEN,.2);box((0,0,-.95),(N*gap+.7,N*gap+.7,.8),mat('D9B48C'),.2)
    roofs=[ROOF,ORG,mat('7FB3A6'),mat('D9A441'),mat('8593B8')]
    R=[]
    for i in range(N):
        for j in range(N):
            x,y=(i-6)*gap,(j-6)*gap
            if i%4==2:continue
            e=empty((x,y,0));R.append((e,math.hypot(x,y)))
            h=random.uniform(.5,.95);w=random.uniform(.95,1.25)
            if random.random()<.12:tree(-.25,0,1.3,e);tree(.3,.2,1,e)
            else:
                prism([(-.5,0),(.5,0),(.5,h+.28),(-.5,h)],w,WALL,(0,0,0),.03,e)
                rr=box((0,0,h+.17),(w+.08,1.12,.06),random.choice(roofs),.015,e);rr.rotation_euler=(math.atan(.28),0,0)
                box((-.2,-.51,.2),(.3,.03,.34),STEEL,.01,e);box((.25,-.51,.28),(.3,.03,.16),WIN,.01,e)
    for i in range(N):
        if i%4==2:box(((i-6)*gap,0,.01),(.8,N*gap+.6,.04),ROAD,.01)
    for e,d in R:pop(e,-.45+d*.13+random.random()*.15,.5)
    for n,(i,y0,v) in enumerate(((2,-9,2.6),(6,8,-2.4),(10,-6,2.2))):
        k=truck(root,((i-6)*gap,y0,.04),math.pi/2 if v<0 else -math.pi/2);key(k,'location',1,((i-6)*gap,y0,.04));key(k,'location',END,((i-6)*gap,y0+v*D*.8,.04))
    camkey(0,18,28,24,(0,-1,.5));camkey(D*.5,34,36,54,(0,0,.3));camkey(D,42,38,60,(0,0,.3))
elif sc==3:
    island(4.6,mat('E9E4D4'))
    H=5.2;r=6.8/26.4
    for n,(x,h,m,t) in enumerate(((1.75,H,mat('9FB2C4'),.5),(-1.75,H*r,ORG,1.5))):
        cyl((x,0,.06),1.45,.12,WHITE,.04)
        q=cyl((x,0,.12),1.08,h,m,.06,v=96,base=True);key(q,'scale',s2f(t),(1,1,.01));key(q,'scale',s2f(t+1.3),(1,1,1))
        e=empty((x,0,.16));key(e,'location',s2f(t),(x,0,.16));key(e,'location',s2f(t+1.3),(x,0,.16+h))
        pa=empty((0,0,.5),e);pa.rotation_euler=(.55,0,0);panel((0,0,0),pa,1.7);cyl((0,0,.2),.05,.5,STEEL,0,e,12)
        anchors['v'+str(n)]=(e,(0,0,1.25));
    p,ar=person((-.0,-2.9,0),s=1.25);key(p,'rotation_euler',s2f(2.6),(0,0,0));key(p,'rotation_euler',s2f(3.1),(0,0,-.6))
    for i in range(2):key(p,'location',s2f(3.1+i*.5),(0,-2.9,0));key(p,'location',s2f(3.35+i*.5),(0,-2.9,.25))
    key(p,'location',s2f(4.1),(0,-2.9,0))
    camkey(0,-14,16,29,(0,0,2.2));camkey(D,10,18,27,(0,0,2.3))
elif sc==4:
    island();_,ps,re_=factory(root,panels=True);scenery();truck(root,(2.6,-3.3,0),0)
    for n,o in enumerate(ps):
        t=.5+n*.075+(n%3)*.02;L=o.location.copy()
        key(o,'scale',s2f(t)-1,(.001,)*3);key(o,'scale',s2f(t),(1,)*3)
        key(o,'location',s2f(t),L+Vector((0,0,5)));key(o,'location',s2f(t+.38),L);key(o,'location',s2f(t+.46),L+Vector((0,0,.22)));key(o,'location',s2f(t+.56),L)
        key(o,'rotation_euler',s2f(t),(random.uniform(-.6,.6),random.uniform(-.6,.6),.5));key(o,'rotation_euler',s2f(t+.38),(0,0,0))
    su=sph((2.5,3.2,5.1),.75,mat('FF9E1F',.5,.55));key(su,'location',1,(2.5,3.2,2.5));key(su,'location',s2f(1.6),(2.5,3.2,5.3))
    # 전기 흐름: 지붕 -> 공장
    path=[(-.5,-1.5,1.98),(-.5,-1.62,1.3),(-.5,-1.62,.5),(.6,-1.75,.45)]
    for n in range(9):
        o=sph((0,0,-9),.2,GLOW);t=3.3+n*.42
        x0=-2.6+n%5*1.05
        pts=[(x0,-1.5,2.0),(x0,-1.55,1.7),(x0,-1.55,.15),(.6,-1.7,.15),(.6,-1.5,.5)]
        key(o,'scale',s2f(t)-1,(.001,)*3);key(o,'scale',s2f(t),(1,)*3)
        for i,pp in enumerate(pts):key(o,'location',s2f(t+i*.28),pp)
        key(o,'scale',s2f(t+1.0),(1,)*3);key(o,'scale',s2f(t+1.14),(.001,)*3)
    p,ar=person((-1.0,-3.4,0),s=1.25)
    for i in range(6):key(p,'location',s2f(2.9+i*.5),(-1,-3.4,0));key(p,'location',s2f(3.15+i*.5),(-1,-3.4,.4))
    key(p,'location',s2f(5.9),(-1,-3.4,0))
    for k,aa in zip((-1,1),ar):key(aa,'rotation_euler',s2f(2.7),(0,-.3*k,0));key(aa,'rotation_euler',s2f(3.0),(0,-2.5*k,0))
    camkey(0,-6,38,26,(0,0,1.4));camkey(3,12,32,26,(0,0,1.4));camkey(D,24,24,25,(0,0,1.3))
elif sc==5:
    island(5.0);f,ps,_=factory(root,panels=True,loc=(0,1.6,0));f.scale=(.82,)*3
    tree(-4.1,-.3,.9);tree(4.2,.4,1)
    # ecoNode
    e=empty((-2.25,-2.5,0));cyl((0,0,.04),.85,.08,WHITE,.03,e);cyl((0,0,.45),.09,.9,STEEL,0,e,20)
    box((0,0,1.45),(1.35,.55,1.35),WHITE,.12,e);box((0,-.29,1.62),(.95,.04,.55),NAVY,.03,e)
    for i,h in enumerate((.12,.24,.18,.34,.28)):box((-.32+i*.16,-.32,1.42+h/2),(.09,.02,h),mat('6FE08A',.4,1.5),0,e)
    for i,cc in enumerate((mat('4CD07D',.4,2),mat('FFB21E',.4,1.5))):sph((-.3+i*.22,-.29,1.05),.06,cc,e)
    cyl((.45,0,2.35),.035,.55,BLK,0,e,12);pop(e,.3)
    anchors['node']=(e,(0,0,2.75))
    # ecoValue 화면
    g=empty((1.55,-2.3,0));cyl((0,0,.04),1.1,.08,WHITE,.03,g);cyl((0,0,.5),.1,.9,STEEL,0,g,20)
    box((0,0,2.0),(3.0,.2,2.2),NAVY,.1,g);box((0,-.115,2.0),(2.75,.02,1.95),mat('F7FBFF',.4,.35),.02,g)
    for i,h in enumerate((.35,.5,.62,.85,1.05,1.3)):
        q=box((0,0,h/2),(.28,.04,h),DKG if i<5 else ORG,.0,g)
        for v in q.data.vertices:v.co.z+=h/2
        q.location=(-1.02+i*.41,-.15,1.2);key(q,'scale',s2f(2.6+i*.35),(1,1,.01));key(q,'scale',s2f(3.1+i*.35),(1,1,1))
    pop(g,1.7);anchors['val']=(g,(0,0,3.45))
    for n in range(12):
        o=sph((0,0,-9),.17,GLOW);t=.9+n*.5;x0=-2+.5*(n%4)
        pts=[(x0,.55,1.75),(x0,.4,.14),(-2.25,-1.9,.14),(-2.25,-2.3,1.0)];tt=[0,.25,.6,.8]
        if n>2:pts+=[(-1.5,-2.5,1.45),(-.35,-2.45,1.8),(.1,-2.3,2)];tt+=[.95,1.2,1.3]
        key(o,'scale',s2f(t)-1,(.001,)*3);key(o,'scale',s2f(t),(1,)*3)
        for q,pp in zip(tt,pts):key(o,'location',s2f(t+q),pp)
        key(o,'scale',s2f(t+tt[-1]-.1),(1,)*3);key(o,'scale',s2f(t+tt[-1]),(.001,)*3)
    camkey(0,-20,26,27,(0,-.4,1.3));camkey(D,10,19,24,(-.2,-.9,1.5))
elif sc==6:
    island(5.0)
    hs=[60,181,302,604];K=5.0/604
    for n,v in enumerate(hs):
        x=-3.15+n*2.1;h=v*K;cy=cyl((x,0,0),.86,h,ORG if n==1 else[GREEN,0,mat('7DB96F'),DKG][n],.07,v=80,base=True)
        cyl((x,0,.04),1.0,.08,WHITE,.02);cy.location.z=.08
        t=.4+n*.35;key(cy,'scale',s2f(t),(1,1,.01));key(cy,'scale',s2f(t+.9),(1,1,1))
        e=empty((x,0,.1));key(e,'location',s2f(t),(x,0,.1));key(e,'location',s2f(t+.9),(x,0,.08+h));anchors['c'+str(n)]=(e,(0,0,1.2+.1*n));anchors['k'+str(n)]=(root,(x,-1.05,-.02))
        te=n!=1 and tree(0,0,.75+.1*n,e)
    p,ar=person((0,0,0),anchors['c1'][0],1.2);anchors['c1']=(anchors['c1'][0],(0,0,1.95))
    for i in range(6):key(p,'location',s2f(2.4+i*.5),(0,0,0));key(p,'location',s2f(2.65+i*.5),(0,0,.25))
    key(p,'location',s2f(5.4),(0,0,0))
    for k,aa in zip((-1,1),ar):key(aa,'rotation_euler',s2f(1.8),(0,-.3*k,0));key(aa,'rotation_euler',s2f(2.1),(0,-2.6*k,0))
    camkey(0,-12,14,31,(0,0,2.3));camkey(D,8,20,29,(0,0,2.3))
elif sc==7:
    P=[(-1.75,-4.6,0),(1.55,-2.5,.75),(-1.55,-.3,1.5),(1.55,2.0,2.25),(-.9,4.4,3.0)]
    cs=[mat('BFE0F2'),mat('FFE2A8'),mat('CDE8BE'),mat('FFD0AE'),mat('F7E08A')]
    t0=.5;dt=1.15
    for i,(x,y,z) in enumerate(P):
        e=empty((x,y,z));cyl((0,0,-.35),1.45,.7,cs[i],.12,e);cyl((0,0,-.95),1.3,.6,WHITE,.12,e,r2=1.3)
        pop(e,i*.18,.45)
        g=empty((-.62 if x>0 else .62,.35,0),e);anchors['s'+str(i)]=(e,(0,-1.45,-.35))
        if i==0:   # 전화기
            box((0,0,.75),(.62,.14,1.15),NAVY,.07,g);box((0,-.08,.78),(.5,.02,.85),WIN,.02,g)
        if i==1:   # 돋보기
            bpy.ops.mesh.primitive_torus_add(major_radius=.36,minor_radius=.07,rotation=(math.pi/2,0,0));o=bpy.context.object;fin(o,NAVY,g,0,True);o.location=(0,0,1.0)
            d=cyl((0,0,1.0),.33,.03,WIN,0,g);d.rotation_euler=(math.pi/2,0,0);hdl=cyl((.27,0,.45),.07,.55,ORG,.02,g,20);hdl.rotation_euler=(0,-.5,0)
        if i==2:   # 제안서
            box((0,0,.72),(.85,.1,1.15),WHITE,.03,g)
            for k in range(4):box((-.05 if k else 0,-.06,1.08-k*.2),(.5 if k else .62,.02,.07),ORG if k==0 else NAVY,0,g)
        if i==3:   # 패널
            pa=empty((0,0,.65),g);pa.rotation_euler=(.8,0,0);panel((0,0,0),pa,1.45);cyl((0,.05,.3),.05,.6,STEEL,0,g,12)
        if i==4:   # 인증 메달
            d=cyl((0,0,1.0),.45,.12,YEL,.04,g);d.rotation_euler=(math.pi/2,0,0)
            u=box((-.12,-.09,.93),(.1,.05,.27),WHITE,.01,g);u.rotation_euler=(0,-.75,0);u=box((.1,-.09,1.02),(.1,.05,.5),WHITE,.01,g);u.rotation_euler=(0,.65,0)
            for k in(-1,1):u=box((.17*k,.02,.4),(.2,.05,.55),ORG,.01,g);u.rotation_euler=(0,-.25*k,0)
    for i in range(5):
        bpy.context.view_layer.update()
    p,ar=person(P[0],s=1.25)
    for i,(x,y,z) in enumerate(P):
        x+=.45 if x>0 else -.45;t=t0+i*dt;X=(x,y-.35,z)
        key(p,'location',s2f(t),X);key(p,'scale',s2f(t),(1.38,1.38,1.05));key(p,'scale',s2f(t+.15),(1.25,)*3)
        if i<4:
            n=P[i+1];nx=n[0]+(.45 if n[0]>0 else -.45);key(p,'location',s2f(t+dt-.5),X);key(p,'scale',s2f(t+dt-.5),(1.25,)*3)
            key(p,'location',s2f(t+dt-.25),((x+nx)/2,(y+n[1])/2-.35,n[2]+1.5));key(p,'scale',s2f(t+dt-.25),(1.18,1.18,1.4))
    for j in range(2):key(p,'location',s2f(t0+4*dt+.3+j*.45),X);key(p,'location',s2f(t0+4*dt+.52+j*.45),(X[0],X[1],X[2]+.4))
    key(p,'location',s2f(t0+4*dt+1.2),X)
    for k,aa in zip((-1,1),ar):key(aa,'rotation_euler',s2f(t0+4*dt),(0,-.3*k,0));key(aa,'rotation_euler',s2f(t0+4*dt+.25),(0,-2.6*k,0))
    camkey(0,-6,30,31,(0,-.8,1));camkey(D,6,34,31,(0,0,1.3))
elif sc==8:
    island();factory(root,lit=True,panels=True);scenery();SUN=(2.8,'FFD3A0',(1.0,.1,.9));BG=('FBE3CB','FFF8EA');AMB=('F3E3E0',.7)
    k=truck(root,(2.4,-3.3,0),0);
    p,ar=person((-.7,-3.4,0),s=1.35)
    for i in range(14):key(ar[1],'rotation_euler',s2f(.6+i*.25),(0,-2.9 if i%2 else -2.2,0))
    for i in range(3):key(p,'location',s2f(.5+i*.5),(-.7,-3.4,0));key(p,'location',s2f(.75+i*.5),(-.7,-3.4,.25))
    key(p,'location',s2f(2),(-.7,-3.4,0))
    camkey(0,-18,24,26,(0,0,1.2));camkey(D,10,30,30,(0,0,1.1))
if sc==8:cd.shift_y=-.035
if sc not in(2,7):
    key(root,'scale',1,(.9,)*3);key(root,'scale',s2f(.28),(1.02,)*3);key(root,'scale',s2f(.45),(1,)*3)
# 카메라는 등속에 가깝게
# 조명
sl=bpy.data.lights.new('sun','SUN');sun=bpy.data.objects.new('sun',sl);C.objects.link(sun);sl.energy=SUN[0];sl.color=lin(SUN[1]);sun.rotation_euler=SUN[2];sl.angle=.12
w=bpy.data.worlds.new('w');S.world=w;w.use_nodes=True;nt=w.node_tree;N_=nt.nodes;L=nt.links
bgA=N_['Background'];bgA.inputs[0].default_value=(*lin(AMB[0]),1);bgA.inputs[1].default_value=AMB[1]
bgC=N_.new('ShaderNodeBackground');tc=N_.new('ShaderNodeTexCoord');sx=N_.new('ShaderNodeSeparateXYZ');rp=N_.new('ShaderNodeValToRGB')
L.new(tc.outputs['Window'],sx.inputs[0]);L.new(sx.outputs[1],rp.inputs[0]);rp.color_ramp.elements[0].color=(*lin(BG[0]),1);rp.color_ramp.elements[1].color=(*lin(BG[1]),1);rp.color_ramp.elements[1].position=.8
L.new(rp.outputs[0],bgC.inputs[0]);mx=N_.new('ShaderNodeMixShader');lp=N_.new('ShaderNodeLightPath');L.new(lp.outputs['Is Camera Ray'],mx.inputs[0]);L.new(bgA.outputs[0],mx.inputs[1]);L.new(bgC.outputs[0],mx.inputs[2]);L.new(mx.outputs[0],N_['World Output'].inputs[0])
S.render.engine='CYCLES';S.cycles.device='CPU';S.cycles.samples=spp;S.cycles.use_denoising=True;S.cycles.max_bounces=3;S.cycles.use_adaptive_sampling=True;S.cycles.caustics_reflective=False
S.render.use_persistent_data=True;S.view_settings.view_transform='Standard'
S.render.resolution_x,S.render.resolution_y,S.render.resolution_percentage=1080,1920,pct
S.render.fps=FPS;S.frame_start,S.frame_end=1,END;S.render.image_settings.file_format='PNG';S.render.image_settings.compression=15
S.render.threads_mode='FIXED';S.render.threads=int(os.environ.get('TH','4'))
if anchors:
    J={k:[]for k in anchors}
    for f in range(1,END+1):
        S.frame_set(f);bpy.context.view_layer.update()
        for k,(o,off) in anchors.items():
            m=o.matrix_world;pt=m.translation+Vector(off);q=world_to_camera_view(S,cam,pt);J[k].append([round(q.x*1080,1),round((1-q.y)*1920,1)])
    json.dump(J,open(f'anch{sc}.json','w'))
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f'scene{sc}.blend'))
for f in range(a,b+1,step):
    p=os.path.join(out,f'{f:04d}.png')
    if os.path.exists(p):continue
    t=time.time();S.frame_set(f);S.render.filepath=p;bpy.ops.render.render(write_still=True);print('FRAME',sc,f,round(time.time()-t,2),flush=True)
