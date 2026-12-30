"""Makes the PRONTO test BIN: the stock firmware V1.03 with the patches of pronto_core.py (adapter declaration, precise stop) and the test program test_fw.c behind them.  MIT licence."""
import struct,base64
try: import pronto_core as c
except ImportError:          # in the repository it lies one folder up and serves both programs
    import os,sys; sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import pronto_core as c
VER=6
AT=0x0802C000; CFG=40; MAGIC=b'TST1'
# >>> test_fw.c, compiled (written by build_blob.py)
SYM=dict(tick=0x0802C028,msg=0x0802C3A0,fnkey=0x0802C6C8)
CODE=(
    'm`m`r)A$HQ1NFdDg|HfEl}nmJ0nh;OllzoPlK4?D1uF;9l1r2L@-PD{kxK*70U{c41+ehF8F`ZUQXt{604n#<j7kxB0r39<04ed&8gZI(ntL2#VzF9!8o7l_0V3LS=I68d7yt#Zz3A{j0Pu#pflJtl'
    '_vZjA+R=VW5_kYA*3p`J04f0R|A5+Qdr6`iibBoVTYD3+c}to?$k}vCcuQ|cv-r?3viTHHviTN303nfb(D(=i5Mq#g0Wgqs5PO@lNV(B^04c`Mk$V6s!_fgDk#iG+zvqy9Ah|&D0TI!G6N97Y0VdXS'
    '(t21M60?Nr<aVa(<aV~Q11>w+fa>6KqU+#t3o13;04&VEPw)T?Pw)W@04UVI04D(_yhSO{2J40gx<Vz~0_%bTmO{+G03rb*O-Zr&7;xSj04}({c0v>`S>3Vu8eku?n;QTtxW8LM3@Z=aPlL;OLrMrM'
    'oWB7x%W)HW2rEDKU#|f(6LMSU3P#=M03#2Bi*Zkb04nOxIZm>91}6vm0$~6nGjdFah=<LGHc0_833<}8kwUU@KlVbe&FKI$&FKO&lR_%n-RS~A-RS@^04zSx04O}r+W^S`ll%1Zk^AuR3q&SN03ik@'
    'ib6Kr03hIW0PqC+;9>zF0Pq0&0V88_Pw@XUAY)@=80P>gt<XC}1MAasTM!F_yypk|17HNLu=zYdu=zd!04&tM03iV(1?zzUAVg945KJIMLHH01QTPZ90Wd-M2n+!;xaSK*8v!6hll$=V!{-M30Yw2Z'
    '=#Qi801&8$zUKhH01yBmR8v$j00aOa0096X04M+;022Tp0KftWfH(mF;FAOZ00sac+Is*hKlIS9T6zE~fAq|*ntK2$KlI418)`)MAY$VhlR|&?!LBV!T56;kEJ~C@fA+er03zCRntYWI67T{K0`LI?'
    'PwGVgCQ1^}6p2xZC`1J!u>11z0_%bT2^)YKNJB`!126>Zpa2|75qbb37vLB~0P6q{DIwB%u>0}!0s9mHP%uzKWFoNp^6)AssJ|*8>E{sZKmbU;12BLP0Wyk00onvA_0bGU6ezO!7$CU66d-{Z5E?Nk'
    '3*8DzviM*ilClIkkwU-rh^_!D2)_tMgXRcEf#v|e04M+;@JRvy0KftW00aOaE$Q$_u}iW@9B8shkoct_j6%|~2+<ZQ0PuZ*2G|5DM9>N<0Ptjiz3A|V8!7<sUx6qp_|d3J()b7!8hijMK=AK?T6_U2'
    '0P^dAnrck)P&0}ennIMn03rb*n@a#7!|4eT7<2-$Saex@0Wn#004mwgnM#uQ@*o2$K=9UpmrIlQQXm8M0CNB;0PxFzv-s2ifU-dH=QEf>sJ|FS0QR^rz3A{q0Pv8ykochxkock?LFxh_q45<0V=A-Q'
    'kod45hfIY{g-(M{0`NcrT5|(A6Cj8}rqTfM09*|9v}m08pd}nS(y}fpoY*2n5_$kCn9vYJh(eXvocN$694ZUYocN$69V!RVocN$6A1VXTocN$6JSyDLmH6@?11i|imiSR11uE3hT6zE~(b1ZED!D-N'
    '0Uo3H3g8-Z+H=?V2qoHKocN$694f-locN$69V!LTTuM*y01Sfo3&6PNnD_zUnD_!9nD_*M81M%OPU-?K7tvcvviQ)zuJwRYANq{^qU#I--}pR{nfMIAyzu}J7tp-%#}As=4DkUBiTDh_mFKwe1P=ny'
    '5BiSs>gTxe1`mwUOG=XXDj?Fb9{U3F;OBzs;(V;@;(WaE0}p@qey>mP0Sbxu44~im1fjb4(4eXK79c!IsrVG2lK4`Px$yuGtkJyn`fsV+xbXlFfAnRqzV(1#qTRCiU?7sR0`~uMmPMP~S?2*F8t1e4'
    '&;T>%T6#jc*m-0kPxN|m68iuWn0XLHFy~rp*?h9=K@SGq03upr9!uD20QLG{B<E2aSz`bx_Rs+-1JM|30QSTX8s`Bz0_)Op1M6Y}5%2*IlK8S9Pw)l-63_wr0y07Jh%mDGJTL$&xW8LM2s6X;3ll){'
    '=Q5K*)W5(OfEfGc0s8_ov-vsz04TV>Kth1BK=S7^m_n$(7)Ai~dSL7304M+;00jUbR8v$j01yBm0096X00aOal*s}J00sac00ICY0U{c73QLptQ6L2>1kjWCQ7{K9fAo;9220cU2qgpcz*Aach~~ZM'
    '@J9gfRk#4Z00aOa01yBm5VavollUYMPw)Uz0r39-DX{?|8Fv69!uTLG5WN_8()b`WV=MXC7)u&x7)zQ$0nh;OHTV}x8h8Tm{{sLj?9mlU6-ko#@*o2$3egWr6L~waQ+Y~x0W-7v^6&!t5Hs7d2}%q|'
    'Q*i?%fcWx20U!`@2r~d6kaE4~5I`~b69544Ew})`00aOa04M+;R8v$j022Tp0096X0KftW3rY-06Gi|aLihv=ibDI*2}&AZPw@XTT4PW4oN`)&21?TS2qoHK!|4bja7O^Y04M+;$S43HR8v$j01yBm'
    '7)rAEU@#!+;BcF=m_n$(7)Fx#QZRzBOSuzEv-r?3o3g_i04un^TS5UV7~Kv^gR-Ld)G)I6&@h{_gF>vo1S0|?g80NRPw)U!Lh=xD!}vfX1xp4<8)^ZQ0<aiI0<dsL00aOa00sac0KftWl*s}JE$Q%2'
    'P)z_Lu6e7l5k>|ljzTNkRuBTO03ne=N811;-}orONKTyi2H*f74*Lc30h0tq14a$;SO`z>1_@8_WD1l*Q`<|iy!Z?d8v#K>S_ldt0Q&(VvitM%K=Shtm_n$(7)C3wz3A|d2m1kBy!kvZgX-gSr0e5!'
    'q_VX2G=G%803-n<ghCF{Dy#(Sf&|0s0~5UYI>1EuP#l{80Wy>O{PRTkpgaLFu;&0HSNH^54e<yJ7)BgMT=)d*u0^!JPw)W_Pw)T^1n~g`a75I<Pw)W_Pw)T^qC#^-?9qlo0o$HJn%e;}mFK?k01pk&'
    '11byM0;vI?QTQYfNgDtuxW7q43i|=^xk4G-_k39RBoGJj0Sh-ohWHb(hxoD(3Ht$IvH3c1vH3g@057<|e?kB$xW7q46Z(hq5c+}e0W^H)04M+;0KftW2ucbgLqiaUqV*V3*|Nj)2P1;`V-SM)VGx4&'
    'WH5sGVlZ$=04M+;00000000000R;dK00093000000000000096000007ytkO000002mk;80000000000000aC'
    )
# <<<
MARK=AT+CFG-4                       # last word of the settings block: version of the test program, 'TB'
NEAR,FAR=0.0,4.4
class Bad(ValueError): pass
def best_distance(focal,out=0.9):
    """subject distance (m) at which the lens is some 0.9 mm out from infinity, so that there is room on both sides"""
    return max(.25,(focal*focal/out+focal)/1000.0)
def is_test(raw):
    o=16+MARK-c.BASE; return len(raw)>=o+4 and raw[o+2:o+4]==b'TB'
def check(o):
    def need(k,m):
        if not k: raise Bad(m)
    need(1<=o['focal']<=255 and o['focal']==int(o['focal']),'焦距要是 1–255 的整數')
    need(1<=o['ratio']<=99 and o['ratio']==int(o['ratio']),'測試用的離焦比例要是 1–99 的整數')
    need(1.0<=o['maxf']<=22,'最大光圈要在 f/1.0–22')
    need(6<=o['groups']<=20 and o['groups']==int(o['groups']),'次數要是 6–20 的整數')
    need(.2<=o['near']<=.4,'近的移開距離要在 0.2–0.4 mm')
    need(.5<=o['lo']<=o['hi']<=1.5,'遠的移開距離要在 0.5–1.5 mm，而且前面的不能大於後面的')
    need(0<=o['cut']<=90,'剔除偏差要在 0–90 %')
    p=o['stops']; need(2<=len(p)<=8,'出瞳測試的位置要有 2–8 個')
    need(p[0]<=1.5,'第一個位置要在 1.5 mm 以內')
    need(all(b-a>=.2 for a,b in zip(p,p[1:])),'位置要由小到大，每個至少差 0.2 mm')
    need(all(0<=x<=5 for x in p),'位置要在 0–5 mm')
def patches(img,o):
    """the program and its four connections.  img = image without the 16 byte header"""
    off=lambda a:a-c.BASE; img=bytearray(img)
    if len(img)>off(AT): raise Bad('基本韌體太大，放不下測試程式')
    img+=b'\0'*(off(AT)-len(img)); code=base64.b85decode(CODE)
    unit=lambda mm:int(round(mm*100)); st=[unit(x) for x in o['stops']]; st+=[0]*(8-len(st))
    cfg=MAGIC+struct.pack('<4B4H8HI',int(o['groups']),len(o['stops']),int(round(o['cut'])),unit(o['near']),unit(o['lo']),unit(o['hi']),int(o['ratio']),65,*st,c.PST_SYM['start']|1)
    cfg=cfg.ljust(CFG-4,b'\0')+struct.pack('<H',VER)+b'TB'; assert len(cfg)==CFG
    from keystone import Ks,KS_ARCH_ARM,KS_MODE_THUMB
    ks=Ks(KS_ARCH_ARM,KS_MODE_THUMB); asm=lambda s,a:bytes(ks.asm(s,a)[0]); img+=cfg+code
    def target(a):
        h,l=struct.unpack_from('<HH',img,off(a)); s=h>>10&1; assert h&0xF800==0xF000 and l&0xD000==0xD000,hex(a)
        return a+4+((-(s<<24))|(1^(l>>13&1)^s)<<23|(1^(l>>11&1)^s)<<22|(h&0x3FF)<<12|(l&0x7FF)<<1)
    def add(s):
        while len(img)%4: img.append(0)
        a=c.BASE+len(img); img.extend(asm(s,a)); return a
    def bl(a,t): img[off(a):off(a)+4]=asm('bl 0x%08x'%t,a)
    bl(0x08022EBC,add('push {r4,lr}\nbl 0x%08x\npop {r4,lr}\nb.w 0x%08x\n'%(SYM['tick'],target(0x08022EBC))))          # every pass of the main loop
    assert target(0x08022EEE)==0x08020B64; bl(0x08022EEE,add('push {r4,lr}\nbl 0x%08x\npop {r4,lr}\nb.w 0x08020B64\n'%SYM['msg']))      # every message
    assert target(0x08022F26)==0x08022F8C; bl(0x08022F26,SYM['fnkey'])                                                  # Fn, short press
    assert img[off(0x08022E8A):off(0x08022E8A)+2]==bytes.fromhex('10b9'); img[off(0x08022E8A):off(0x08022E8A)+2]=asm('b 0x08022e92',0x08022E8A)          # no lens choice with Fn at power-on
    while len(img)%4: img.append(0)
    return bytes(img)
def settings(raw,o):
    """settings for pronto_core: those of the imported file for identity and motor, everything else as the test needs it"""
    p,_=c.parse(raw); stock=p['ver']==0
    p.update(native=False,naf=False,steady=False,optfile=False,exact=True,unit=True,pid=True,drivescan=True,rechist=True,posfix=True,stop=True,tol=1,len117=False,widen=False)          # 105 bytes: a photo then asks 0x28, which the test program answers
    if stock: p.update(kick=520,creep=520,kd=650,donems=2,scanpwm=5040)
    if o['ff']:
        p.update(c.FF_FIX); p.update(ffa=True,lensid=3,proto=0x0140,atype=[c.STOCK_ATYPE]*10)
    else: p.update(ffa=False,lensid=c.STOCK_LENSID,fam07=list(c.STOCK_FAM07),subtype=1,proto=c.STOCK_PROTO,pl13=c.STOCK_PL13,atype=[c.STOCK_ATYPE]*10,pl15=c.STOCK_PL15,pl22=c.STOCK_PL22,lib14=False,ap20=False,fl85=False)          # the stock identity
    code=max(8,min(80,int(round(8+16*c.math.log2(o['maxf'])))))
    p.update(focal=[int(o['focal'])]*10,maxap=[code]*10,minap=[max(80,code)]*10,defocus=[int(o['ratio'])]*10,name=['TEST %d'%o['ratio']]*10)
    if o.get('xpd'): b=c.slotb_from_pupil(o['xpd']); p.update(xpd=[float(o['xpd'])]*10,s05B=[list(b)]*10)
    return p
def make(raw,o):
    if is_test(raw): raise Bad('這已經是測試 BIN。請匯入原廠 BIN，或韌體編輯器存的 BIN。')
    check(o)
    try: b=c.build(raw,settings(raw,o))
    except ValueError as e: raise Bad(str(e))
    return b[:16]+patches(b[16:],o)
