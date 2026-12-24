# -*- coding: utf-8 -*-
"""PRONTO V1.03 patch core: parse / validate / build.  pip install keystone-engine"""
import math, struct
from fractions import Fraction
BASE=0x08020000; HDRTXT=b'GFX2CANON_V1.001'; STOCK_LEN=14116; APP_END=0x08023714
REC=0x08023232                      # 10 records x4: focal mm, max code, min code, defocus
NAME_AT=[0x0802343C,0x08023450,0x08023464,0x08023478,0x080233EC,0x080233D8,0x08023400,0x08023414,0x080233C4,0x08023428]
HOOKS={0x0802142E:'00eb8100',0x08020D64:'b0f5b05f',0x0802143E:'1820',0x08021CE8:'00f0cefc',
 0x08020A10:'2821',0x08020A42:'2821',0x08020ACA:'2821',0x08020A6E:'41f2d071',0x080213C8:'41f2d070',
 0x08021226:'0a21',0x080219F0:'0246501a',0x08020AF4:'032c',0x08021444:'5020',0x08020D24:'414a921d',0x08021ED8:'08201649',0x080209CE:'1d2870d1',0x08022652:'0446002c',0x08021742:'5220',0x08021766:'2a20',0x080234D5:'ff9f7d5f80070840',0x080209B2:'9df80410',0x08021B82:'9df80100',0x080209C6:'9df80400',0x08020D16:'14232c22',0x08020A18:'8989081a',0x08020A4A:'89890844',0x08020A6A:'bdf81800',0x08021230:'01494881',0x08020C7A:'0420',0x08020C80:'0220',0x08020C26:'0420',0x08020C2C:'0220',0x08020B64:'f8b5b148',0x08022258:'38b50446',0x08021B96:'5f488078',0x08021C16:'40484278',0x08021AAA:'93480068',0x08022EBC:'fef7e8fd',0x0802276C:'10b50121',0x08020AF8:'00201649',0x08020D02:'fff73dfe'}
EXT_AT=APP_END+128          # version>=2: 8 bytes  kick u16, creep u16, 2 Fn flag bytes, +6 derivative gain u16 (version>=27)
KD_RAM=0x2000046C; STOCK_KD=800; KD_MAX=2000   # PID derivative gain, a float constant in RAM; only the PID routine reads it
SIG=b'PRN2'; SIG_17=b'PRNT'     # header mark: PRNT = versions 17-24.  Version 25 patches two more places; older tools would not undo them and
                                 # would write a BIN that ignores every Move, so the mark was changed and they refuse the file instead
BOOT_SLEEP_VAR=0x20001500        # +0/+4 timer A flag/start, +8 own 10 us tick (TIM2 interrupt; the stock zeroes 0x2000044C),
                                 # +12/+16 timer B flag/start.  A: PB8 low and no frame.  B: the same and PA10 (body TXD) low.
SLEEP_10S=1000000                # 10 us ticks
SLEEP_60S=6000000
RXFLAG=0x200006A0                # receive state (2 = frame received)
ID07_RAM=0x20000060              # RAM template of message 0x07 (frame at 0x20000051): pl[9..10] lens ID (LE); pl[15..18] = +6..+9
STOCK_LENSID=0x0001; STOCK_FAM07=[0x1a,0x3c,0x9c,0x79]   # stock 0x07 pl[9..10], pl[15..18]; pl[11..14] are 00 00 00 00
STOCK_PROTO=0x0108; BAD_PROTO=(0x0C05,0x0C06)  # stock 0x07 pl[2..3] = 08 01; the two bad values take special paths in the body
PROTO_HDR=452                      # version>=20: header +452 pl[2..3] u16, +454 0x08 pl[13] (version>=21), +455 move-finished time in ms (version>=23) -> 456 bytes
STOCK_PL13=0xA1                    # stock 0x08 pl[13]; bits 5+6 together make the body demand a 117-byte 0x05 (this firmware sends 105)
ID07_HDR=420                     # version>=18: header +420 lens ID u16, +422 pl[15..18] 4 bytes, +426 2 reserved -> 428 bytes
HDR_VER=29                       # 22: RAM init, name clear, PA1 after wake, Fn during a scan; 23: header +455 = move-finished time (ms);
                                 # 24: time limit on the wait for the body's TXD after message 0x16 (same header layout as 23)
                                 # 25: brake when a new target is already reached, Fn state cleared after wake, completion history keeps
                                 #     the newest 5, record length and lens index checked (same header layout as 23)
                                 # 26: PID sum cleared when it works against the present error (same header layout as 23)
                                 # 27: header +134 = PID derivative gain u16 (0 before that = stock 800)
                                 # 28: slot B formula of the GUI button (64 / exit pupil); 29: 1x first byte up to 32 mm, 0x3B exit pupil x 15.6;
                                 #     the patches of 28 and 29 are those of 27
MIN_VER=17                       # tool files older than this were test builds; they are not read any more
D08_PL=0x20000097; IDX_RAM=0x20000432   # 0x08 RAM template payload (frame 0x20000091); selected lens index
STOCK_ATYPE=0xEF9C; STOCK_PL15=0x01; STOCK_PL22=0x02   # 0x08 pl[34..35] (EXIF LensType), pl[15]/pl[22] = EXIF LensSpec flags (DT / SAM)
D08_HDR=428                      # version>=19: +428 10 x u16 pl[34..35], +448 pl[15], +449 pl[22], +450 flags 0x80|1 pl[14] bit0|2 pl[85] bit6|4 pl[20] from max aperture
SUB09_RAM=0x20000169; SUB05_RAM=0x200001EF   # adapter sub-type carriers: 0x09 pl[0] & 3 (handshake), 0x05 pl[59] & 3 (every frame); stock 1
                                 # header +426 = 0x80|sub-type (0 = stock 1).  0x0A is echoed by the stock code; 0x2B has no handler.
DEF05A=[0,0,0,0,0,0]; DEF05B=[0x26,0xe1,0xf6,0xf6,0xf6,0xf5]
DEF28A=[0,0,0,0,0,0]; DEF28B=[0xd1,0xd0,0xd5,0xe8,0xe9,0xef]
SLOT_AT=APP_END+180          # version>=9: 10 lenses x 24 bytes = [05 A][05 B][28 A][28 B] (6 bytes each)
NOM03=[1.0,1.1,1.2,1.4,1.6,1.8,2.0,2.2,2.5,2.8,3.2,3.5,4.0,4.5,5.0,5.6,6.3,7.1,8.0,9.0,10,11,13,14,16,18,20,22]
NOM05=[1.0,1.2,1.4,1.7,2.0,2.4,2.8,3.3,4.0,4.8,5.6,6.7,8.0,9.5,11,13,16,19,22]
STOCK_SEL_F=[8,9,10,11,13,14,16,18,20,22]       # labels only

def nominal(ev): return NOM03 if ev==0.3 else NOM05
def cell(ev): return Fraction(256,3) if ev==0.3 else Fraction(128)
def snap_grid(f,ev):
    nom=nominal(ev); return min(range(len(nom)),key=lambda k:abs(math.log2(f/nom[k])))
def code_from_grid(k,ev):           # aperture code (1 byte): 8 per light stop, f/1.0 = 0x08
    return int(round(8+8*(Fraction(k,3) if ev==0.3 else Fraction(k,2))))
def code_to_f(c): return 2**((c-8)/16.0)
def fmt_f(f): return ('%.1f'%f).rstrip('0').rstrip('.') if f<10 else '%d'%round(f)

STOCK_MASK=[(0x08023232,40),(0x080233C4,200),(0x080234D5,8)]   # lens records, names, 0x01 bitmap: rewritten from the GUI
STOCK_SHA='ab098d2f2d782831269f522363bef51057748d6f321bc1680220c9997946196e'
def foreign_changes(base):
    """True if the program area (hooks reverted, GUI-written data masked) differs from stock V1.03."""
    import hashlib
    b=bytearray(base[:APP_END-BASE])
    for a,n in STOCK_MASK: b[a-BASE:a-BASE+n]=bytes(n)
    return hashlib.sha256(bytes(b)).hexdigest()!=STOCK_SHA
def stock_check(img):
    for a,h in HOOKS.items():
        if img[a-BASE:a-BASE+len(h)//2].hex()!=h: return False
    return True
def to_stock(img):
    """Return the original image (first 0x3714 bytes, hooks reverted) from a stock or tool-made image."""
    img=bytearray(img[:APP_END-BASE])
    for a,h in HOOKS.items(): img[a-BASE:a-BASE+len(h)//2]=bytes.fromhex(h)
    return bytes(img)

# ---------- header block at APP_END (456 bytes) ----------
# +0 'PRN2' ('PRNT' up to version 24) +4 ver +5 ev(0=0.3,1=0.5) +6 power save +7 unit/PID flags  +8..+30 exit pupils and option flags (OPT_HDR)
# +32 aperture table 16 x (lo,hi,idx,res) -> 128  +128 kick, creep, Fn flags  +136 select apertures
# +134 derivative gain  +178 history / position flags  +180 per-lens slots  +420 ID07_HDR  +428 D08_HDR  +452 PROTO_HDR
def parse(raw):
    if raw[:16]!=HDRTXT: raise ValueError('檔頭不是 GFX2CANON_V1.001，不是 PRONTO 韌體')
    img=raw[16:]
    if len(img)<STOCK_LEN-16: raise ValueError('檔案太短')
    base=to_stock(img)
    # hooks must belong to stock or to us
    ours=bytes(img[0x3714:0x3718]) in (SIG,SIG_17) if len(img)>0x3718 else False
    if not ours and not stock_check(img): raise ValueError('不是原廠 V1.03 也不是本工具輸出的檔案（關鍵位址不符）')
    if len(img)==STOCK_LEN-16 and not stock_check(img): raise ValueError('不是原廠 V1.03')
    p=dict(posfix=False,rechist=False,caps=caps_decode(img[0x34D5:0x34DD]),fnstep=False,fnsnap=False,ver=0,fnmin=img[0x1444],fnauto=False,tol=img[0x0AF4],unit=False,pid=False,kick=1040,creep=650,ev=0.3,stop=False,optfile=False,xpd=None,drivescan=False,dsspeed=True,dsabsorb=True,scanpwm=2500,lensid=STOCK_LENSID,fam07=list(STOCK_FAM07),proto=STOCK_PROTO,pl13=STOCK_PL13,donems=0,kd=STOCK_KD,subtype=1,atype=[STOCK_ATYPE]*10,pl15=STOCK_PL15,pl22=STOCK_PL22,lib14=False,fl85=False,ap20=False,fnmax=img[0x143E],s05A=[list(DEF05A) for _ in range(10)],s05B=[list(DEF05B) for _ in range(10)],s28A=[list(DEF28A) for _ in range(10)],s28B=[list(DEF28B) for _ in range(10)],sel=[float(x) for x in STOCK_SEL_F])
    # stock image: slot values are the defaults above; tool files carry their own in the header
    p['focal']=[img[REC-BASE+4*i] for i in range(10)]
    p['maxap']=[img[REC-BASE+4*i+1] for i in range(10)]
    p['minap']=[img[REC-BASE+4*i+2] for i in range(10)]
    p['defocus']=[img[REC-BASE+4*i+3] for i in range(10)]
    p['name']=[bytes(img[a-BASE:a-BASE+20]).split(b'\0')[0].decode('latin1') for a in NAME_AT]
    if ours:
        h=img[0x3714:0x3714+128]; v=p['ver']=h[4]
        if v<MIN_VER: raise ValueError('這是舊的測試版工具產生的檔案（標頭版本 %d），已不支援。請改匯入原廠 BIN；之前儲存的設定檔 .json 仍可讀取。'%v)
        if v>HDR_VER: raise ValueError('這個檔案是較新的工具（版本 %d）產生的，本工具是版本 %d，無法正確還原。請用新版工具開啟。'%(v,HDR_VER))
        p['ev']=0.5 if h[5]==1 else 0.3; p['stop']=bool(h[6]&1); p['unit']=bool(h[7]&1); p['pid']=bool(h[7]&2)
        ex=img[0x3714+128:0x3714+136]; p['kick'],p['creep']=struct.unpack('<HH',ex[:4])
        p['fnauto']=bool(ex[4]&1); p['fnsnap']=bool(ex[5]&1); p['fnstep']=bool(ex[5]&2)
        p['sel']=[x/100.0 for x in struct.unpack('<10H',img[0x3714+136:0x3714+156])]
        p['rechist']=bool(img[0x3714+178]&1); p['posfix']=bool(img[0x3714+178]&2)
        o=0x3714+OPT_HDR; p['xpd']=[x/10.0 for x in struct.unpack('<10H',img[o:o+20])]; f=img[o+20]
        p['optfile']=bool(f&1); p['drivescan']=bool(f&2); p['dsspeed']=not f&4; p['dsabsorb']=not f&8; p['scanpwm']=struct.unpack('<H',img[o+21:o+23])[0]
        t=img[0x3714+180:0x3714+420]
        for i in range(10):
            r=t[24*i:24*i+24]; p['s05A'][i]=list(r[0:6]); p['s05B'][i]=list(r[6:12]); p['s28A'][i]=list(r[12:18]); p['s28B'][i]=list(r[18:24])
        if v>=18:
            o=0x3714+ID07_HDR; p['lensid']=struct.unpack('<H',img[o:o+2])[0]; p['fam07']=list(img[o+2:o+6]); p['subtype']=img[o+6]&3 if img[o+6]&0x80 else 1
        if v>=19:
            o=0x3714+D08_HDR; p['atype']=list(struct.unpack('<10H',img[o:o+20])); p['pl15']=img[o+20]; p['pl22']=img[o+21]; fl=img[o+22]
            p['lib14']=bool(fl&1); p['fl85']=bool(fl&2); p['ap20']=bool(fl&4)
        if v>=20: p['proto']=struct.unpack('<H',img[0x3714+PROTO_HDR:0x3714+PROTO_HDR+2])[0]
        if v>=21: p['pl13']=img[0x3714+PROTO_HDR+2]
        if v>=23: p['donems']=img[0x3714+PROTO_HDR+3]
        if v>=27: p['kd']=struct.unpack('<H',ex[6:8])[0]
    if p['optfile']: p['caps']=[i for i in p['caps'] if i not in OPT_IDS]
    if p['drivescan']: p['caps']=[i for i in p['caps'] if i not in DS_IDS]
    if p['xpd'] is None: p['xpd']=[auto_xpd(f) for f in p['focal']]
    p['foreign']=foreign_changes(base)
    return p,base

def validate(p):
    """Raise ValueError with a readable message if anything is out of range."""
    def need(c,m):
        if not c: raise ValueError(m)
    need(0<=p['tol']<=50,'到位容許必須是 0–50 的整數（感測器單位，原廠 3）')
    need(isinstance(p.get('donems'),int) and 0<=p['donems']<=100,'完成回報時間必須是 0–100 ms 的整數（0 = 原廠方式）')
    need(isinstance(p.get('kd'),int) and 0<=p['kd']<=KD_MAX,'PID 微分增益必須是 0–%d 的整數（原廠 %d）'%(KD_MAX,STOCK_KD))
    need(0<=p['kick']<=5040 and 0<=p['creep']<=5040,'起步推力與維持推力必須在 0–5040 之間（PWM 比較值，上限 5040）')
    need(p['ev'] in (0.3,0.5),'刻度只能選 1/3 或 1/2 檔')
    need(0x08<=p['fnmax']<=0x50,'Fn 開機最大光圈碼必須在 0x08 (f/1.0) 到 0x50 (f/22.6) 之間')
    for i in range(10):
        n=p['name'][i]
        need(len(n)<=19,'索引%d 名稱最多 19 個字元（目前 %d）'%(i,len(n)))
        need(all(0x20<=ord(c)<=0x7e for c in n),'索引%d 名稱只能用英數與半形符號（ASCII 0x20–0x7E）'%i)
        need(1<=p['focal'][i]<=255,'索引%d 焦距必須是 1–255 mm 的整數'%i)
        need(0x08<=p['maxap'][i]<=0x50,'索引%d 最大光圈碼必須在 0x08 到 0x50'%i)
        need(0x08<=p['minap'][i]<=0x50,'索引%d 最小光圈碼必須在 0x08 到 0x50'%i)
        need(p['minap'][i]>=p['maxap'][i],'索引%d 最小光圈（f 值大）不可小於最大光圈'%i)
        need(0<=p['defocus'][i]<=255,'索引%d 離焦比例必須是 0–255 的整數'%i)
        for key,nm in (('s05A','0x05 slot A'),('s05B','0x05 slot B'),('s28A','0x28 slot A'),('s28B','0x28 slot B')):
            v=p[key][i]; need(len(v)==6 and all(isinstance(x,int) and 0<=x<=255 for x in v),'索引%d %s 需要 6 個 00–FF 的 byte'%(i,nm))
    need(set(p['caps'])<=set(STOCK_CAPS),'宣告的訊息 ID 只能是原廠已有的子集合（不能新增沒有實作的）：'+','.join('%02X'%i for i in sorted(set(p['caps'])-set(STOCK_CAPS))))
    need(1 in p['caps'],'訊息 0x01 一定要宣告')
    for i in range(10):
        need(10.0<=p['xpd'][i]<=273.0,'索引%d 出瞳距離必須在 10–273 mm'%i)
    if p['drivescan']:
        need(p['rechist'],'Drive／掃描需要同時勾選「記錄歷史修正」（否則會送出長度錯誤的完成回覆）')
        need(300<=p['scanpwm']<=5040,'掃描推力上限必須在 300–5040 之間')
    need(0x08<=p['fnmin']<=0x50 and p['fnmin']>=p['fnmax'],'Fn 開機最小光圈碼必須在最大光圈碼與 0x50 之間（f 值：最小光圈不可比最大光圈寬）')
    need(isinstance(p.get('lensid'),int) and 0<=p['lensid']<=0xFFFF,'0x07 Lens ID 必須是 0000–FFFF（hex）')
    f7=p.get('fam07'); need(isinstance(f7,list) and len(f7)==4 and all(isinstance(x,int) and 0<=x<=255 for x in f7),'0x07 pl[15..18] 需要 4 個 00–FF 的 byte')
    pv=p.get('proto'); need(isinstance(pv,int) and 0<=pv<=0xFFFF and pv not in BAD_PROTO,'0x07 pl[2..3] 協議版本必須是 0000–FFFF，且不可用 0C05／0C06（機身會走特殊流程）')
    b=p.get('pl13'); need(isinstance(b,int) and 0<=b<=255,'0x08 pl[13] 必須是 00–FF')
    need(b&0x60!=0x60,'0x08 pl[13] 的 bit5 和 bit6 不可同時為 1（例如 E1、61）：機身會要求 117 bytes 的 0x05，本韌體只送 105，連線會中斷')
    need(p.get('subtype') in (0,1,2,3),'轉接環 subtype 只能是 0、1、2、3')
    need(p.get('subtype')==1 or 0x2B not in p['caps'],'改了轉接環 subtype 時不可宣告 0x2B（本韌體沒有實作 0x2B 回覆，機身送來會一直等）：請從訊息 ID 清單移除 2B')
    a=p.get('atype'); need(isinstance(a,list) and len(a)==10 and all(isinstance(x,int) and 0<=x<=0xFFFF for x in a),'0x08 pl[34..35]（A 接環 LensType）必須是 0–65535 的整數')
    need(all(isinstance(p.get(k),int) and 0<=p[k]<=255 for k in ('pl15','pl22')),'0x08 pl[15]／pl[22] 必須是 00–FF')
    sv=sel_values(p)
    for i,f in enumerate(sv):
        need(1.0<=f<=22.6,'索引%d 鏡頭選擇光圈 %.2f 超出範圍 f/1.0–f/22.6'%(i,f))
    need(len(set(round(av_of(f)) for f in sv))==len(sv),'鏡頭選擇光圈不可有兩個索引相同（相同的光圈只能選到其中一個）')
    ents=table_entries(p)
    need(len(ents)<=16,'光圈對照超過 16 筆')

OPT_IDS=[0x3A,0x3B,0x3D]
DS_IDS=[0x1F,0x3C]                 # Scan and Drive records in message 0x04
DS_VAR=0x20001300                  # RAM state for Drive / Scan (24 bytes, cleared by the lens init; +18 = 0x05 pl[62] of the previous frame)
AFMF_RAM=0x200001F2                # 0x05 pl[62] in the RAM template: 1 = AF, 3 = MF (set by the Fn key)
DONE_VAR=0x20001320                # move-finished check: +0 last tick, +4 ticks in place, +8 / +10 reference position / ADC value
NAME_RAM=0x200002A7; NAME_LEN=64   # 0x3F pl[1..64] in the RAM template: lens name
SCAN_RUNUP=5                       # sensor units beyond each end of a scan window
OPT_HDR=8                    # version>=15, header +8..+28 (unused since v9): 10 x u16 exit pupil (0.1 mm), flags (bit0 = 0x3D/0x3A/0x3B on)
OPT_BUF=0x20001000           # RAM: 500-byte transmit frame + request bytes (stack ends at 0x20000D50)
PUPIL_COUNTS=1000/64.0       # 0x3B type 0 counts per mm of exit pupil (15.6), the scale that goes with 0x05 slot B = 64 / mm: slot B x type 0 is
                             # 980-1014 on Sony's FE 55/1.8 and E 55-210 (15.5 and 15.75 counts/mm).  Version 28 and the EA9 generator: 15.
def auto_xpd(focal):
    """EA9 updater default exit pupil (mm) for a focal length; 35 mm = 650 counts, calibrated on an A7M3."""
    if focal==35: return 41.6
    for lim,x in ((30,30.0),(35,35.0),(40,40.0),(50,45.0),(60,50.0)):
        if focal<=lim: return x
    return 60.0
def _dist_code(x_um,focal_mm10):
    def log2_q6(x):
        if x==0: return 0
        e=x.bit_length()-1; m=x<<(14-e) if e<=14 else x>>(e-14); fr=0
        for _ in range(7):
            m=(m*m)>>14; fr<<=1
            if m>=(2<<14): m>>=1; fr|=1
        return ((e<<7)+fr+1)>>1
    if x_um==0: return 0x700
    f_mm,f_um=focal_mm10//10,focal_mm10*100
    return min(max(384+log2_q6(f_mm*(f_um+x_um)//x_um)-638,0),0x700)
def optical_file(focal,maxc,minc,xpd,travel_mm=5.0):
    """LF optical file served by 0x3B (E-mount-protocol-RE msg_0x3B; layout as the EA9 / Yongnuo files).
    Aperture axis: wide open, the lens's minimum aperture, the 2645 end marker.  Type 0 = exit pupil x PUPIL_COUNTS
    (infinity) and (+ travel) at the closest focus; type 1/2 column 0 = the effective f-number."""
    NF=8; lmax=32*(maxc-8); lmin=32*(minc-8)
    YT1=(382,440,528,645,803,1008); YT2=(382,384,397,426,473,541)
    sh1=[(v-YT1[0])/(YT1[5]-YT1[0]) for v in YT1]; sh2=[(v-YT2[0])/(YT1[5]-YT2[0]) for v in YT2]
    rise=512*math.log2(6-0.06*min(max(focal,30),70))
    t0i=[round(xpd*PUPIL_COUNTS)]*6; t0n=[round((xpd+travel_mm)*PUPIL_COUNTS)]*6
    t1=[round(lmax+rise*s) for s in sh1]; t2=[round(lmax+rise*s) for s in sh2]
    t1m=[max(lmin,v) for v in t1]; t2m=[max(lmin,v) for v in t2]
    blk=lambda n,i: struct.pack('<5H',1,2,0,0,NF-1)+struct.pack('<12H',*n,*i)
    ed=struct.pack('<4H',6,1,NF,3)+blk(t0n,t0i)+blk(t1,t1)+blk(t2,t2)+(blk(t0n,t0i)+blk(t1m,t1m)+blk(t2m,t2m))*2
    t=round(travel_mm*1000); xs=[(t*(NF-1-i)+(NF-1)//2)//(NF-1) for i in range(NF)]
    cs=struct.pack('<4H',1,NF,3,0)+struct.pack('<8H',*[_dist_code(x,focal*10) for x in xs])+struct.pack('<3H',0,max(1,lmin-lmax),2645)
    lc=struct.pack('<6H',1,848,1008,lmax,3195,0)
    body=b''.join(g+struct.pack('<HI',8,len(d))+d for g,d in ((b'ED',ed),(b'CS',cs),(b'LC',lc)))
    f=b'LF'+struct.pack('<HIII',16,len(body)+4,0x0b,0x9140)+body
    x=0
    for w in struct.unpack('<%dI'%(len(f)//4),f): x^=w
    return f+struct.pack('<I',x)
def bcd_ap(code,ev=0.3):
    """nameplate max aperture as Sony BCD: f/4.5 -> 0x45, f/2 -> 0x20, f/11 -> 0x11"""
    f=code_to_f(code); n=min(nominal(ev),key=lambda v:abs(math.log2(f/v)))
    t=('%g'%n); d=t.replace('.','') if '.' in t else (t+'0' if len(t)==1 else t)
    return int(d[:2],16)
def slotb_from_pupil(xpd_mm):
    """0x05 slot B type-0 row, flat curve: value/256 = 64 / exit-pupil distance (mm).  The focal length is not part of it:
    the A7 IV turns the value back into mm as 0x4000 / value (E-mount-protocol-RE optical_data.md 3.5), and slot B times the
    0x3B exit pupil is constant from centre to edge of a lens.  Up to version 27 this used exit pupil / focal length (their 5.1).
    First byte 2x (exponent 2) above 32 mm, 1x from 32 mm down to 16 mm, 0x below; bit 7 clear (type 0)."""
    for e in (2,1,0):
        v0=int(round((16384<<e)/float(xpd_mm)))
        if v0<=0x7FF: return [(e<<4)|(v0>>8),v0&0xFF,0,0,0,0]
    return [0x07,0xFF,0,0,0,0]
def caps_decode(b8): return [n+1 for n in range(64) if b8[n//8]>>(n%8)&1]
def caps_encode(ids):
    b=bytearray(8)
    for i in ids: b[(i-1)//8]|=1<<((i-1)%8)
    return bytes(b)
STOCK_CAPS=caps_decode(bytes.fromhex('ff9f7d5f80070840'))
DROP_CAPS=[0x11,0x13,0x14,0x15,0x17,0x1A,0x1F,0x29,0x2A,0x2B,0x34]
def av_of(f): return 4096+512*math.log2(f)
def sel_values(p):
    return [float(STOCK_SEL_F[i]) if p['sel'][i] is None else float(p['sel'][i]) for i in range(10)]
def table_entries(p):
    """Nearest-value partition of the camera's aperture value (AV) among the 10 GUI values."""
    vals=sel_values(p); avs=[(int(round(av_of(f))),i) for i,f in enumerate(vals)]
    order=sorted(avs); ents=[]
    for n,(av,i) in enumerate(order):
        lo=0 if n==0 else (order[n-1][0]+av)//2+1
        hi=0xFFFF if n==len(order)-1 else (av+order[n+1][0])//2
        ents.append((lo,hi,i))
    return ents
def fn_codes(p):
    """Fn-boot reported aperture range (max=widest code, min=narrowest code)"""
    if not p['fnauto']: return p['fnmax'],p['fnmin']
    avs=[av_of(f) for f in sel_values(p)]
    # +-20 AV tolerance: nominal f-numbers (3.5, 11 ...) sit a few units off the body's real dial stops
    mx=math.floor((min(avs)-20-4096)/32.0+1e-9)+8; mn=math.ceil((max(avs)+20-4096)/32.0-1e-9)+8
    return max(0x08,min(0x50,mx)),max(0x08,min(0x50,mn))

def build(raw,p):
    from keystone import Ks,KS_ARCH_ARM,KS_MODE_THUMB
    ks=Ks(KS_ARCH_ARM,KS_MODE_THUMB)
    def asm(src,addr): return bytes(ks.asm(src,addr)[0])
    def ld(r,v): return "movw %s,#%d\nmovt %s,#%d\n"%(r,v&0xffff,r,(v>>16)&0xffff)
    validate(p)
    _,img=parse(raw); img=bytearray(img)
    off=lambda a:a-BASE
    for i in range(10):
        o=off(REC)+4*i; img[o:o+4]=bytes([p['focal'][i],p['maxap'][i],p['minap'][i],p['defocus'][i]])
        nb=p['name'][i].encode('latin1')+b'\0'; nb=nb.ljust(20,b'\0'); img[off(NAME_AT[i]):off(NAME_AT[i])+20]=nb
    fmx,fmn=fn_codes(p); img[off(0x0802143E)]=fmx; img[off(0x08021444)]=fmn
    ents=table_entries(p)
    tbl=b''.join(struct.pack('<HHBB',lo,hi,i,0) for lo,hi,i in ents)
    tbl+=struct.pack('<HHBB',1,0,0,0)*(16-len(ents))
    hdr=SIG+bytes([HDR_VER,1 if p['ev']==0.5 else 0,7 if p['stop'] else 0,(1 if p['unit'] else 0)|(2 if p['pid'] else 0)])+bytes(6)+bytes(5)+b'\0'+bytes(10)+b'\0\0'+tbl
    assert len(hdr)==128
    hdr+=struct.pack('<HHBBH',p['kick'],p['creep'],1 if p['fnauto'] else 0,(1 if p['fnsnap'] else 0)|(2 if p['fnstep'] else 0),p['kd'])+struct.pack('<10H',*[int(round(f*100)) for f in sel_values(p)])+struct.pack('<10H',*[int(round(av_of(f))) for f in sel_values(p)])+struct.pack('<hBB',0,(1 if p['rechist'] else 0)|(2 if p['posfix'] else 0),0)
    hdr+=b''.join(bytes(p['s05A'][i])+bytes(p['s05B'][i])+bytes(p['s28A'][i])+bytes(p['s28B'][i]) for i in range(10))
    assert len(hdr)==420
    hdr=hdr[:OPT_HDR]+struct.pack('<10H',*[int(round(x*10)) for x in p['xpd']])+bytes([(1 if p['optfile'] else 0)|(2 if p['drivescan'] else 0)|(0 if p.get('dsspeed',True) else 4)|(0 if p.get('dsabsorb',True) else 8)])+struct.pack('<H',p['scanpwm'])+hdr[OPT_HDR+23:]
    assert len(hdr)==420
    hdr+=struct.pack('<H',p['lensid'])+bytes(p['fam07'])+bytes([0x80|p['subtype'],0])
    assert len(hdr)==428
    hdr+=struct.pack('<10H',*p['atype'])+bytes([p['pl15'],p['pl22'],0x80|(1 if p['lib14'] else 0)|(2 if p['fl85'] else 0)|(4 if p['ap20'] else 0),0])
    assert len(hdr)==452
    hdr+=struct.pack('<HBB',p['proto'],p['pl13'],p['donems'])
    assert len(hdr)==456
    cur=APP_END; out=[(cur,hdr)]; cur+=len(hdr)
    def place(b):
        nonlocal cur
        a=cur; out.append((a,b)); cur+=len(b)
        while cur%4: out.append((cur,b'\0')); cur+=1
        return a
    # (2) aperture lookup
    lk=asm(ld('r1',APP_END+32)+"movs r2,#16\nloop:\nldrh r3,[r1]\ncmp r0,r3\nblo next\nldrh r3,[r1,#2]\ncmp r0,r3\nbhi next\nldrb r3,[r1,#4]\n"
           +ld('r2',0x20000433)+"strb r3,[r2]\nb.w 0x08020E22\nnext:\nadds r1,r1,#6\nsubs r2,r2,#1\nbne loop\nb.w 0x08020E22\n",cur)
    a_lk=place(lk)
    img[off(0x08020D64):off(0x08020D64)+4]=asm("b.w 0x%08x"%a_lk,0x08020D64)
    # (1) slot A / slot B init copy (after index known, r0=record base+..., r1=index)
    d08=p['atype']!=[STOCK_ATYPE]*10 or p['pl15']!=STOCK_PL15 or p['pl22']!=STOCK_PL22 or p['lib14'] or p['fl85'] or p['ap20']
    if d08: a_t08=place(b''.join(struct.pack('<HBB',p['atype'][i],bcd_ap(p['maxap'][i],p['ev']),0) for i in range(10)))
    # (26) the index comes from the last flash record without a check: above 9 use 6 (the stock default) and look the lens up again
    s="cmp r1,#9\nbls idxok\n"+ld('r2',IDX_RAM)+"movs r1,#6\nstrb r1,[r2]\nb.w 0x0802140C\nidxok:\nadd.w r0,r0,r1,lsl #2\nadd.w r1,r1,r1,lsl #1\nlsls r1,r1,#3\n"+ld('r2',SLOT_AT)+"add r2,r2,r1\n"
    for k,dest in enumerate((0x200001D4,0x20000268)):
        s+=ld('r12',dest)
        for i in range(12): s+="ldrb r3,[r2,#%d]\nstrb r3,[r12,#%d]\n"%(12*k+i,i)
    # (18) message 0x07: lens ID pl[9..10] and pl[15..18], written into the RAM template (only when they differ from stock)
    if p['lensid']!=STOCK_LENSID or list(p['fam07'])!=STOCK_FAM07:
        s+=ld('r2',ID07_RAM)
        for k,b in enumerate([p['lensid']&0xff,p['lensid']>>8]+[0,0,0,0]+list(p['fam07'])): s+='movs r3,#%d\nstrb r3,[r2,#%d]\n'%(b,k)
    # (21) message 0x07 pl[2..3]: protocol version (= pl[9] - 7), only when it differs from stock
    if p['proto']!=STOCK_PROTO:
        s+=ld('r2',ID07_RAM-7)
        for k,b in enumerate((p['proto']&0xff,p['proto']>>8)): s+='movs r3,#%d\nstrb r3,[r2,#%d]\n'%(b,k)
    # (22) message 0x08 pl[13], only when it differs from stock
    if p['pl13']!=STOCK_PL13: s+=ld('r2',D08_PL)+'movs r3,#%d\nstrb r3,[r2,#13]\n'%p['pl13']
    # (20) message 0x08: pl[34..35] per index (EXIF LensType, the type-5 AF-range library ID), pl[14] bit 0 (library entry usable),
    #      pl[15]/pl[22] LensSpec flags, pl[20] nameplate max aperture (BCD), pl[85] bit 6 (feature level 3)
    if d08:
        s+=ld('r2',IDX_RAM)+'ldrb r3,[r2]\ncmp r3,#9\nit hi\nmovhi r3,#0\n'+ld('r2',a_t08)+'add.w r2,r2,r3,lsl #2\n'+ld('r12',D08_PL)
        s+='ldrb r3,[r2]\nstrb r3,[r12,#34]\nldrb r3,[r2,#1]\nstrb r3,[r12,#35]\n'
        if p['ap20']: s+='ldrb r3,[r2,#2]\nstrb r3,[r12,#20]\n'
        s+='movs r3,#%d\nstrb r3,[r12,#15]\nmovs r3,#%d\nstrb r3,[r12,#22]\n'%(p['pl15'],p['pl22'])
        if p['lib14']: s+='ldrb r3,[r12,#14]\norr r3,r3,#1\nstrb r3,[r12,#14]\n'
        if p['fl85']: s+='ldrb r3,[r12,#85]\norr r3,r3,#0x40\nstrb r3,[r12,#85]\n'
    # (19) adapter sub-type: low 2 bits of 0x09 pl[0] and 0x05 pl[59] (kept consistent so the body never starts 0x2B)
    if p['subtype']!=1:
        for a in (SUB09_RAM,SUB05_RAM): s+=ld('r2',a)+'ldrb r3,[r2]\nbic r3,r3,#3\norr r3,r3,#%d\nstrb r3,[r2]\n'%p['subtype']
    if p['stop']:
        s+=ld('r2',BOOT_SLEEP_VAR)+"movs r3,#0\nstr r3,[r2]\nstr r3,[r2,#12]\n"
        # the stock init copies the name without clearing the rest: after a STOP wake a longer old name would stay behind it
        s+=ld('r2',NAME_RAM)+"movs r1,#%d\nnclr:\nstrb r3,[r2],#1\nsubs r1,r1,#1\nbne nclr\n"%NAME_LEN
    if p['drivescan']:
        # RAM above the stock variables is undefined at power-up: clear the Drive / Scan state
        s+=ld('r2',DS_VAR)+"movs r3,#0\n"+''.join("str r3,[r2,#%d]\n"%(4*k) for k in range(6))
    if p['donems']: s+=ld('r2',DONE_VAR)+"movs r3,#0\nstr r3,[r2]\nstr r3,[r2,#4]\nstr r3,[r2,#8]\n"
    # (29) PID derivative gain: overwrite the RAM constant before the motor can run (boot and every wake come through here)
    if p['kd']!=STOCK_KD: s+=ld('r2',KD_RAM)+ld('r3',struct.unpack('<I',struct.pack('<f',float(p['kd'])))[0])+"str r3,[r2]\n"
    s+="b.w 0x08021432\n"
    a_p2=place(asm(s,cur))
    img[off(0x0802142E):off(0x0802142E)+4]=asm("b.w 0x%08x"%a_p2,0x0802142E)
    img[off(0x08020AF4)]=p['tol']          # cmp r4,#N  (arrival tolerance)
    # (6) Fn select mode: echo the nearest GUI value instead of the camera's requested aperture
    if p['fnsnap'] or p['fnstep']:
        TAB=APP_END+32; AVT=APP_END+156; HEAD=ld('r0',0x20000456)+"ldrb r0,[r0]\ncmp r0,#0\nbeq.w done\n"
        if not p['fnstep']:
            sn=("push {r4,r5}\n"+HEAD.replace("r0","r4")+ld('r2',0x200005A6)+"ldrh r0,[r2]\n"+ld('r1',TAB)+"mov.w r12,#16\nlp:\nldrh r5,[r1]\ncmp r0,r5\nblo nx\nldrh r5,[r1,#2]\ncmp r0,r5\nbhi nx\nldrb r3,[r1,#4]\nb hit\nnx:\nadds r1,r1,#6\nsubs r12,r12,#1\nbne lp\nb done\n"
                "hit:\n"+ld('r1',AVT)+"add.w r1,r1,r3,lsl #1\nldrh r0,[r1]\nstrh r0,[r2]\ndone:\npop {r4,r5}\n"+ld('r2',0x200005A6)+"b.w 0x08020D28\n")
        else:
            sn=("push {r4,r5}\n"+HEAD.replace("r0","r4")+ld('r2',0x200005A6)+"ldrh r0,[r2]\n"+ld('r1',TAB)+"mov r4,r1\n"+ld('r5',0x20000433)+"ldrb r3,[r5]\nmov.w r12,#16\n"
                "f1:\nldrh r5,[r1,#2]\ncmp r5,#0\nbeq.w nearest\nldrb r5,[r1,#4]\ncmp r5,r3\nbeq found\nadds r1,r1,#6\nsubs r12,r12,#1\nbne f1\nb.w nearest\n"
                "found:\n"+ld('r5',AVT)+"add.w r5,r5,r3,lsl #1\nldrh r5,[r5]\nsubs r5,r0,r5\nbeq.w hit\nbmi ng\ncmp r5,#140\nbhi.w nearest\nadds r1,r1,#6\nldrh r5,[r1,#2]\ncmp r5,#0\nbeq.w keepc\nldrb r3,[r1,#4]\nb.w hit\n"
                "ng:\nrsbs r5,r5,#0\ncmp r5,#140\nbhi.w nearest\ncmp r1,r4\nbeq.w hit\nsubs r1,r1,#6\nldrb r3,[r1,#4]\nb.w hit\n"
                "keepc:\nsubs r1,r1,#6\nb.w hit\n"
                "nearest:\n"+ld('r1',TAB)+"mov.w r12,#16\nlp:\nldrh r5,[r1]\ncmp r0,r5\nblo nx\nldrh r5,[r1,#2]\ncmp r0,r5\nbhi nx\nldrb r3,[r1,#4]\nb.w hit\nnx:\nadds r1,r1,#6\nsubs r12,r12,#1\nbne lp\nb.w done\n"
                "hit:\n"+ld('r1',AVT)+"add.w r1,r1,r3,lsl #1\nldrh r0,[r1]\nstrh r0,[r2]\ndone:\npop {r4,r5}\n"+ld('r2',0x200005A6)+"b.w 0x08020D28\n")
        a_sn=place(asm(sn,cur))
        img[off(0x08020D24):off(0x08020D24)+4]=asm("b.w 0x%08x"%a_sn,0x08020D24)
    # (4) body unit 1:1 (0..500) -- flag bit0
    if p['unit']:
        for a in (0x08020A10,0x08020A42,0x08020ACA): img[off(a):off(a)+2]=asm("movs r1,#0x0a",a)
        img[off(0x08021226):off(0x08021226)+2]=asm("movs r1,#0x28",0x08021226)
        img[off(0x08020A6E):off(0x08020A6E)+4]=asm("movw r1,#0x11F4",0x08020A6E)
        img[off(0x080213C8):off(0x080213C8)+4]=asm("movw r0,#0x11F4",0x080213C8)
    # (5) PID: zero error cut-off + minimum thrust -- flag bit1
    if p['pid']:
        e=ld('r2',EXT_AT)
        w=("push {r4,r5,r6,lr}\nmov r4,r0\nmov r5,r1\n"+ld('r2',0x2000047C)+"ldr r6,[r2]\n"
           "subs r0,r4,r5\nldr r1,[r2,#-4]\neors r1,r0\nbpl same\nmovs r1,#0\nstr r1,[r2,#-4]\nsame:\n"      # (28), see below
           "mov r2,r4\nsubs r0,r2,r5\nbl 0x080219F4\n"
           "subs r1,r4,r5\nbeq zero\nbgt pos\ncmp r0,#0\nbge done\n"+e+"lsls r1,r6,#1\nbne nb\nldrh r3,[r2,#0]\nb nc\nnb:\nldrh r3,[r2,#2]\nnc:\nrsbs r3,r3,#0\ncmp r0,r3\nble done\nmov r0,r3\nb done\n"
           "pos:\ncmp r0,#0\nble done\n"+e+"lsls r1,r6,#1\nbne pb\nldrh r3,[r2,#0]\nb pc2\npb:\nldrh r3,[r2,#2]\npc2:\ncmp r0,r3\nbge done\nmov r0,r3\nb done\n"
           "zero:\nmovs r0,#0\n"+ld('r2',0x20000478)+"str r0,[r2]\n"+ld('r2',0x2000047C)+"str r0,[r2]\ndone:\npop {r4,r5,r6,pc}\n")
    # (28) PID sum (0x20000478, float): the stock code clears it only when it brakes.  A long move fills it, and a sum left over from the
    #      way there then pushes the lens past the target, or against a new target on the other side, until the 100 ms test ends the move
    #      in the wrong place.  Clear it whenever its sign is against the present error (position - target); done in the wrapper above too.
    else:
        w=("subs r2,r0,r1\n"+ld('r3',0x20000478)+"ldr.w r12,[r3]\neors.w r12,r12,r2\nbpl same\nmovs r2,#0\nstr r2,[r3]\nsame:\n"
           "mov r2,r0\nsubs r0,r2,r1\nb.w 0x080219F4\n")
    a_w=place(asm(w,cur))
    img[off(0x080219F0):off(0x080219F0)+4]=asm("b.w 0x%08x"%a_w,0x080219F0)
    # completion history (one 'ID b' pair per finished record in 0x06), 5 entries: when it is full the oldest one is dropped, so
    # the newest command (a Stop above all) is always answered.  r1 = ID, r3 = 0x200006C4 (kept); uses r0, r2
    if p['rechist']:
        ah=("adds r0,r3,#3\nldrb r2,[r3,#8]\ncmp r2,#5\nblo free\n"+"".join("ldrb r2,[r0,#%d]\nstrb r2,[r0,#%d]\n"%(k+1,k) for k in range(4))+
            "strb r1,[r0,#4]\nbx lr\nfree:\nstrb r1,[r0,r2]\nadds r2,#1\nstrb r2,[r3,#8]\nbx lr\n")
        a_ah=place(asm(ah,cur))
    # (16) Drive (0x3C) and Scan (0x1F) records in message 0x04 (E-mount-protocol-RE autofocus.md 3.3, 3.4, 4.2, 4.3)
    a_cancel=None
    if p['drivescan']:
        V=DS_VAR; ST=0x200006C4; T06=0x20000217; PH=T06+6+25; CL=0x20000458; MX=0x20000460; MV=0x20000452
        sh="asrs r0,r0,#2\n" if not p['unit'] else ""
        lib=("clampS:\ncmp r0,#0\nbge c1\nmovs r0,#0\nc1:\n"+ld('r1',MX)+"ldrh r1,[r1]\ncmp r0,r1\nble c2\nmov r0,r1\nc2:\nbx lr\n"
             "tos:\nsub.w r0,r0,#0x1000\n"+sh+"b clampS\n"
             "rclamp:\n"+ld('r1',V)+"ldrb r0,[r1,#16]\ncmp r0,#0\nbeq.w rc9\nldr r0,[r1,#12]\n"+ld('r2',CL)+"str r0,[r2]\nmovs r0,#0\nstrb r0,[r1,#16]\nrc9:\nbx lr\n"
             "cancel:\npush {r0-r3,lr}\n"+ld('r1',V)+"ldrb r2,[r1]\ncmp r2,#1\nbne ksc\ncmp r0,#0x3c\nbeq kdr\ncmp r0,#0x1f\nbne k1\n"
             "kdr:\nldrb r3,[r1,#1]\nstrb r3,[r1,#3]\nmovs r3,#1\nstrb r3,[r1,#2]\nb k1\n"
             "ksc:\ncmp r2,#2\nblt k1\ncmp r0,#0x3c\nbne k1\n"+ld('r3',ST)+"movs r1,#0x1f\nbl 0x%08x\nmovs r0,#1\nstrb r0,[r3,#2]\n"%a_ah+ld('r1',V)+
             "k1:\nmovs r0,#0\nstrb r0,[r1]\nstrb r0,[r1,#6]\nstrb r0,[r1,#7]\n"+ld('r2',PH)+"strb r0,[r2]\nbl rclamp\npop {r0-r3,pc}\n"
             "dclamp:\n"+("" if p.get('dsspeed',True) else "bx lr\n")+"push {r1-r3,lr}\ncmp r0,#0\nit lt\nrsblt r0,r0,#0\nmovw r1,#%d\nmuls r0,r1,r0\nlsrs r0,r0,#7\naddw r0,r0,#%d\nmovw r1,#5040\ncmp r0,r1\nit gt\nmovgt r0,r1\ncmp r0,#300\nit lt\nmovlt r0,#300\n"%(p['scanpwm'],p['scanpwm']//2)+
             ld('r1',V)+"ldrb r2,[r1,#16]\ncmp r2,#0\nbne sv\n"+ld('r3',CL)+"ldr r2,[r3]\nstr r2,[r1,#12]\nmovs r2,#1\nstrb r2,[r1,#16]\nsv:\n"+ld('r3',CL)+"str r0,[r3]\npop {r1-r3,pc}\n")
        a_lib=place(asm(lib,cur))
        # resolve the library entry points by assembling the same text with markers
        def entry(label):
            txt=lib.split(label+":\n")[0]
            return a_lib+len(asm(txt,a_lib)) if txt else a_lib
        A_CL,A_TOS,A_RC,A_CAN,A_DCL=entry('clampS'),entry('tos'),entry('rclamp'),entry('cancel'),entry('dclamp')
        a_cancel=A_CAN
        # record hook at 0x080209C6 (r3 = motor struct, records at [sp+4])
        rec=("ldrb.w r0,[sp,#4]\ncmp r0,#0x3c\nbeq.w drv\ncmp r0,#0x1f\nbeq.w scn\ncmp r0,#0x1c\nbeq can\ncmp r0,#0x1d\nbne back\n"
             "can:\nbl 0x%08x\nback:\n"%A_CAN+ld('r3',ST)+"ldrb.w r0,[sp,#4]\nb.w 0x080209CA\n"
             "drv:\nldrsh.w r2,[sp,#6]\nmovs r3,#0\ncmp r2,#0\nit gt\nmovgt r3,#1\n"+ld('r1',V)+"ldrb r0,[r1]\ncmp r0,#1\nbne dnew\n"+("" if p.get('dsabsorb',True) else "b dnew\n")+"ldrb r0,[r1,#17]\ncmp r0,r3\nbne dnew\n"
             "ldrb r0,[r1,#1]\nstrb r0,[r1,#3]\nmovs r0,#1\nstrb r0,[r1,#2]\nldrb.w r0,[sp,#5]\nlsrs r0,r0,#2\nstrb r0,[r1,#1]\nmov r0,r2\nbl 0x%08x\nb.w 0x08020B44\n"%A_DCL+
             "dnew:\nmovs r0,#0x3c\nbl 0x%08x\n"%A_CAN+ld('r1',V)+"ldrb.w r0,[sp,#5]\nlsrs r0,r0,#2\nstrb r0,[r1,#1]\nmovs r0,#1\nstrb r0,[r1]\nstrb r3,[r1,#17]\nmov r0,r2\nbl 0x%08x\n"%A_DCL+
             "cmp r3,#0\nmov.w r2,#0\nbeq settgt\n"+ld('r2',MX)+"ldrh r2,[r2]\nb settgt\n"
             "scn:\nbl 0x%08x\n"%A_CAN+
             "ldrb.w r0,[sp,#9]\nldrb.w r1,[sp,#10]\norr.w r4,r0,r1,lsl #8\nldrb.w r0,[sp,#11]\nldrb.w r1,[sp,#12]\norr.w r5,r0,r1,lsl #8\nldrb.w r2,[sp,#5]\n"
             "tst r2,#1\nbeq endp\nldrb.w r0,[sp,#16]\nldrb.w r1,[sp,#17]\norr.w r0,r0,r1,lsl #8\nadd r4,r4,r0\nsub.w r5,r0,r5\nb conv\n"
             "endp:\nand r0,r2,#7\ncmp r0,#6\nbne conv\nmov r0,r4\nmov r4,r5\nmov r5,r0\n"
             "conv:\nmov r0,r4\nbl 0x%08x\nmov r4,r0\nmov r0,r5\nbl 0x%08x\nmov r5,r0\n"%(A_TOS,A_TOS)+
             "cmp r5,r4\nbge up\nadds r4,r4,#%d\nsubs r5,r5,#%d\nb nb\nup:\nsubs r4,r4,#%d\nadds r5,r5,#%d\nnb:\n"%((SCAN_RUNUP,)*4)+
             "tst r2,#1\nbne cb\ntst r2,#8\nbeq cb\n"+ld('r0',ST)+"ldrh r0,[r0,#0xc]\nsubs r1,r0,r4\nit mi\nrsbmi r1,r1,#0\nsubs r3,r0,r5\nit mi\nrsbmi r3,r3,#0\n"
             "cmp r3,r1\nbge cb\nmov r0,r4\nmov r4,r5\nmov r5,r0\n"
             "cb:\nmov r0,r4\nbl 0x%08x\nmov r4,r0\nmov r0,r5\nbl 0x%08x\nmov r5,r0\n"%(A_CL,A_CL)+
             ld('r1',V)+"strh r5,[r1,#8]\nmovs r0,#2\nstrb r0,[r1]\nmov r2,r4\n"
             "settgt:\n"+ld('r3',ST)+"strh r2,[r3,#0x10]\nldrh r0,[r3,#0xc]\nmovs r1,#0\ncmp r2,r0\nbeq st\nmov.w r1,#2\nbgt st\nmovs r1,#4\nst:\nstrb r1,[r3]\nb.w 0x08020AE8\n")
        a_rec=place(asm(rec,cur))
        img[off(0x080209C6):off(0x080209C6)+4]=asm("b.w 0x%08x"%a_rec,0x080209C6)
        # per-frame state machine, run at the start of the 0x06 build (0x08021B96)
        # Fn pressed (0x05 pl[62] turns into 3 = MF): end a running Drive / Scan and report it as finished, so that it does
        # not go on after the Fn move and the body is not left waiting (Scan: 10 30 00 or 30 00, then 1F 00; Drive: 3C p)
        fn=(ld('r0',AFMF_RAM)+"ldrb r0,[r0]\nldrb r1,[r4,#18]\nstrb r0,[r4,#18]\ncmp r0,#3\nbne nofn\ncmp r1,#3\nbeq nofn\n"
            "ldrb r0,[r4]\ncmp r0,#0\nbeq nofn\ncmp r0,#1\nbne fnsc\nldrb r1,[r4,#1]\nstrb r1,[r4,#3]\nmovs r1,#1\nstrb r1,[r4,#2]\nb fnend\n"
            "fnsc:\nldrb r1,[r4,#6]\nadds r2,r4,#20\ncmp r0,#2\nbne fnsw\nmovs r3,#0x10\nstrb r3,[r2,r1]\nadds r1,#1\n"
            "fnsw:\nmovs r3,#0x30\nstrb r3,[r2,r1]\nadds r1,#1\nmovs r3,#0xff\nstrb r3,[r2,r1]\nadds r1,#1\nstrb r1,[r4,#6]\n"
            "fnend:\nmovs r3,#0\nstrb r3,[r4]\nbl 0x%08x\nnofn:\n"%A_RC)
        fr=("push {r4-r7,lr}\n"+ld('r4',V)+ld('r5',ST)+fn+"ldrb r0,[r4]\ncmp r0,#2\nbeq s1\ncmp r0,#3\nbeq s2\ncmp r0,#1\nbne ph\n"
            "bl arr\ncmp r0,#0\nbeq.w ph\nldrb r1,[r4,#1]\nstrb r1,[r4,#3]\nmovs r1,#1\nstrb r1,[r4,#2]\nmovs r1,#0\nstrb r1,[r4]\nldrb r2,[r5,#8]\ncmp r2,#0\nbne.w q1\nstrb r1,[r5,#2]\nq1:\nbl 0x%08x\nb ph\n"%A_RC+
            "s1:\nbl arr\ncmp r0,#0\nbeq.w ph\nmovs r0,#0\nldrb r2,[r5,#8]\ncmp r2,#0\nbne.w q2\nstrb r0,[r5,#2]\nq2:\n"+ld('r1',CL)+"ldr r0,[r1]\nstr r0,[r4,#12]\nmovs r0,#1\nstrb r0,[r4,#16]\nmovw r0,#%d\nstr r0,[r1]\n"%p['scanpwm']+
            "ldrh r2,[r4,#8]\nstrh r2,[r5,#0x10]\nldrh r0,[r5,#0xc]\nmovs r1,#0\ncmp r2,r0\nbeq g\nmov.w r1,#2\nbgt g\nmovs r1,#4\ng:\nstrb r1,[r5]\n"
            +ld('r0',MV)+"movs r1,#2\nstrb r1,[r0]\nmovs r0,#0x10\nstrb r0,[r4,#20]\nmovs r0,#0x20\nstrb r0,[r4,#21]\nmovs r0,#2\nstrb r0,[r4,#6]\nmovs r0,#3\nstrb r0,[r4]\nb ph\n"
            "s2:\nbl arr\ncmp r0,#0\nbeq.w ph\nmovs r0,#0\nldrb r2,[r5,#8]\ncmp r2,#0\nbne.w q3\nstrb r0,[r5,#2]\nq3:\nbl 0x%08x\n"%A_RC+
            "ldrb r1,[r4,#6]\nadds r2,r4,#20\nmovs r0,#0x30\nstrb r0,[r2,r1]\nadds r1,#1\nmovs r0,#0xff\nstrb r0,[r2,r1]\nadds r1,#1\nstrb r1,[r4,#6]\nmovs r0,#0\nstrb r0,[r4]\n"
            "ph:\nldrb r1,[r4,#6]\ncmp r1,#0\nbeq.w ev\nldrb r0,[r4,#20]\nldrb r2,[r4,#21]\nstrb r2,[r4,#20]\nldrb r2,[r4,#22]\nstrb r2,[r4,#21]\nldrb r2,[r4,#23]\nstrb r2,[r4,#22]\n"
            "subs r1,#1\nstrb r1,[r4,#6]\ncmp r0,#0xff\nbne wp\nmovs r0,#6\nstrb r0,[r4,#7]\nmovs r0,#0\nwp:\n"+ld('r2',PH)+"strb r0,[r2]\n"
            "ev:\nldrb r0,[r4,#7]\ncmp r0,#0\nbeq.w done\nsubs r0,#1\nstrb r0,[r4,#7]\ncmp r0,#0\nbne.w done\nmov r3,r5\nmovs r1,#0x1f\nbl 0x%08x\nmovs r0,#1\nstrb r0,[r5,#2]\n"%a_ah+
            "done:\npop {r4-r7,pc}\n"
            "arr:\n"+ld('r0',MV)+"ldrb r0,[r0]\ncmp r0,#0\nbne.w a0\nldrb r0,[r5,#2]\ncmp r0,#1\nbne a0\nbx lr\na0:\nmovs r0,#0\nbx lr\n")
        a_fr=place(asm(fr,cur))
        stub=("bl 0x%08x\n"%a_fr)+ld('r0',ST)+"ldrb r0,[r0,#2]\nb.w 0x08021B9A\n"
        a_stub=place(asm(stub,cur))
        img[off(0x08021B96):off(0x08021B96)+4]=asm("b.w 0x%08x"%a_stub,0x08021B96)
        # 0x06 tail: append the 4-byte Drive reply 3C p 00 00 (0x08021C16)
        tl=(ld('r1',V)+"ldrb r0,[r1,#2]\ncmp r0,#0\nbeq.w out\nmovs r0,#0\nstrb r0,[r1,#2]\nldrb.w r12,[r1,#3]\n"+ld('r2',T06)+"ldrb r3,[r2,#1]\ncmp r3,#58\nbhi out\n"
            "adds r0,r2,r3\nsubs r0,#3\nmovs r1,#0x3c\nstrb r1,[r0]\nstrb.w r12,[r0,#1]\nmovs r1,#0\nstrb r1,[r0,#2]\nstrb r1,[r0,#3]\nadds r3,#4\nstrb r3,[r2,#1]\n"
            "adds r0,r2,r3\nsubs r0,#1\nmovs r1,#0x55\nstrb r1,[r0]\nout:\n"+ld('r0',T06)+"ldrb r2,[r0,#1]\nb.w 0x08021C1A\n")
        a_tl=place(asm(tl,cur))
        img[off(0x08021C16):off(0x08021C16)+4]=asm("b.w 0x%08x"%a_tl,0x08021C16)
    # (7) message 0x16 (camera shutdown): brake the motor and clear the motion state right away
    if p['stop'] or p['drivescan']:
        pb=(("movs r0,#0\nbl 0x%08x\n"%a_cancel) if a_cancel else "")+("bl 0x0802212C\nmovs r0,#0\n"+ld('r1',0x20000452)+"strb r0,[r1]\n"+ld('r1',0x200006C4)+"strb r0,[r1]\n"+ld('r1',0x2000021E)+"strb r0,[r1]\n"+ld('r1',0x200006D4)+"strh r0,[r1]\nmovs r0,#8\n"+ld('r1',0x20000451)+"b.w 0x08021EDC\n")
        a_pb=place(asm(pb,cur))
        img[off(0x08021ED8):off(0x08021ED8)+4]=asm("b.w 0x%08x"%a_pb,0x08021ED8)
    # (8) PID: output 0 = brake (both compare values to the stock stop value) instead of both 0
    if p['pid']:
        bk=("mov r4,r0\ncmp r4,#0\nbne cont\nmovw r1,#0x2134\n"+ld('r0',0x40000400)+"bl 0x08022AFE\nmovw r1,#0x2134\n"+ld('r0',0x40000400)+"bl 0x08022AFA\npop {r4,pc}\ncont:\nb.w 0x08022656\n")
        a_bk=place(asm(bk,cur))
        img[off(0x08022652):off(0x08022652)+4]=asm("b.w 0x%08x"%a_bk,0x08022652)
    # (11) message 0x01 capability bitmap: declare only what is implemented
    img[off(0x080234D5):off(0x080234D5)+8]=caps_encode(sorted(set(p['caps'])|(set(OPT_IDS) if p['optfile'] else set())|(set(DS_IDS) if p['drivescan'] else set())))
    # (15) messages 0x3D, 0x3A, 0x3B: the lens's optical file (one per lens index, built from the GUI values)
    if p['optfile']:
        files=[optical_file(p['focal'][i],p['maxap'][i],p['minap'][i],p['xpd'][i]) for i in range(10)]
        FL=len(files[0]); assert all(len(f)==FL for f in files) and FL+16<=488
        a_files=place(b''.join(files))
        RX,TXQ,BUF,VAR=0x200005A0,0x20000494,OPT_BUF,OPT_BUF+0x200
        # dispatcher entry: take 0x3D / 0x3A / 0x3B, queue the reply, leave everything else to the stock code
        d=("push {r3-r7,lr}\n"+ld('r0',RX)+"ldrb r6,[r0,#5]\ncmp r6,#0x3d\nbeq mine\ncmp r6,#0x3a\nbeq mine\ncmp r6,#0x3b\nbeq mine\nb.w 0x08020B68\n"
           "mine:\nldrb r1,[r0,#6]\nldrb r2,[r0,#7]\n"+ld('r3',VAR)+"strb r1,[r3]\nstrb r2,[r3,#1]\n"
           "movs r2,#72\ncmp r6,#0x3d\nbeq q\nmovs r2,#32\ncmp r6,#0x3a\nbne big\ncmp r1,#0\nbne out\nb q\nbig:\nmovw r2,#500\n"
           "q:\nmov r0,r6\nmovs r3,#0x14\nbl 0x080223E0\nout:\npop {r3-r7,pc}\n")
        a_d=place(asm(d,cur))
        img[off(0x08020B64):off(0x08020B64)+4]=asm("b.w 0x%08x"%a_d,0x08020B64)
        # frame builder: our three replies are built in BUF and sent from there (0x3B is 500 bytes, the stock
        # transmit buffer is 256); every other reply points DMA2 stream 7 back at the stock buffer first
        b=("cmp r0,#0x3d\nbeq mine\ncmp r0,#0x3a\nbeq mine\ncmp r0,#0x3b\nbeq mine\n"+ld('r2',0x400264C4)+ld('r3',TXQ)+"str r3,[r2]\n"
           "push {r3,r4,r5,lr}\nmov r4,r0\nb.w 0x0802225C\n"
           "mine:\npush {r4-r7,lr}\nmov r5,r0\nmov r7,r1\n"+ld('r4',BUF)+"movs r0,#0\nmovs r2,#0\nz:\nstrb r0,[r4,r2]\nadds r2,#1\ncmp r2,r7\nblo z\n"
           "movs r0,#0xf0\nstrb r0,[r4]\nstrb r7,[r4,#1]\nlsrs r0,r7,#8\nstrb r0,[r4,#2]\nmovs r0,#3\ncmp r5,#0x3d\nbne c3\nmovs r0,#2\nc3:\nstrb r0,[r4,#3]\nstrb r5,[r4,#5]\n"
           "cmp r5,#0x3d\nbne n3d\nmovs r0,#1\nstrb r0,[r4,#6]\nb sum\n"
           "n3d:\ncmp r5,#0x3a\nbne n3a\nmovw r0,#%d\nstrb r0,[r4,#7]\nlsrs r0,r0,#8\nstrb r0,[r4,#8]\nmovs r0,#1\nstrb r0,[r4,#11]\nb sum\n"%(FL+16)+
           "n3a:\n"+ld('r3',VAR)+"ldrb r0,[r3]\nstrb r0,[r4,#7]\nldrb r0,[r3,#1]\nstrb r0,[r4,#8]\n"
           +ld('r3',0x20000432)+"ldrb r0,[r3]\ncmp r0,#9\nbls okidx\nmovs r0,#0\nokidx:\nmovw r1,#%d\nmuls r0,r1\n"%FL+ld('r1',a_files)+"adds r1,r1,r0\n"
           "adds r2,r4,#9\nmovs r3,#0\ncp:\nldrb r0,[r1,r3]\nstrb r0,[r2,r3]\nadds r3,#1\ncmp r3,#%d\nblo cp\n"%FL+
           "sum:\nmovs r0,#0\nmovs r2,#1\nsubs r3,r7,#3\ns:\nldrb r1,[r4,r2]\nadds r0,r0,r1\nadds r2,#1\ncmp r2,r3\nblo s\n"
           "strb r0,[r4,r3]\nlsrs r0,r0,#8\nadds r3,#1\nstrb r0,[r4,r3]\nmovs r0,#0x55\nadds r3,#1\nstrb r0,[r4,r3]\n"
           +ld('r2',0x400264C4)+"str r4,[r2]\npop {r4-r7,pc}\n")
        a_b=place(asm(b,cur))
        img[off(0x08022258):off(0x08022258)+4]=asm("b.w 0x%08x"%a_b,0x08022258)
    # (13) record history fix: remember only Stop/Move tags (the ones the stock reply builder can answer),
    #      and never more than the newest 5 (the stock code overwrote its own counter and then memory)
    if p['rechist']:
        rh="ldrb.w r1,[sp,#4]\n"+ld('r3',0x200006C4)+"cmp r1,#0x1c\nbeq rec\ncmp r1,#0x1d\nbne skip\nrec:\nbl 0x%08x\nskip:\nb.w 0x080209C6\n"%a_ah
        a_rh=place(asm(rh,cur))
        img[off(0x080209B2):off(0x080209B2)+4]=asm("b.w 0x%08x"%a_rh,0x080209B2)
    # (24) a new target within the arrival tolerance ends the move, but the stock code only clears the motor state: the motor output
    #      stays as it was (a running motor keeps pushing, and nothing checks for a stall any more).  Brake first, as Stop does.
    br="bl 0x0802212C\nmovs r0,#0\n"+ld('r1',0x200006C4)+"b.w 0x08020AFC\n"
    a_br=place(asm(br,cur)); img[off(0x08020AF8):off(0x08020AF8)+4]=asm("b.w 0x%08x"%a_br,0x08020AF8)
    # (25) message 0x04: the records (r0 bytes from 0x200005B3) are copied into a 24-byte stack buffer without a length check, and
    #      behind a 0x2F record (3 bytes) r0 - 3 bytes are copied, which wraps around below 3.  At most 24; nothing behind 0x2F = no command.
    ln=ld('r1',0x200005B3)+"ldrb r1,[r1]\ncmp r1,#0x2f\nbne lim\ncmp r0,#3\nbls none\nlim:\ncmp r0,#24\nit hi\nmovhi r0,#24\nb.w 0x08020980\nnone:\nbx lr\n"
    a_ln=place(asm(ln,cur)); img[off(0x08020D02):off(0x08020D02)+4]=asm("bl 0x%08x"%a_ln,0x08020D02)
    # (14) position report fix: 0x06 pl[20..21] ('focus position now') = the reported position, pl[6] bit 4 ('position valid') set
    if p['posfix']:
        pf=("strb r0,[r1,#0x1a]\nldrb.w r0,[sp,#1]\nstrb r0,[r1,#9]\nstrb r0,[r1,#0x1b]\nmovs r2,#0x10\nstrb r2,[r1,#0xc]\nb.w 0x08021B88\n")
        a_pf=place(asm(pf,cur))
        img[off(0x08021B82):off(0x08021B82)+4]=asm("b.w 0x%08x"%a_pf,0x08021B82)
    # (3) STOP + ADC off
    if p['stop']:
        a_st=place(asm(STOP_ASM(ld),cur))
        img[off(0x08021CE8):off(0x08021CE8)+4]=asm("bl 0x%08x"%a_st,0x08021CE8)
        # (17) camera silent: sleep without message 0x16.  The stock firmware sleeps only after 0x16, so it runs at full
        #      speed when it is mounted on a switched-off body or the battery is inserted (state 0 waits for PB8), when a
        #      handshake stops half way, or when the body goes off without 0x16.  Lines (E-mount-protocol-RE pin table):
        #      PB8 = BODY_CS_LENS, high only while a body frame is sent, low otherwise; PA10 = the body's TXD, idle high
        #      while the body's UART is on, driven low by the body at the end of its power-off sequence.
        #      Timer A runs while PB8 is low and no frame arrives; timer B runs while that holds and PA10 is low too.
        #        state 0 (nothing from the body since power-up or wake): A >= 10 s.  Sleeping is harmless here: the
        #          body's first CS-high (PB8) wakes the STOP loop, exactly where the stock firmware would have gone on.
        #        handshake states (1-4 and others): B >= 10 s, or A >= 60 s (a live body never pauses that long here).
        #        state 5 (running): B >= 60 s only; a pause with the body's UART still on (PA10 high) never sleeps.
        #        state 8 (0x16 answered): the stock code (0x08021C72) switches the UART off and then waits for the body's TXD to
        #          go low, high and low again, with no time limit: if the body does it differently or the firmware misses an
        #          edge, the MCU stays awake until the next power-on.  The same steps are done here, plus a limit: 10 s with
        #          PB8 low in that wait also leads to STOP.  PB8 high while waiting for TXD high = the body is back (as stock).
        #        state 0x0A (parking before 0x16 is answered, 3 s at most): like the handshake states.
        #      Before STOP the motor is stopped and its motion state cleared; PB8 high wakes it and state 0 handshakes.
        V=BOOT_SLEEP_VAR
        clr=(("movs r0,#0\nbl 0x%08x\n"%a_cancel) if a_cancel else "")+("bl 0x0802212C\nmovs r0,#0\n"+ld('r1',0x20000452)+"strb r0,[r1]\n"+ld('r1',0x200006C4)+"strb r0,[r1]\n"+ld('r1',0x2000021E)+"strb r0,[r1]\n"+ld('r1',0x200006D4)+"strh r0,[r1]\n")
        wd=("push {r4,lr}\n"+ld('r4',V)+ld('r0',0x20000451)+"ldrb r3,[r0]\ncmp r3,#8\nbeq.w off\n"
            +ld('r0',0x42408220)+"ldr r0,[r0]\ncmp r0,#0\nbne reset\n"+ld('r0',RXFLAG)+"ldrb r0,[r0]\ncmp r0,#0\nbne reset\n"
            "ldr r1,[r4,#8]\n"
            "ldr r2,[r4]\ncmp r2,#0\nbne arun\nmovs r2,#1\nstr r2,[r4]\nstr r1,[r4,#4]\n"
            "arun:\n"+ld('r0',0x42400228)+"ldr r0,[r0]\ncmp r0,#0\nbne breset\n"
            "ldr r2,[r4,#12]\ncmp r2,#0\nbne brun\nmovs r2,#1\nstr r2,[r4,#12]\nstr r1,[r4,#16]\nb brun\n"
            "breset:\nmovs r2,#0\nstr r2,[r4,#12]\n"
            "brun:\nldr r2,[r4,#4]\nsubs r2,r1,r2\nmov.w r12,#0\nldr r0,[r4,#12]\ncmp r0,#0\nbeq nob\nldr r0,[r4,#16]\nsub r12,r1,r0\n"
            "nob:\ncmp r3,#0\nbne n0\n"+ld('r0',SLEEP_10S)+"cmp r2,r0\nbhs slp\nb done\n"
            "n0:\ncmp r3,#5\nbne nh\n"+ld('r0',SLEEP_60S)+"cmp r12,r0\nbhs slp\nb done\n"
            "nh:\n"+ld('r0',SLEEP_10S)+"cmp r12,r0\nbhs slp\n"+ld('r0',SLEEP_60S)+"cmp r2,r0\nbhs slp\nb done\n"
            "slp:\n"+clr+"bl 0x%08x\n"%a_st+
            "reset:\nmovs r2,#0\nstr r2,[r4]\nstr r2,[r4,#12]\n"
            "done:\npop {r4,lr}\nb.w 0x08021A90\n"
            # state 8: stock 0x08021C72..0x08021CE8 with a time limit.  r4 = V, r2 = tick of the last PB8 high, r3 = next TXD level
            "off:\nmovs r0,#0\n"+ld('r1',0x2000044C)+"str r0,[r1]\no1:\nldr r0,[r1]\ncmp r0,#12\nbls o1\n"
            "movs r1,#0\n"+ld('r0',0x40011000)+"bl 0x08022BE8\nbl 0x08022184\nmovs r0,#0\n"+ld('r1',0x424002A4)+"str r0,[r1]\n"
            "ldr r2,[r4,#8]\nmovs r3,#0\n"
            "o2:\n"+ld('r1',0x42408220)+"ldr r0,[r1]\ncmp r0,#0\nbeq o3\nldr r2,[r4,#8]\ncmp r3,#1\nbeq back\n"
            "o3:\n"+ld('r1',0x42400228)+"ldr r0,[r1]\nand r1,r3,#1\ncmp r0,r1\nbne o4\nadds r3,#1\ncmp r3,#3\nbeq o5\nb o2\n"
            "o4:\nldr r0,[r4,#8]\nsubs r0,r0,r2\n"+ld('r1',SLEEP_10S)+"cmp r0,r1\nblo o2\n"
            "o5:\nmovs r0,#0\n"+ld('r1',0x2000044C)+"str r0,[r1]\no6:\nldr r0,[r1]\ncmp r0,#200\nbls o6\nbl 0x%08x\nb reset\n"%a_st+
            "back:\nmovs r0,#0\n"+ld('r1',0x20000451)+"strb r0,[r1]\n"+ld('r0',0x0017799C)+ld('r1',0x20000480)+"str r0,[r1]\nb reset\n")
        a_wd=place(asm(wd,cur))
        img[off(0x08022EBC):off(0x08022EBC)+4]=asm("bl 0x%08x"%a_wd,0x08022EBC)
        tk=ld('r1',V)+"ldr r0,[r1,#8]\nadds r0,#1\nstr r0,[r1,#8]\npush {r4,lr}\nmovs r1,#1\nb.w 0x08022770\n"
        a_tk=place(asm(tk,cur))
        img[off(0x0802276C):off(0x0802276C)+4]=asm("b.w 0x%08x"%a_tk,0x0802276C)
    # (23) move finished: the stock firmware has no "target reached" test, it only compares the ADC value every 100 ms, so a
    #      move is reported 100 or 200 ms after its start even when it took 10 ms.  Here a running move (motor state 3) ends
    #      once the position has stayed within the arrival tolerance and at rest for N ms.  The stock test keeps running next
    #      to it and still ends moves that stall or never settle, so this can only make the report earlier.
    #        tolerance: the GUI value, or half an ADC step where one ADC count is more than one position unit (near and far end)
    #        at rest: within 1 position unit or 1 ADC count of where the timer started
    #        targets at the two ends are left to the stock end-of-travel test, which is immediate and sets the end flags
    #      Direction = 0 makes the stock state machine (0x08021D5A) finish the move in the same pass of the main loop.
    if p['donems']:
        UDIV_R0_R0_R2=".short 0xfbb0,0xf0f2\n"        # keystone's default Thumb target does not know UDIV
        dn=("push {r4-r6,lr}\n"+ld('r0',0x20000452)+"ldrb r0,[r0]\ncmp r0,#3\nbne.w out\n"+ld('r4',0x200006C4)+"ldrb r0,[r4]\ncmp r0,#0\nbeq.w out\n"
            "ldrh r1,[r4,#0x10]\ncmp r1,#1\nbls.w out\n"+ld('r0',0x20000460)+"ldrh r0,[r0]\nsubs r0,#1\ncmp r1,r0\nbhs.w out\n"
            # ticks since the last pass; 0x2000043C restarts from 0 at every move start and every 100 ms
            +ld('r5',DONE_VAR)+ld('r0',0x2000043C)+"ldr r0,[r0]\nldr r2,[r5]\nstr r0,[r5]\ncmp r0,r2\nit hs\nsubhs r0,r0,r2\nldr r3,[r5,#4]\nadds r3,r3,r0\n"
            # r12 = tolerance: max(GUI value, ceil(5 / ADC counts per 10 units)) where that is below 10 counts
            "mov.w r12,#%d\n"%p['tol']+"add.w r0,r1,#9\nmovs r2,#10\n"+UDIV_R0_R0_R2+"add.w r0,r0,r0,lsl #1\n"+ld('r2',0x200002EE)+"ldrh.w r2,[r2,r0,lsl #1]\n"
            "cmp r2,#10\nbhs tl\ncbz r2,tl\nadds r0,r2,#4\n"+UDIV_R0_R0_R2+"cmp r0,r12\nit hi\nmovhi r12,r0\n"
            "tl:\nldrh r2,[r4,#0xc]\nsubs r0,r2,r1\nit mi\nrsbmi r0,r0,#0\ncmp r0,r12\nbhi restart\n"
            "ldrh r0,[r5,#8]\nsubs r0,r2,r0\nadds r0,#1\ncmp r0,#2\nbls still\n"
            "ldrh r0,[r4,#0x12]\nldrh r6,[r5,#10]\nsubs r0,r0,r6\nadds r0,#1\ncmp r0,#2\nbls still\n"
            "restart:\nstrh r2,[r5,#8]\nldrh r0,[r4,#0x12]\nstrh r0,[r5,#10]\nmovs r3,#0\nb keep\n"
            "still:\nmovw r0,#%d\ncmp r3,r0\nblo keep\nbl 0x0802212C\nmovs r3,#0\nstrb r3,[r4]\n"%(p['donems']*100)+
            "keep:\nstr r3,[r5,#4]\nout:\npop {r4-r6,lr}\nb.w 0x%08x\n"%(a_wd if p['stop'] else 0x08021A90))
        a_dn=place(asm(dn,cur))
        img[off(0x08022EBC):off(0x08022EBC)+4]=asm("bl 0x%08x"%a_dn,0x08022EBC)
    end=cur
    res=bytearray(img[:APP_END-BASE])+b'\0'*(end-APP_END)
    for a,b in out: res[off(a):off(a)+len(b)]=b
    return HDRTXT+bytes(res)


# Pins while asleep (STOP, "release pins" option).  Per port: pins kept as they are (wake inputs PA10, PB8 with their
# pull-ups), control outputs held at their idle level (no floating inputs on the motor driver or other chips), every
# other pin analog with no pull.  Saved MODER/PUPDR/ODR are restored first thing after wake (PA1 always as 0).
#   PA1  output 0, PA7  output 1 (their levels while running; the stock init sets PA7 with GPIO_SetBits)
#   PB7  output 0 (adapter CS, idle low)
#   PB0, PB1  output 1 (the brake level the TIM3 outputs already hold before STOP)
PIN_PORTS=[(0x40020000,(10,),((1,0),(7,1))),      # GPIOA
           (0x40020400,(8,),((0,1),(1,1),(7,0))), # GPIOB
           (0x40020800,(),()),                    # GPIOC
           (0x40021C00,(),())]                    # GPIOH (PH0/PH1 oscillator pins)
PIN_SAVE=48                                       # stack offset of the saved registers: 12 bytes per port, then RCC AHB1ENR
def _pin_consts(keep,outs):
    k=0
    for i in keep: k|=3<<(2*i)
    om=0; ov=0
    for i,_ in outs: om|=3<<(2*i); ov|=1<<(2*i)
    c=(0xFFFFFFFF & ~k & ~om)|ov
    bsrr=0
    for i,v in outs: bsrr|=(1<<i) if v else (1<<(i+16))
    return k,c,bsrr
def PINS_PRE(ld):
    a=PIN_SAVE+12*len(PIN_PORTS)
    s=ld('r1',0x40023830)+"ldr r0,[r1]\nstr r0,[sp,#%d]\norr r0,r0,#0x87\nstr r0,[r1]\ndsb\n"%a
    for n,(b,keep,outs) in enumerate(PIN_PORTS):
        k,c,bsrr=_pin_consts(keep,outs); o=PIN_SAVE+12*n
        s+=ld('r1',b)+"ldr r0,[r1]\nstr r0,[sp,#%d]\nldr r0,[r1,#0xc]\nstr r0,[sp,#%d]\nldr r0,[r1,#0x14]\nstr r0,[sp,#%d]\n"%(o,o+4,o+8)
        if bsrr: s+=ld('r0',bsrr)+"str r0,[r1,#0x18]\n"
        s+=ld('r3',k)+"ldr r0,[r1,#0xc]\nand r0,r0,r3\nstr r0,[r1,#0xc]\nldr r0,[r1]\nand r0,r0,r3\n"+ld('r2',c)+"orr r0,r0,r2\nstr r0,[r1]\n"
    return s
def PINS_POST(ld):
    s=""
    for n,(b,keep,outs) in enumerate(PIN_PORTS):
        o=PIN_SAVE+12*n
        # PA1 is high after a lens-select shutdown (0x08021EE6); the stock firmware restarts there with PA1 = 0, so do the same
        pa1="bic r0,r0,#2\n" if b==0x40020000 else ""
        s+=ld('r1',b)+"ldr r0,[sp,#%d]\nstr r0,[r1,#0xc]\nldr r0,[sp,#%d]\n%sstr r0,[r1,#0x14]\nldr r0,[sp,#%d]\nstr r0,[r1]\n"%(o+4,o+8,pa1,o)
    s+=ld('r1',0x40023830)+"ldr r0,[sp,#%d]\nstr r0,[r1]\n"%(PIN_SAVE+12*len(PIN_PORTS))
    return s
STOP_FRAME=PIN_SAVE+12*len(PIN_PORTS)+8          # bytes of stack used by STOP_ASM

def FN_CLEAR(ld):
    # (27) Fn key state as after a power-up (r0 = 0): +0 pressed, +1 next end, +4 press time, +8 key level, +9 last sample.  The stock
    #      firmware restarts after a shutdown; after STOP the old state went on (first press to the far end, or MF without a press)
    return ld('r1',0x2000041C)+"strh r0,[r1]\nstr r0,[r1,#4]\nstrh r0,[r1,#8]\n"
def STOP_ASM(ld):
    # before STOP put GPIOA/B/C into analog mode (as stock does before STANDBY), keeping the
    #       wake pins PA10 and PB8; restore MODER/PUPDR first thing after wake.
    return ("push {r4-r7,lr}\nsub sp,#%d\n"%STOP_FRAME+ld('r4',0x40000400)+"""movw r0,#8401
str r0,[r4,#0x3c]
str r0,[r4,#0x40]
movs r0,#1
str r0,[r4,#0x14]
"""+ld('r5',0x40012000)+"""ldr r0,[r5,#8]
str r0,[sp,#40]
movs r0,#0
str r0,[r5,#8]
"""+ld('r4',0x40013C00)+"""ldr r0,[r4]
str r0,[sp,#0]
ldr r0,[r4,#8]
str r0,[sp,#4]
ldr r0,[r4,#0xc]
str r0,[sp,#8]
"""+ld('r5',0x40013800)+"""ldr r0,[r5,#0x10]
str r0,[sp,#12]
bic r0,r0,#0xf
orr r0,r0,#1
bic r0,r0,#0xf00
str r0,[r5,#0x10]
mov.w r0,#0x100
str r0,[r4,#8]
mov.w r0,#0x400
str r0,[r4,#0xc]
mov.w r0,#0x500
str r0,[r4,#0x14]
str r0,[r4,#0]
"""+ld('r6',0xE000E100)+"""ldr r0,[r6]
str r0,[sp,#16]
ldr r0,[r6,#4]
str r0,[sp,#20]
ldr r0,[r6,#8]
str r0,[sp,#24]
mvn r0,#0
str r0,[r6,#0x80]
str r0,[r6,#0x84]
str r0,[r6,#0x88]
mov.w r0,#0x800000
str r0,[r6,#0x180]
mov.w r0,#0x100
str r0,[r6,#0x184]
mov.w r0,#0x800000
str r0,[r6]
mov.w r0,#0x100
str r0,[r6,#4]
"""+ld('r4',0x40023800)+"""ldr r0,[r4,#8]
str r0,[sp,#44]
"""+ld('r4',0xE000E010)+"""ldr r0,[r4]
str r0,[sp,#28]
movs r0,#0
str r0,[r4]
"""+ld('r5',0x40007000)+"""ldr r0,[r5]
str r0,[sp,#32]
bic r0,r0,#3
orr r0,r0,#0x200
orr r0,r0,#1
str r0,[r5]
"""+ld('r6',0xE000ED10)+"""ldr r0,[r6]
str r0,[sp,#36]
orr r0,r0,#4
str r0,[r6]
"""+PINS_PRE(ld)+ld('r7',0x40020410)+"""sleep:
ldr r0,[r7]
tst r0,#0x100
bne wake
cpsid i
dsb
wfi
isb
ldr r0,[r7]
tst r0,#0x100
bne wake
"""+ld('r1',0x40013C14)+"""mov.w r0,#0x500
str r0,[r1]
"""+ld('r1',0xE000E280)+"""mov.w r0,#0x800000
str r0,[r1]
mov.w r0,#0x100
str r0,[r1,#4]
dsb
b sleep
wake:
"""+PINS_POST(ld)+ld('r6',0xE000ED10)+"""ldr r0,[sp,#36]
str r0,[r6]
"""+ld('r5',0x40007000)+"""ldr r0,[sp,#32]
str r0,[r5]
"""+ld('r4',0x40023800)+"""ldr r0,[r4]
orr r0,r0,#0x10000
str r0,[r4]
w1:
ldr r0,[r4]
tst r0,#0x20000
beq w1
ldr r0,[r4]
orr r0,r0,#0x1000000
str r0,[r4]
w2:
ldr r0,[r4]
tst r0,#0x2000000
beq w2
ldr r0,[sp,#44]
bic r0,r0,#3
orr r0,r0,#2
str r0,[r4,#8]
w3:
ldr r0,[r4,#8]
and r0,r0,#0xc
cmp r0,#8
bne w3
"""+ld('r4',0x40013C00)+"""mov.w r0,#0x500
str r0,[r4,#0x14]
ldr r0,[sp,#0]
str r0,[r4]
ldr r0,[sp,#4]
str r0,[r4,#8]
ldr r0,[sp,#8]
str r0,[r4,#0xc]
"""+ld('r5',0x40013800)+"""ldr r0,[sp,#12]
str r0,[r5,#0x10]
"""+ld('r6',0xE000E100)+"""mvn r0,#0
str r0,[r6,#0x80]
str r0,[r6,#0x84]
str r0,[r6,#0x88]
mov.w r0,#0x800000
str r0,[r6,#0x180]
mov.w r0,#0x100
str r0,[r6,#0x184]
ldr r0,[sp,#16]
str r0,[r6]
ldr r0,[sp,#20]
str r0,[r6,#4]
ldr r0,[sp,#24]
str r0,[r6,#8]
"""+ld('r4',0xE000E010)+"""ldr r0,[sp,#28]
str r0,[r4]
"""+ld('r4',0x40026400)+"""ldr r0,[r4,#0x10]
bic r0,r0,#1
str r0,[r4,#0x10]
d1:
ldr r0,[r4,#0x10]
tst r0,#1
bne d1
movs r0,#0x3d
str r0,[r4,#8]
movs r0,#10
str r0,[r4,#0x14]
ldr r0,[r4,#0x10]
orr r0,r0,#1
str r0,[r4,#0x10]
"""+ld('r5',0x40012000)+"""movs r0,#0
str r0,[r5]
ldr r0,[sp,#40]
bic r0,r0,#0x40000000
bic r0,r0,#0x400000
str r0,[r5,#8]
movs r1,#200
dl:
subs r1,r1,#1
bne dl
ldr r0,[r5,#8]
orr r0,r0,#0x40000000
str r0,[r5,#8]
"""+ld('r0',0x40020400)+"""mov.w r1,#0x1000
bl 0x080211D4
rsbs r0,r0,#1
"""+ld('r1',0x20000456)+"""strb r0,[r1]
movs r0,#0
"""+FN_CLEAR(ld)+ld('r1',0x200002B9)+"""strb r0,[r1]
bl 0x08021384
movs r0,#0
"""+ld('r1',0x20000451)+"""strb r0,[r1]
"""+ld('r0',0x0017799C)+ld('r1',0x20000480)+"""str r0,[r1]
cpsie i
add sp,#%d
pop {r4-r7,pc}
""" % STOP_FRAME+"""
""")
