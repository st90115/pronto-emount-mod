"""Exit pupil distance from photos, and the defocus ratio from focus moves.  No GUI in here.  MIT licence.

Exit pupil.  An adapter moves the whole lens.  The chief ray to a point of the picture keeps its angle, so a point at distance x from the
centre goes to x (P + e) / P when the lens is e mm farther out (P = exit pupil to sensor at e = 0).  The lens also gets closer to the subject
(distance D), which makes everything D / (D - e) larger.  P can differ from the centre to the edge, so it is measured as a curve.
Photos are compared in small patches; a patch position does not depend on the extension or the distance, so changing these needs no new comparison."""
import math,struct,os
import numpy as np, cv2

HEIGHTS=(14.2,11.36,8.52,5.68,2.84)            # where 0x05 slot B has its five points, mm from the centre
OUTER=(21.3,19.88,17.04)                       # three more in the 117-byte 0x05, out to the corner of full frame
CELLS=(('PRONTO，勾「位置單位 1:1」',0.01),('PRONTO，不勾 1:1',0.0025),('Techart EA9（unclemate 韌體）',0.003))
SENSORS={'ILCE-6300':23.5,'ILCE-7M4':35.9}

# ---------------------------------------------------------------- files
def read_file(fn):
    with open(fn,'rb') as f: return f.read()
def exif(data):
    """focal length (mm), camera model, time and size-independent facts of a JPEG; {} if there is no EXIF"""
    out={}
    if data[:2]!=b'\xff\xd8': return out
    p=2
    while p+4<=len(data) and data[p]==0xFF:
        m=data[p+1]; n=struct.unpack('>H',data[p+2:p+4])[0]
        if m==0xE1 and data[p+4:p+10]==b'Exif\0\0':
            try: _tiff(data[p+10:p+2+n],out)
            except (struct.error,IndexError,ZeroDivisionError): pass
            return out
        if m==0xDA: break
        p+=2+n
    return out
def _tiff(t,out):
    en={b'II':'<',b'MM':'>'}.get(t[:2])
    if not en: return
    def ifd(o):
        for k in range(struct.unpack(en+'H',t[o:o+2])[0]):
            tag,ty,n=struct.unpack(en+'HHI',t[o+2+12*k:o+10+12*k]); raw=t[o+10+12*k:o+14+12*k]; at=struct.unpack(en+'I',raw)[0]
            if tag==0x8769: ifd(at)
            elif tag in (0x0110,0x9003,0x9291) and ty==2: out[tag]=(t[at:at+n] if n>4 else raw[:n]).split(b'\0')[0].decode('ascii','replace').strip()
            elif tag==0x920A and ty==5: a,b=struct.unpack(en+'II',t[at:at+8]); out['focal']=a/b
    ifd(struct.unpack(en+'I',t[4:8])[0])
    out['model']=out.pop(0x0110,''); out['time']=out.pop(0x9003,'')+'.'+out.pop(0x9291,'')

# what a test firmware writes into the focal length field.  base .. base + 999, value x scale
def decode(focal,base,scale):
    """number in the focal length -> mm (or cells), None if it is not one of this kind"""
    if focal is None or scale<=0 or not base-1e-6<=focal<base+999.5: return None
    return (focal-base)/scale

# ---------------------------------------------------------------- photos
WORK=1600
def load_gray(data):
    """8 bit grey picture, WORK pixels wide, as the sensor sees it (never turned), and its full size"""
    im=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_GRAYSCALE|cv2.IMREAD_IGNORE_ORIENTATION)
    if im is None: raise ValueError('不是可以讀的圖檔（請用 JPG）')
    h,w=im.shape
    if w<800 or h<500: raise ValueError('圖太小（%d × %d），請用原始大小的照片'%(w,h))
    return cv2.resize(im,(WORK,round(h*WORK/w)),interpolation=cv2.INTER_AREA),(w,h)
def _disc(im,d):
    if d<1.2: return im
    R=int(math.ceil(d/2))+1; y,x=np.mgrid[-R:R+1,-R:R+1]; k=np.clip(d/2+.5-np.hypot(x,y),0,1).astype(np.float32); return cv2.filter2D(im,-1,k/k.sum())
def _flat(im,s,mask=None):
    """even out brightness: exposure and vignetting are not the same in two photos.  mask: only what both of them show counts"""
    if mask is None: m=cv2.GaussianBlur(im,(0,0),s); return (im-m)/np.sqrt(cv2.GaussianBlur((im-m)**2,(0,0),s)+4)
    w=cv2.GaussianBlur(mask,(0,0),s)+1e-3; m=cv2.GaussianBlur(im*mask,(0,0),s)/w; d=(im-m)*mask; return d/np.sqrt(cv2.GaussianBlur(d*d,(0,0),s)/w+4)
def _warp(im,r,dx,dy,rad=None):
    """take the enlargement r (and rad x h^2, h = half width) and the shift out of im"""
    H,W=im.shape; y,x=np.mgrid[0:H,0:W].astype(np.float32); x-=W/2; y-=H/2; g=r if rad is None else r+rad*(x*x+y*y)/(W/2)**2
    return cv2.remap(im,(x*g+W/2+dx).astype(np.float32),(y*g+H/2+dy).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
def _peak(c):
    _,m,_,(u,v)=cv2.minMaxLoc(c)
    if not(0<u<c.shape[1]-1 and 0<v<c.shape[0]-1): return None
    a,b,d=c[v,u-1],c[v,u],c[v,u+1]; p,q=c[v-1,u],c[v+1,u]
    return m,u+(a-d)/(2*(a+d-2*b)-1e-9),v+(p-q)/(2*(p+q-2*b)-1e-9)
def _coarse(a,b):
    """enlargement and shift of b against a, without knowing anything: 1/4 size, all ratios from 0.80 to 1.30"""
    A=cv2.resize(a,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA); B=cv2.resize(b,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA); best=(-1,1,0,0)
    A,B=[cv2.GaussianBlur(i,(0,0),2.5) for i in (A,B)]; A,B=_flat(A,20),_flat(B,20); H,W=A.shape; my,mx=int(H*.16),int(W*.16)
    def at(r):
        T=_warp(A,1/r,0,0)[my:H-my,mx:W-mx] if r>=1 else A[my:H-my,mx:W-mx]; Q=B if r>=1 else _warp(B,r,0,0)
        if r<1: T=T[:]
        p=_peak(cv2.matchTemplate(Q,T,cv2.TM_CCOEFF_NORMED)); return None if p is None else (p[0],r,(p[1]-mx)*4*(1 if r>=1 else r),(p[2]-my)*4*(1 if r>=1 else r))
    for r in np.arange(.80,1.301,.01):
        q=at(float(r)); best=max(best,q) if q else best
    for r in np.arange(best[1]-.01,best[1]+.0101,.002):
        q=at(float(r)); best=max(best,q) if q else best
    return best
def compare(a,b):
    """a = reference, b = the other photo (both WORK wide).  Returns dict: ratio, patches (x, y in a; x, y in b, from the centre, pixels of WORK), corr, blur"""
    a=a.astype(np.float32); b=b.astype(np.float32)
    if a.shape!=b.shape: raise ValueError('照片大小和基準照片不同（裁切過，或直橫不同）')
    H,W=a.shape; c,r,dx,dy=_coarse(a,b)
    if c<.35: raise ValueError('和基準照片對不起來（畫面不同、太模糊，或細節太少）')
    # which blur makes them alike: the sharper of the two gets it (diameter in pixels, + = the reference)
    bw=_warp(b,r,dx,dy); m=slice(H//5,H-H//5,1),slice(W//5,W-W//5,1); half=lambda i: cv2.resize(i,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA)
    ah,bh=half(a),half(bw); mh=slice(H//10,H//2-H//10),slice(W//10,W//2-W//10)
    def alike(d):
        p,q=(_disc(ah,d/2),bh) if d>=0 else (ah,_disc(bh,-d/2)); return float(cv2.matchTemplate(_flat(p,25)[mh],_flat(q,25)[mh],cv2.TM_CCOEFF_NORMED)[0,0])
    ds=[0,3,6,10,15,21,28,36,46,58,72,90]; ds=[-d for d in ds[:0:-1]]+ds; sc={d:alike(d) for d in ds}; d0=max(sc,key=sc.get)
    q=np.zeros(14); q[0]=r; q[3],q[4]=dx,dy; R=56; S=26; rng=np.arange(-W/2,W/2,1,np.float32),np.arange(-H/2,H/2,1,np.float32); gx,gy=np.meshgrid(*rng); a0=_disc(a,d0) if d0>0 else a; pts=None
    def look(q,R,S,step,least,keep=None):
        """small patches of a, looked for in b after b has been brought into place with q.  Returns the points in a and in b"""
        rb=int(math.ceil(abs(d0)/2)); lo=R+max(S,rb)+1; w2=2+(rb if d0<0 else 0)          # what is blurred here has no neighbours beyond the edge
        mx,my=_place(gx,gy,q,W); inside=((np.abs(mx)<W/2-w2)&(np.abs(my)<H/2-w2)).astype(np.float32); bx=cv2.remap(b,(mx+W/2).astype(np.float32),(my+H/2).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
        if d0<0: bx=_disc(bx,-d0/q[0])
        A,Bx=_flat(a0,40,inside),_flat(bx,40,inside); sums=cv2.integral(inside); out=[]
        for cy in range(lo,H-lo,step):
            for cx in range(lo,W-lo,step):
                m=R+S; n=sums[cy+m,cx+m]-sums[cy-m,cx+m]-sums[cy+m,cx-m]+sums[cy-m,cx-m]
                if n<4*m*m-.5 or (keep is not None and not keep(cx-W/2,cy-H/2)) or a[cy-R:cy+R,cx-R:cx+R].std()<3: continue
                p=_peak(cv2.matchTemplate(Bx[cy-m:cy+m,cx-m:cx+m],A[cy-R:cy+R,cx-R:cx+R],cv2.TM_CCOEFF_NORMED))
                if p is None or p[0]<least: continue
                x,y=cx-W/2,cy-H/2; X,Y=_place(np.array([x+p[1]-S]),np.array([y+p[2]-S]),q,W); out.append((x,y,X[0],Y[0]))
        return np.array(out).reshape(-1,4)
    def solve(p,turn):
        x,y,X,Y=p.T; C=_cols(x,y,W); use=[0,1,3,4,5] if turn==0 or len(p)<80 else list(range(14)); A=np.r_[np.column_stack([C[k][0] for k in use]),np.column_stack([C[k][1] for k in use])]; v,k,_=_robust(A,np.r_[X,Y],slack=.15); q=np.zeros(14); q[use]=v; return q,k[:len(x)]&k[len(x):]
    for turn in range(3):
        p=look(q,R,S,44,.75)
        if len(p)<25: raise ValueError('可以比對的地方太少（細節不夠或太模糊）')
        q,k=solve(p,turn); S=16; pts=p[k]
        if len(pts)<25: raise ValueError('比對結果太亂（主體或相機動過？）')
    # the corners: the large patches do not fit there, but by now the place is known to a pixel or so and small ones will do
    mx,my=np.abs(pts[:,0]).max()+8,np.abs(pts[:,1]).max()+8; far=look(q,30,10,24,.85,lambda x,y:(abs(x)>mx or abs(y)>my) and math.hypot(x,y)>.62*W/2); n0=len(pts)
    if len(far)>7: pts=np.r_[pts,far]; q,k=solve(pts,2); pts=pts[k]
    x,y,X,Y=pts.T; z=0*x; v,_,_=_robust(np.r_[np.c_[x,z+1,z,-y],np.c_[y,z,z+1,x]],np.r_[X,Y],slack=.15)
    hist=np.histogram2d(x,y,bins=(4,3),range=((-W/2,W/2),(-H/2,H/2)))[0]
    C=_cols(x,y,W); e=np.r_[sum(a*c[0] for a,c in zip(q,C))-X,sum(a*c[1] for a,c in zip(q,C))-Y]
    return dict(ratio=float(v[0]),pts=pts,corr=sc[d0],blur=d0,noise=1.4826*float(np.median(np.abs(e))),shift=math.hypot(q[3],q[4]),empty=int((hist<3).sum()),size=(W,H))
def _cols(x,y,W):
    """how a point can move from one photo to the next: larger (three terms, even powers of the height), shifted, turned.  Pressing the key turns the camera a little, and with a wide angle that does not shift the
    picture evenly: with a lens that is round about its axis, a turn about the vertical moves the point (x, y) by A(h) (1, 0) + B(h) x (x, y), whatever its distortion.  Hence the eight terms at the end.
    They are even, the enlargement is odd, so one cannot be taken for the other"""
    u,v=x*(2/W),y*(2/W); h=u*u+v*v; o=1+0*u; z=0*u; return [(x,y),(x*h,y*h),(x*h*h,y*h*h),(o,z),(z,o),(-y,x),(h,z),(h*h,z),(u*u,u*v),(h*u*u,h*u*v),(z,h),(z,h*h),(u*v,v*v),(h*u*v,h*v*v)]
def _place(x,y,q,W):
    X=0*x; Y=0*y
    for a,(c,d) in zip(q,_cols(x,y,W)):
        if a: X=X+np.float32(a)*c; Y=Y+np.float32(a)*d
    return X,Y
def _robust(A,b,w=None,slack=.02):
    """least squares that leaves out what does not fit: solution, mask of what was used, scatter.  slack (pixels): so much is never held against a point, the model itself is not exact"""
    w=np.ones(len(b)) if w is None else w; keep=np.ones(len(b),bool); sg=0
    for _ in range(8):
        q=np.linalg.lstsq(A[keep]*w[keep,None],b[keep]*w[keep],rcond=None)[0]; e=np.abs((A@q-b)*w); sg=1.4826*float(np.median(e[keep]))+1e-9; n=e<3.5*sg+slack
        if (n==keep).all() or n.sum()<A.shape[1]+4: break
        keep=n
    return q,keep,sg

# ---------------------------------------------------------------- exit pupil
REF=14.2                                       # the overall value is the mean over the picture out to here (mm from the centre), the outermost point of the six bytes of slot B; the same for every camera
def _mean(p): return 2/(p+2)                   # mean of (h / REF) ^ p over the area of that circle
def _powers(pts,mm):
    """terms of the curve: a lens is round about its axis, so only even powers of the height are possible; how many depends on what the photos show"""
    n=sum(len(p) for p in pts); r=max(float(np.percentile(np.hypot(p[:,0],p[:,1]),99)) for p in pts)*mm; return ([2,4,6] if r>15 and n>=300 else [2,4] if n>=100 else [2]),r
def _terms(p,mm,pw): h=np.hypot(p[:,0],p[:,1])*mm/REF; return [h**w for w in pw]
def _photo(p,H,g=1.0):
    """one photo by itself: X / g - x = (a0 + a1 h^2 ...) x + what does not matter (_rest).  Returns the coefficients and the mask of the points that fit"""
    x,y,X,Y=p.T; N=_rest(p); A=np.r_[np.column_stack([x]+[x*h for h in H]+[c for c,_ in N]),np.column_stack([y]+[y*h for h in H]+[c for _,c in N])]; b=np.r_[X/g-x,Y/g-y]; q,keep,_=_robust(A,b,slack=.15); k=keep[:len(x)]&keep[len(x):]; return q,k
def _rest(p):
    """shift, turn and, with enough points, the even terms of _cols"""
    m=np.abs(p[:,:2]).max(); C=_cols(p[:,0],p[:,1],2*m); return C[3:] if len(p)>=80 else C[3:6]
def enlargement(pts,size,sensor):
    """how much larger the picture is than the reference: mean over the area out to REF, so that it does not depend on how far out the two photos could be compared"""
    mm=sensor/size[0]; pw,_=_powers([pts],mm); q,_=_photo(pts,_terms(pts,mm,pw)); return float(1+q[0]+sum(a*_mean(w) for a,w in zip(q[1:],pw)))
def shape(ph,mm,start):
    """ph: (points, growth) of every photo.  All of them show the same curve, each with its own strength s: X / g - x = s C(h) x + shift + turn, C = 1 on the average out to REF.
    start: strengths to begin with.  Returns the strengths, powers and coefficients of C, how far out the photos reach (mm), number of points"""
    pw,reach=_powers([p for p,_ in ph],mm); s=np.array(start,float); b=np.zeros(len(pw)); P=[]
    for p,g in ph: k=_photo(p,_terms(p,mm,pw),g)[1]; p=p[k]; P.append((p,[h-_mean(w) for h,w in zip(_terms(p,mm,pw),pw)],g,_rest(p)))
    n=len(P); at=np.cumsum([0]+[1+len(N) for *_,N in P]); m=at[-1]; at=at[:-1]
    for _ in range(12):                        # Gauss-Newton: strengths, curve, shift and turn of every photo at once
        A=[];B=[]
        for i,(p,H,g,N) in enumerate(P):
            x,y,X,Y=p.T; C=1+sum(a*h for a,h in zip(b,H)); zx=np.zeros((len(x),m)); zy=zx.copy(); j=at[i]; zx[:,j]=C*x; zy[:,j]=C*y
            for l,(c,d) in enumerate(N,1): zx[:,j+l]=c; zy[:,j+l]=d
            A+=[np.column_stack([zx]+[s[i]*h*x for h in H]),np.column_stack([zy]+[s[i]*h*y for h in H])]; B+=[X/g-x-s[i]*C*x,Y/g-y-s[i]*C*y]
        q=np.linalg.lstsq(np.vstack(A),np.concatenate(B),rcond=None)[0]; s=s+q[at]; b=b+q[m:]
        if np.abs(q[at]).max()<1e-10 and np.abs(q[m:]).max()<1e-8: break
    return s,pw,b,reach,sum(len(p) for p,*_ in P)
LOW=.5                                         # mm: closer to the stop than this the position sensor of the PRONTO cannot be trusted
def line(pt,er,free=True):
    """pt: (extension, strength) of the photos other than the reference, which has strength 0 and the extension er.  The strength grows in proportion to the extension, so all of them lie on one line.
    Every reading has an error, that of the reference too: the position sensor of the PRONTO hardly changes near the inner stop and reads 0 to 0.2 mm there, when the lens may be 0.2 mm farther in.
    Returns (1 / slope = exit pupil + extension of the reference, extension of the reference on that line, readings that fit, whether the reference's does)"""
    E=np.array([e for e,_ in pt]); S=np.array([v for _,v in pt]); n=len(pt); d=E-er
    plain=(float((d*d).sum()/(d*S).sum()) if (d*S).sum() else float('nan'),er,np.ones(n,bool),True)
    if not free or n<3 or np.ptp(E)<1.4: return plain
    X=np.r_[0,S]; Z=np.r_[er,E]; lim=.12; best=None; low=er<LOW and n>3          # so near the stop the reading of the reference is no help when there are enough others
    for i in range(n+1):
        for j in range(i):
            if abs(Z[i]-Z[j])<.5 or X[i]==X[j] or (low and j==0): continue
            k=(Z[i]-Z[j])/(X[i]-X[j])
            if not 5<k<1000: continue
            w=np.abs(Z-Z[i]-k*(X-X[i])); q=np.minimum(w,.3)[int(low):].sum()
            if best is None or q<best[0]: best=(q,w<=lim)
    if best is None: return plain
    ok=best[1]
    for _ in range(6):
        ok[0]&=not low
        if ok.sum()<3 or len(set(np.round(Z[ok],1)))<3: return plain
        k,b=np.polyfit(X[ok],Z[ok],1); new=np.abs(Z-b-k*X)<=lim; new[0]&=not low
        if (new==ok).all(): break
        ok=new
    return (float(k),float(b),ok[1:],bool(abs(er-b)<=lim)) if abs(b-er)<.8 and k>0 else plain
def growth(e,er,D):
    """enlargement from the lens getting closer to the subject; D = 0: far away"""
    return (D-er)/(D-e) if D else 1.0
def pupil_from_ratio(r,e,er,D=0.0):
    """exit pupil at e = 0 from one enlargement r between extension er (reference) and e"""
    g=r/growth(e,er,D)-1
    if abs(e-er)<1e-6 or g==0: return None
    p=(e-er)/g-er; return p if 0<p<5000 else None
class Bad(ValueError): pass
def extension(r,P0,D=0.0,focal=0.0,er=0.0):
    """How far (mm) the lens is out when the picture is r times as large as with the lens er mm out (0 = all the way in).  P0: exit pupil with the lens all the way in, D: distance of the subject (mm, 0 = far away).
    focal (mm) not 0: the lens has been focused on the subject; what this takes more than infinity is left out, so the result is where infinity is"""
    if not .5<r<2: raise Bad('放大率要在 0.5–2')
    if not P0>0: raise Bad('出瞳距離要大於 0')
    if D and D<300: raise Bad('景物距離至少 0.3 m（0 = 非常遠）')
    e=r*(P0+er)-P0
    if D:                                      # r = (P0 + e) / (P0 + er) x (D - er) / (D - e)
        k=r*(P0+er)/(D-er); e=(k*D-P0)/(1+k)
        if focal: e-=focal*focal/(D-focal)
    return e
LIKELY=(15,200)                                # exit pupils of real lenses, mm; anything else is a wrong input
def order(rows):
    """Do the extensions go the same way as the enlargements?  rows: dicts e, r.  Returns (all of them the wrong way round, the rows that do not fit, the fewest that explain it)"""
    n=len(rows); pairs=[(i,j) for i in range(n) for j in range(i) if abs(rows[i]['r']-rows[j]['r'])>.0015]
    wrong=lambda i,j: (rows[i]['e']-rows[j]['e'])*(rows[i]['r']-rows[j]['r'])<=0; bad=[p for p in pairs if wrong(*p)]
    if not bad: return False,[]
    if len(bad)==len(pairs) and all(rows[i]['e']!=rows[j]['e'] for i,j in pairs): return True,list(rows)
    out=[]
    while bad:                                 # leave out the one with the most contradictions until none is left; with a tie, name both
        c=[sum(k in p for p in bad) for k in range(n)]; m=max(c); k=[i for i in range(n) if c[i]==m]
        if len(k)>1 and m==1: k=[i for i in range(n) if c[i]]
        else: k=k[:1]
        out+=k; bad=[p for p in bad if not set(p)&set(k)]
    return False,[rows[i] for i in sorted(set(out))]
def pupil(rows,D=0.0,travel=1.0,inf=0.0,sensor=23.5,heights=HEIGHTS,err=2.0,free=True):
    """rows: dicts e (mm), r (enlargement against the reference), ref (bool), pts (or None), size.  travel: true mm per mm told by the adapter; inf: where infinity is, mm out.
    free: with enough photos the reading of the reference is only one of several (line).  Everything returned is the exit pupil with the lens at infinity.
    A chief ray that ends at height h with the reference moves by (e - er) h / (P + er) when the lens moves from er to e: this is all that is used"""
    ref=[q for q in rows if q['ref']]; o=[q for q in rows if not q['ref']]
    if len(ref)!=1: raise Bad('要有一張基準（放大率 1）')
    if D<0 or (D and D<300): raise Bad('主體距離太近（至少 300 mm；0 = 很遠，不修正）')
    if not .5<=travel<=2: raise Bad('伸出量修正要在 50–200 %')
    if not o: raise Bad('至少要兩張伸出量不同的照片（或兩列資料）')
    er=b=ref[0]['e']*travel; E=[q['e']*travel for q in o]; ph=[i for i,q in enumerate(o) if q.get('pts') is not None and len(q['pts'])]; cv=None
    for _ in range(3):                         # the place of the reference changes the growth a little
        G=[growth(e,b,D) for e in E]; S=[q['r']/g-1 for q,g in zip(o,G)]
        if ph:
            mm=sensor/o[ph[0]]['size'][0]; cv=shape([(o[i]['pts'],G[i]) for i in ph],mm,[S[i] or 1e-6 for i in ph])
            for i,v in zip(ph,cv[0]): S[i]=float(v)
        good=[i for i in range(len(o)) if (E[i]-b)*S[i]>0 and abs(E[i]-b)>1e-6]
        if not good: raise Bad('伸出量和放大率不合理：伸出較多的照片應該放大較多。請檢查伸出量，至少要有兩個不同的伸出量')
        k,b1,fit,rok=line([(E[i],S[i]) for i in good],er,free); done=abs(b1-b)<1e-4; b=b1
        if done: break
    P0=k-b; each={id(o[i]):(E[i]-b)/S[i]-b+inf for i in good}; sus=[(o[i],(b+k*S[i])/travel) for i,f in zip(good,fit) if not f]; use=[i for i,f in zip(good,fit) if f]
    left=[]
    if len(use)>1:
        for x in use: l=line([(E[i],S[i]) for i in use if i!=x],er if rok else b,free and len(use)>3); left.append(l[0]-l[1])
    sd=math.sqrt(sum((v-sum(left)/len(left))**2 for v in left)*(len(left)-1)/len(left)) if len(left)>1 else None; P=P0+inf
    res=dict(P=P,each=each,bad=[id(q) for i,q in enumerate(o) if i not in good],curve=None,err=math.hypot(P*err/100,sd or 0),n=len(use)+1,er=ref[0]['e'],base=b/travel if b!=er else None,refok=rok,sus=sus,span=max(abs(E[i]-b) for i in use),ratio={id(q):g*(1+v) for q,g,v in zip(o,G,S)})
    if cv:
        s,pw,co,hm,pn=cv; C=lambda h: 1+sum(a*((h/REF)**w-_mean(w)) for a,w in zip(co,pw)); at=lambda h: h*(P0+b)/(P0+inf); cur=[]          # height with the reference of the ray that is at h at infinity
        for h in heights: c=C(at(h))/k; p=1/c-b+inf if c>0 else None; cur.append((h,p if p and p<5000 else None,at(h)<=hm*1.02))
        # much farther out than the photos can be compared the curve is not to be trusted: go on with the step of the last two points, in 1 / P as slot B counts
        near=hm+2.7; ok=sorted((h,p) for h,p,m in cur if at(h)<=near and p)
        if ok:
            (h1,p1),(h0,p0)=ok[-1],ok[-2] if len(ok)>1 else ok[-1]; kk=(1/p1-1/p0)/(h1-h0) if h1>h0 else 0; far=lambda h: 1/p1+kk*(h-h1)
            cur=[(h,p,m) if h<=h1 else (h,1/far(h) if far(h)>1/5000 else None,m) for h,p,m in cur]
        res.update(curve=cur,reach=hm*(P0+inf)/(P0+b),points=pn)
    return res
def slot_b(ps,outer=()):
    """0x05 slot B (type 0) from the exit pupils at 14.2, 11.36, 8.52, 5.68, 2.84 mm; one value = flat.  Returns the bytes and whether a step had to be cut.
    P = 16384 x 2^exponent / mm, the inner points as differences that are subtracted going inward (E-mount-protocol-RE, optical_data.md).
    outer: those at 21.3, 19.88, 17.04 mm for the 9 bytes of the 117-byte 0x05 (the last three are pl[99..101]).  They are added going outward from the first value, the innermost of them last"""
    ps=list(ps); outer=list(outer)
    if any(p is None or not 10<=p<=273 for p in ps+outer): return None,False
    for cut in (False,True):
        for e in (2,1,0):                      # the finest scale on which the first value and every step have room
            v=[round((16384<<e)/p) for p in ps]; w=[round((16384<<e)/p) for p in outer[::-1]]
            if v[0]>0x7FF: continue
            i=[a-b for a,b in zip(v,v[1:])]; o=[b-a for a,b in zip(v[:1]+w,w)]
            if cut or all(-128<=d<=127 for d in i+o):
                lim=lambda d: max(-128,min(127,d))&255; return bytes([(e<<4)|(v[0]>>8),v[0]&255]+[lim(d) for d in i]+[0]*(5-len(v))+[lim(d) for d in o[::-1]]),cut
    return None,False
def slot_b_read(b):
    """exit pupils (mm) from 6 or 9 bytes of slot B, from the outside to the centre: the other way round, to check"""
    s=lambda v: v-256 if v>127 else v; e=b[0]>>4; v=(b[0]&15)<<8|b[1]; inner=[v]; outer=[]; w=v
    for x in b[2:6]: inner.append(inner[-1]-s(x))
    for x in b[6:9][::-1]: w+=s(x); outer.insert(0,w)
    return [(16384<<e)/x for x in outer+inner]

# ---------------------------------------------------------------- defocus ratio
def told(v,far=False):
    """a ratio typed as itself (4.5) or as the focal length the test BIN writes (2045 near, 2553 far)"""
    if v<1000: return v
    k=decode(v,2500 if far else 2000,10)
    if k is None or not 0<k<50: raise Bad('「%s」要填 %s 的焦距數字，或直接填比例（例如 4.5）'%(('遠的','2501–2999') if far else ('近的','2001–2499')))
    return k
def best(near,far=None):
    """the ratio to go by.  In a simulated camera the near ones scatter by 6 %, the far ones by 2 %: the mean of both where they agree.  Far ones that are much larger only say that the picture was too blurred"""
    return (near+far)/2 if far and near/1.3<=far<=1.3*near else near
def suggest(v):
    """whole number for the firmware.  Too small only takes one more step, too large may go back and forth: an error upwards counts double, so it is rounded up from two thirds on"""
    return max(1,math.floor(v+1/3+1e-9)) if v<6 else round(v)
def defocus2(groups,now,cell,travel=1.0,cut=0.25,split=0.45):
    """as defocus, for groups in mm: the near ones (up to split) and the far ones apart, since a body asks for too little when the picture is very blurred.
    The result is that of the near ones, with the far ones in far; without near or without far ones it is plain defocus"""
    far=[bool(d is not None and abs(d)>split) for _,d in groups]
    if all(far) or not any(far): return defocus(groups,now,cell,travel,cut)
    part=[]
    for f in (False,True):
        ix=[i for i,x in enumerate(far) if x==f]
        try: part.append((ix,defocus([groups[i] for i in ix],now,cell,travel,cut)))
        except Bad: return defocus(groups,now,cell,travel,cut)
    each=[None]*len(groups); used=[False]*len(groups)
    for ix,r in part:
        for i,a,b in zip(ix,r['each'],r['used']): each[i]=a; used[i]=b
    return dict(part[0][1],each=each,used=used,far=part[1][1])
def defocus(groups,now,cell,travel=1.0,cut=0.25):
    """groups: (asked, done) distances of each focus run in the same unit; now = ratio in the firmware during the test; cell = mm of one position step.
    cut: leave out groups farther than this share from the median (0 = none).  true ratio = now x done / asked"""
    if not now>0: raise Bad('測試時的離焦比例要大於 0')
    if not cell>0: raise Bad('一格的大小要大於 0')
    if not .5<=travel<=2: raise Bad('伸出量修正要在 50–200 %')
    each=[]
    for a,d in groups:
        if a is None or d is None or a==0 or d==0 or (a>0)!=(d>0): each.append(None)
        else: each.append(now*d/a)
    ok=[v for v in each if v is not None]
    if not ok: raise Bad('沒有可以用的資料：每組都要有「要求的距離」和「到清楚位置的距離」，方向相同')
    m=float(np.median(ok)); used=[v is not None and (not cut or len(ok)<4 or abs(v-m)<=cut*m) for v in each]
    a=sum(abs(g[0]) for g,u in zip(groups,used) if u); d=sum(abs(g[1]) for g,u in zip(groups,used) if u)
    if not a: raise Bad('各組差太多，沒有一組可以用')
    k=now*d/a; v=[x for x,u in zip(each,used) if u]; n=len(v)
    # scatter of the mean: each group against the result, weighted by its length
    se=now*math.sqrt(sum((abs(g[1])-k/now*abs(g[0]))**2 for g,u in zip(groups,used) if u)*n/max(n-1,1))/a if n>1 else None
    return dict(k=k,se=se,mm=k*cell*travel,each=each,used=used,n=n)
