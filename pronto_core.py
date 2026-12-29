# -*- coding: utf-8 -*-
"""PRONTO V1.03 patch core: parse / validate / build.  pip install keystone-engine"""
import math, struct
from fractions import Fraction
BASE=0x08020000; HDRTXT=b'GFX2CANON_V1.001'; STOCK_LEN=14116; APP_END=0x08023714
REC=0x08023232                      # 10 records x4: focal mm, max code, min code, defocus
NAME_AT=[0x0802343C,0x08023450,0x08023464,0x08023478,0x080233EC,0x080233D8,0x08023400,0x08023414,0x080233C4,0x08023428]
HOOKS={0x0802142E:'00eb8100',0x08020D64:'b0f5b05f',0x0802143E:'1820',0x08021CE8:'00f0cefc',
 0x08020A10:'2821',0x08020A42:'2821',0x08020ACA:'2821',0x08020A6E:'41f2d071',0x080213C8:'41f2d070',
 0x08021226:'0a21',0x080219F0:'0246501a',0x08020AF4:'032c',0x08021444:'5020',0x08020D24:'414a921d',0x08021ED8:'08201649',0x080209CE:'1d2870d1',0x08022652:'0446002c',0x08021742:'5220',0x08021766:'2a20',0x080234D5:'ff9f7d5f80070840',0x080209B2:'9df80410',0x08021B82:'9df80100',0x080209C6:'9df80400',0x08020D16:'14232c22',0x08020A18:'8989081a',0x08020A4A:'89890844',0x08020A6A:'bdf81800',0x08021230:'01494881',0x08020C7A:'0420',0x08020C80:'0220',0x08020C26:'0420',0x08020C2C:'0220',0x08020B64:'f8b5b148',0x08022258:'38b50446',0x08021B96:'5f488078',0x08021C16:'40484278',0x08021AAA:'93480068',0x08022EBC:'fef7e8fd',0x0802276C:'10b50121',0x08020AF8:'00201649',0x08020B18:'02201049',0x08020D02:'fff73dfe',0x0802157A:'00200876',0x08021464:'54480078',0x08021D48:'b0f57a7f',0x08022350:'fef710f9',0x08022F42:'fef761f9',0x0802120A:'00f0e3ff',0x08021214:'fff770f9',0x0802121C:'0846808900eb',0x08021B70:'fff74afb',0x08021B90:'00f026fc',0x08021C20:'00f0defb',0x08021D3A:'fff7d5fc',0x08021D54:'fff712fd'}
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
STOCK_PL13=0xA1                    # stock 0x08 pl[13]; bits 5+6 together make the body demand a 117-byte 0x05 and ask 0x35 instead of 0x28 for a photo
PL13_LONG=0x60                     # these bits: set by the option for 117 bytes (version 58), never by the field for pl[13]
EXT05=(427,451)                    # version>=58, header: low and high byte of (address - APP_END) / 4 of 10 x 6 bytes: what 0x05 slot A (pl[96..98]) and slot B
                                   # (pl[99..101]) have more in the 117-byte form, 21.3, 19.88 and 17.04 mm from the centre, the outermost first; 0 = all zero
ID07_HDR=420                     # version>=18: header +420 lens ID u16, +422 pl[15..18] 4 bytes, +426 2 reserved -> 428 bytes
HDR_VER=58                       # 22: RAM init, name clear, PA1 after wake, Fn during a scan; 23: header +455 = move-finished time (ms);
                                 # 24: time limit on the wait for the body's TXD after message 0x16 (same header layout as 23)
                                 # 25: brake when a new target is already reached, Fn state cleared after wake, completion history keeps
                                 #     the newest 5, record length and lens index checked (same header layout as 23)
                                 # 26: PID sum cleared when it works against the present error (same header layout as 23)
                                 # 27: header +134 = PID derivative gain u16 (0 before that = stock 800)
                                 # 28: slot B formula of the GUI button (64 / exit pupil); 29: 1x first byte up to 32 mm, 0x3B exit pupil x 15.6;
                                 #     the patches of 28 and 29 are those of 27
                                 # 30: header +178 bit 2 = declared as a native E-mount lens (with the native focus procedure), bit 3 = scan at
                                 #     the body's speed off.  With bit 2 clear the program is the same as that of 29
                                 # 31: native: the 0x08 aperture range always covers the Fn lens-select range (hook 0x0802157A)
                                 # 32: native: the same range in every aperture field: 0x08 pl[20], 0x05 and 0x28 as well (hook 0x08021464)
                                 # 33 was withdrawn after a real-device test (dial ending at the lens-select maximum, 0x05 / 0x28 with the lens's own
                                 #     aperture).  Its files are read (same header and hooks) and written back without them
                                 # 34: header +178 bit 4 = native: relative moves count from the present position (off: the program of 32)
                                 # 35: header +178 bit 5 = native: descriptor and position report as the EA9 (hooks 0x08022350, 0x08022F42)
                                 # 36: header +178 bit 6 = native: Moves start with the PID, which runs every 5 ms (hook 0x08021D48)
                                 # 37: header +178 bit 7 = native: focus procedure in C (native_af/naf.c) behind the header, with its own settings block
                                 # 38: same layout; the C code looks again after 0.7, 2, 5 s before the longest wait, and never holds back a search of the body
                                 # 39: same program as 38; the GUI has no switches any more for the options of 30 (scan speed), 34, 35 and 36
                                 # 40: header +179 bit 0 = stop control and steady position of 37 on their own (C code native_af/stop_only.c), for the adapter as well;
                                 #     the option of 35 is back in the GUI.  With both off, and with the focus procedure of 37 on, the program is that of 39
                                 # 41: header +179 bit 1 = optical file in the layout of the EA9 (up to 40: always with the focus procedure of 37, never without it),
                                 #     +31 and +176 its widest and narrowest aperture; bit 2 = declared as an adapter with a full-frame lens on it (the identity
                                 #     fields of the header carry the values).  With the defaults the program is that of 40
                                 # 42: same layout; the C code of the focus procedure treats bodies older than the A7 IV (message 0x01 without IDs up to 0x60,
                                 #     such as the A6300) differently in their searches by contrast.  For the A7 IV, and with the procedure off, nothing changes
                                 # 43: settings block of the procedure longer (+92: what version 32 tells the body, for bodies older than the A7 IV, and its
                                 #     optical files behind those of the procedure); for the A7 IV, and with the procedure off, nothing changes
                                 # 44: same layout; the C code makes the first scan of a half-press cover all of the travel on bodies older than the A7 IV; for the
                                 #     A7 IV, and with the procedure off, nothing changes
                                 # 45: same layout; the C code lets the contrast scan of these bodies go beyond infinity (mirrored); for the A7 IV, and with the
                                 #     procedure off, nothing changes
                                 # 46 to 51: test versions only, not handed out with an editor
                                 # 52: same layout; the C code tells these bodies the right defocus scale and does their scans as asked for, short and evenly;
                                 #     for the A7 IV, and with the procedure off, nothing changes
                                 # 53: same layout; the C code does not take the end of AF-C on these bodies for a failed one-shot AF
                                 # 54: settings block +89 = first wait of AF-C (0.1 s, 0 = 0.7 s), +90 = 1: a photo does not start the waiting anew (both 0 up to 53);
                                 #     the C code tells the A7 IV the same defocus scale as the older bodies.  With the procedure off nothing changes
                                 # 55: same program as 54; the GUI has no switch any more for the option of 35, and the declaration of 41 (full-frame lens) may keep the stock LensType
                                 # 56: header +179 bit 3 = steadier AF for the adapter declarations (needs the stop control of 40; its settings block has grown by the closest distance
                                 #     and the end of the travel per lens).  With it off their program is that of 55.  Native, A7 IV: the travel for AF ends 0.35 mm later than
                                 #     before, because the closest distance counts from the infinity of the lens; older bodies as before
                                 # 57: same layout; the C code of the focus procedure tells the A7 IV the distance from the infinity of the lens as well (before: from the stop), and
                                 #     knows it by message 0x0A too, if the MCU has started anew at power-off.  With the procedure off, and for older bodies, nothing changes
                                 # 58: settings block +144 = defocus scale per lens (before: fixed); header +7 bit 2 = message 0x05 with 117 bytes (before: with the
                                 #     procedure of 37 always, else never), +427 / +451 = place of the three more bytes of its slots A and B per lens (EXT05).
                                 #     With the defaults the program does the same as that of 57
READ_VER=58                      # newest header version that can be read
MIN_VER=17                       # tool files older than this were test builds; they are not read any more
D08_PL=0x20000097; IDX_RAM=0x20000432   # 0x08 RAM template payload (frame 0x20000091); selected lens index
STOCK_ATYPE=0xEF9C; STOCK_PL15=0x01; STOCK_PL22=0x02   # 0x08 pl[34..35] (EXIF LensType), pl[15]/pl[22] = EXIF LensSpec flags (DT / SAM)
D08_HDR=428                      # version>=19: +428 10 x u16 pl[34..35], +448 pl[15], +449 pl[22], +450 flags 0x80|1 pl[14] bit0|2 pl[85] bit6|4 pl[20] from max aperture
SUB09_RAM=0x20000169; SUB05_RAM=0x200001EF   # adapter sub-type carriers: 0x09 pl[0] & 3 (handshake), 0x05 pl[59] & 3 (every frame); stock 1
                                 # header +426 = 0x80|sub-type (0 = stock 1).  0x0A is echoed by the stock code; 0x2B has no handler.
# --- adapter with a full-frame A-mount lens on it (version 41).  The stock fields say LA-EA1 with a DT lens, both APS-C ---
FF_IDS=(0x0003,0x0007)             # 0x07 pl[9..10]: LA-EA3, LA-EA5
FF_FIX=dict(fam07=list(STOCK_FAM07),subtype=1,lib14=True,ap20=True,pl15=0x00,pl22=0x02,pl13=STOCK_PL13)       # what this declaration decides by itself
DT_TYPES=(40,41,42,46,49,50,51,55,56,57,58,62,63,65,68)                 # A-mount LensTypes of APS-C lenses (ExifTool)
def ff_type(focal):
    """full-frame A-mount SAM / SSM lens (ExifTool LensType) for a focal length: 60 Distagon 24/2 ZA SSM, 70 Planar 50/1.4 ZA SSM, 61 85/2.8 SAM, 67 70-200/2.8 G SSM II"""
    return 60 if focal<=35 else 70 if focal<=60 else 61 if focal<=100 else 67
def ff_fault(p):
    """what keeps the identity fields from saying 'adapter with a full-frame lens' (text), or None"""
    if p['lensid'] not in FF_IDS: return 'Lens ID 必須是 0003（LA-EA3）或 0007（LA-EA5）'
    for k,n in (('fam07','特徵碼必須是 1A 3C 9C 79'),('subtype','subtype 必須是 1'),('lib14','0x08 pl[14] bit0 必須勾選'),('ap20','0x08 pl[20] 必須勾選'),('pl15','pl[15] 必須是 00（01 是 APS-C 的 DT 鏡頭）'),('pl22','pl[22] 必須是 02'),('pl13','pl[13] 必須是 A1')):
        if p[k]!=FF_FIX[k]: return n
    for i,t in enumerate(p['atype']):
        if t==STOCK_ATYPE: continue                       # left as it is (button of version 55)
        if t>=0xEF00: return '索引%d 的 A 接環 LensType %d 不是 A 接環鏡頭，請按「依焦距填 A 接環型號」或「填原廠型號」'%(i,t)
        if t in DT_TYPES: return '索引%d 的 A 接環 LensType %d 是 APS-C（DT）鏡頭，不是全片幅'%(i,t)
    return None
DEF05A=[0,0,0,0,0,0]; DEF05B=[0x26,0xe1,0xf6,0xf6,0xf6,0xf5]
DEF28A=[0,0,0,0,0,0]; DEF28B=[0xd1,0xd0,0xd5,0xe8,0xe9,0xef]
SLOT_AT=APP_END+180          # version>=9: 10 lenses x 24 bytes = [05 A][05 B][28 A][28 B] (6 bytes each)
NOM03=[1.0,1.1,1.2,1.4,1.6,1.8,2.0,2.2,2.5,2.8,3.2,3.5,4.0,4.5,5.0,5.6,6.3,7.1,8.0,9.0,10,11,13,14,16,18,20,22]
NOM05=[1.0,1.2,1.4,1.7,2.0,2.4,2.8,3.3,4.0,4.8,5.6,6.7,8.0,9.5,11,13,16,19,22]
STOCK_SEL_F=[8,9,10,11,13,14,16,18,20,22]       # labels only

def nominal(ev): return NOM03 if ev==0.3 else NOM05
# --- focus procedure of version 37 (C code, source in native_af/) ---
NAF_AT=APP_END+456                 # settings block (NAF_CFG bytes) and code, always right behind the header
NAF_CFG=156; NAF_MAGIC=b'PAF7'      # +4 longest wait s, +5 AF-C tolerance (counts of 2.5 um), +6 thrust at the start, +8 thrust while moving, +10 closest distance cm,
                                   # +12 stop control (16 bytes), +28 / +48 / +68 per lens: focal length 0.1 mm, end of the travel (units, 0 = all), aperture value, +88 arrival tolerance of the GUI,
                                   # +89 first wait (0.1 s, 0 = 0.7 s), +90 1 = a photo does not start the waiting anew
                                   # +92 for older bodies: address and length of the optical files of version 32 (0 = the BIN has only those), 0x08 pl[13], [14], [15],
                                   # [22], [85], and per lens the widest aperture (code; BCD on the name plate) and LensType
                                   # +144 per lens: how far the lens moves for one defocus unit of the body, in steps of 2.5 um (UNIT_MM); bodies such as the A6300 get whole 10 um
UNIT_MM=0.0025; UNIT_MIN,UNIT_MAX=4,80
def unit_default(focal):
    """defocus scale of versions 54 to 57 (steps of UNIT_MM): 0.04 mm, 0.03 mm from 35 mm to below 75 mm"""
    return 12 if 35<=focal<75 else 16
def unit_old(u):
    """the same as bodies such as the A6300 get it: whole steps of 0.01 mm, up from two thirds of a step (naf.c: OSC)"""
    return max(1,(3*u+4)//12)
NAF_STOP=bytes((213,163,148,192,64,80,116,42,39,105,235,113,125,62,51,38))      # found on the user's adapter with the motor test files
NAF_IDS=[0x22,0x2E,0x2F]           # position / distance queries and the row index: answered by this code only
NAF_DEF=dict(nafwait=10,naftol=6.0,nafnear=35,nafap=0x08,naffirst=0.7,nafkeep=False)         # nafnear: for the steadier AF of the adapter declarations as well
NAF_FORCE=dict(ea9=True,soft=True,natspeed=True,natnow=False,unit=False,donems=0,tol=1,kd=650,pid=True,scanpwm=5040,dsspeed=True,dsabsorb=True,drivescan=True,rechist=True,posfix=True,optfile=True)
# >>> native_af code (written by native_af/build_blob.py)
NAF_SYM=dict(tick=0x08023978,photo=0x08023D18,favg=0x08026500,fpos=0x08026540,frep=0x08026668,mstall=0x080266D0,mpid=0x080273E0,vdpos=0x08027414,q05=0x08027CCC,q06=0x0802781C,fix3b=0x08027CF8)
NAF_CODE=(
    '__eW0u}G5mGBC3EVjz;TQ632^h`#_MKPjER1|dpA0`UM+PxRbzn7^|4<PuNtAR?H*iLw-EghCq76Gi|e0`)|4L-+(slS2E^pi9&E2qjPOAS1*0oFQ6d5F&&4HXs;aqxIlZllU?)2`h-d03%QEAS9Mbg!n5k()b7k'
    ')cBlHLK_n*H`%iFe}5^z03sA1#Q2mUg!m~SD8FE2Pw*flJioI0@bUor0#L;GoB@bPh)gKI0U`h<F!%ynph6b<h4%T;Pw*fl0Xo$9m;nIs&;<c7B={9z)cBN9e=VH90X4+<lu-dX0PueR@6u23AR@x}m;rN2lK4^}'
    'GP!n25O^55ka-BX(s?qmZ%Wem2nA2@AR@x)y8ut{ASIRfph5sFJ<)AQkofW-11bs7W=hrg@KVzF2qjV*PWE6WszL<WPw*fj040L>vQm)v@*o2$Pw*fjK=6uy03f3Hr~<<HzyeoFlK4^}%DGxf5_kge{|BPEPw*fj'
    'viQPM04)IUf`C>|w)oHhfU*=Qd)T)4&;X+N!g3Y*fbgRDzyeN6lKAo<11cHOPw*fjlK3bfqPaszkoZy{0xA#DM@o|T#83h)3emFo)KIYaU;wSMfU<=`1iy%~qWIJRKuQ=hGWZiPd$A)knL-TNI!coG@*o2$2hcJ~'
    'lK4>|1u6p304x~48AdKkv-n^jlCp|I2hdOOAR?0ZJ0TLein62lU?7wDQ6L2>Pw*fh0nq>~TG0R_fcP#jAxo3^QZNH69=}iUAR_=GT5%&wllby511nGPARs{Sfq(%cfcPjd03(3-v@(GBJ2CjZ7D&?g@KVtD2n9eJ'
    '8cnD|guehFqWGu+ZRbz$AR@B(zybg$h0qX4g?RuifziNu0Pz0>04RU-e6I*d()jRV(D(=ifE!8nKt`}ah`*xvz*27K00aOaP(emF01yBm+6Dk1?gjuL022Tp0096X00sac+&BUVpoReekoYbjg1eLWQ$PSLpwNT('
    'Qy>8&fcP#jAWPHu2sOa?BrzXL8;V;73Dg`*Pw*fj)A$HA()c7Hn;MfVh}lo@AR_`IgZM5W7E81EnlPKP04sm=eXmdOAR>bJE-(^H0V0F=Qy_Ea0V>+i0xEy>Z?Ea+koYJt04svf03(3-C@=x=*Z&Div-r?3o3e{S'
    'l)nHY0V9C;Ix%wR01yBm00aU+00jUb00aOa00sacE$R19pG%-hllY|&Pw*fk$+8$|kU~K4kbs;{miSsA04hPyllUkx04qJvm`juRQ2+%f1JINBQ7{K9G|>tv63`nd5YSKXAS09b4l`S`3n>ZEq4605+p-)hB-o8g'
    'BKiaK-v<lTPw*fk0V0F=4kL+53Mta~2qnY#2qR(88z}(r-hc!t0PqTd11SOUT!lL+QPF!#llY`CPw*fj0W*U5H84ov0Vz7s0q|=7Pw*fkgZK{<qxINRllY+^C@Ngo03lECAR_=GgZQ8lgZQ)}gZQT+qxh&IgZQE%'
    'gZQB$!}!1=04Y|{qxINRllZDI90pL;Pw)U!llU?q0`UC;gZMHallU_r0`Q*#gZMKbllU|s0`TtwgZMNc3*ZMS9?%LY3eW&50q|6X7AZmSQH25UCI17kz3A|d0q`LIPw*fkllTuK04ns+OiGgYrV#%r@6nR@ryvjp'
    '>(vP00q_q0MoW|UrZ61`<JC{_AR_@HgZQ8#-RG0|uOJU9pV*W5upj^`o6(c_u@C?`7{37_mFG|J08^9rG9W_m0s@2hG9Z)qGay3nU;=~qGa!@rG$2Co5CW~|1MvV;03x|5gZQT)3r0ck9)&VV6GjSnNO%JA08#=o'
    '5-WoEmjD6r0s-{VPw)U!miS^IgZQK%miS{JgZQN&miS~KgZQQ(Pw*fjlK3kiu^0yHLIRQaau9>~s}Pp>We|h-tq`*Kd=QfOd?17PxgZJ(gZR22miT5MgZS(qd*>5NllWFJ04sm=cCSzHAS09bpdtV&KlE>}llUtz'
    '2J1ruv-m_HllVjs1xpeNgZQQpgZQT)gZQWrgZQZ+Tjv1300jUbP(emF+&BUV00aOa0e}Dy01yBmwS58zu}hQqp-_|fqA*4310|*L76W1{KlVYdPw)T=13l43R7MjZPw*fpg+e;mr%RLg@-PD{BhaKulK8MNPw*fi'
    '1Mmm~f%u{_6R`m!f%u^^lK8MN6YxL}Pw*fk0Pu@|llU$n6DoqgnM%_52qnY#^de92AR|xofO4bwE+M+{01rU$8iA2Zllby511km4kV%pFQZN830q{P8Ohy6ldbj}b09>5-pe50=96HjnE-F9v@~((WpBR_;Coljj'
    'KlJOa#~8gr|McgsE-4MrH`pI3InW2#0xCAqOGY3@1V))gI7Xl6A}ROLnE0r$ocN&yocN+8yYT}Lz_QY^?ASo+0w4?VAR;0ug7~Ts9?_uo{&0X0u=U)3sJ~D2+;AZ3;BW!(?fnb!0Rm6zOA8C}AS-~fi1?@=tN5+}'
    '%;zsD4$wR)$k7V%0Sd?Gu=U_?1lj@cul@k_fKcS;03iD3ocN(7i1?%+ocN+8i1?)-vgecd4kJ>rR7%tM2s6_72qn`RNAfRHlR|&?cCSzHAR?0ZE-}X|KlX300W+5PS`gc^g7_{m04V|Rwu6%RC?NnU0r0eg4=aE4'
    'UawE^AS09bFCl~YFd+f(iTzaP;#>pq08!Gif%vl}0W(WQ_R&x9AR{+SllY)A04qT7VS<$Sw}3NA2=E68xbX%L1-~^*llUr71SPEi0r2Sjk@&MPPw*fl9V@i>z;XgcK=5LLQ6nSz2=mzoK=GJ>l=!I<0Wrz40x5{U'
    '0V7ZFARvgpg!rg303(F>sS+JYp!mWvp!mcxxbXlF0Ps42k@&PQk@&R`L+Sw|8?tLdv-SE<8A+(WPxSgji$bF7hXT023q~45SGxcz0@{%Hs1hl&3rg9t!}A9tg7~x$g7~#ClK8hU1Mv6*L+}Ixg7~*ERNw^h08{`Y'
    '1ogCJjpqQr00jUb0096X01yBm00aOapnU=e00ICY0E7Sk6Gl()AR?0ZvJ!!@viZ0Y1Ua+ofe!`SviZ6q1TwShf)51UPw*fj03m|-vJwCxPw*fji$bFKz!C@AlK7|+A-Tix0s)B-qWHoR%Sy8NU;u!!fB=|6sJ|FS'
    'AnM?7$4db9fKtNq2O_|-gZQ)ngZQ-|llZqF0`T|(gZQ@~Pw*fk03wt4pb~@lIw1flK=9Imx=NDxvmiVw1<|=m5_kbB0nwBAFAz`gARv(VFhBwDL;NwZ0V9C;FA#wEFhGF#t1_-ilK8VQ9V;5qlK8hUPw*fi6YvKQ'
    '48H**03(6;Jus5^v@nwRwID<40wbgKfK#*e`fsSePxSg@BkJRG%ZH##pi0yD2z8S9@*o2$0Pqch)A$HQ1NA_28+ZUKK=6uzPw*fkllUpYyzu}G7{5>O0Su8ykodC@Pw*fjA1TuKWHHUMK=65ikodF^5%2*47|@dV'
    'pb`KnK=2)ckodSDkodXaLh248vh~P+3fz$Rx)6}~yC6a80wJ;W$bZbg03iV(Pw*fjlK2h-04PB427==nPw*fhkoY+v0xCf8R)UcDFd-tjNAfUIlR^OUQ-S~~0PqNcPw*fj()esK()e(};~Kp201pVzqw5R+04TV>'
    'KtizV+z-I=@_|qAAR@x}a4}Et0SoWpk@&PQk@&R$L+St^0q}_X14jJjk@&MPA1grc(|`aYr1-)zr1+>Zk@&PQ+Xr0Lk@&bUk@&eFL+Sz}n*c}l|8kQ;sJ|0N*s{a(2P1*_xB!9pxiFFVx-gOWy8uJ#03(|KlR~J!'
    '6Gqyy!}A9tf%v*0f%v;Hk@&wbk@&y>L+St^0q{)wKTE{;*aEZoU@)7qn*f7CsJ{b7BkJRG1NDGX+p>Z9zc9k{2P1*_z%VvTllZqFllZqV90mgLe*$~eHA|EDDi8ti{{sLibkGDVsJ{dwQ$umkn*e_+sK0+BDN5V2'
    'c;+lik@&YDllUqCk@&PQ9|zL1z_MG^k@&YT9R^p`k@&PQ0`PwV1Mmj}68ix11}jhMLIOY0k@&hWk@&k1L+Sw|qxFJQ8ao<96S7b6AR-h=qWH`*k@&bUk@&d)L+St^0r2Sh0QG=V!}A9tz_Nk(xB!9pxiFFVx-gOW'
    'y8uJ#03ZSI*ZKhUfK$Ws2P43;f%v)rf%v;HmFEDz00aOa00jUb022Tp01yBm0096X00ICYk@&bUk@&d~L+Sw|qxFJQ8ataB8?wIVvrD|^0V9j&0V9v+k@&MPJS%_nU#<Wnr1-)zr1+>ZC?ll!$TC&tl=!nS9V>tI'
    'QLdEuw=e_n2Ll5ufAmVOl=!p&l=!tUK<Wb^u=U_?zxF_`0r2Sio=da%U@)7qn*f+XsJ|FSAnM?70QG=V!}A9tz_Nt+v;c(owJ?<Uw=e_n_ydIaw=g5-5k@xVPw)W@d*&Q1K=7@AlK7wkV7Zd`r!oO62+@m68+ZXL'
    'hQ9+Ng7~L0qWHi9Pw*fkllUnillUl6!}w%D04fZ>0U-h*gZMcS)A&>o04-tB04O}sllZg}0Vz1qy1SG3rvj7swjuy1LGaOlllU_+04o9T%zywYL(u{&LD&jLPw*fkllZj~!LxF)Zb=DvDY?`51T$?(;~I-X3)xTb'
    'AR`1KgZQ)}5#ZDK1T$z!;~I-X3)oNaAR$TiKS0s=>@wpTgF+eD10#X>v@&5!llZq#llZeR9V_j!2GIrZ2L(|h>p<HF0P)a-Pw*fk03w6<IUr0%0Pt4404mPW<>ycEAR_=G)A(2s!}!1=gZQ)}Pw*fk03w6<DIufv'
    ';8T<MQZQ4wM@t)cJGlYy$@xGU04TV>KtdQO$K41<0r2qr1V#WT!O&0eAR_@HgZM2W10sX?D<S_ZK=34lwdVmL^yL5{^5v5FIWYn&1JMz&0V9I=DKSs*AR+)Gg7`Txg7^+I!uV`K=;Z+;g7_&hPw)T>Pw*fp03(?A'
    'qaw)oWI>4dIWZcsi1?#2$oS+!nE0Tgy72%HK=7o1*!b`=$oTL=;~GfzxB`<x64?Rpcll5D8AGV}yfPh2sQA<Zi1@Xl$oK?9llZVO1MmR@i1@ZL9W77rAR`pN0U`n-JS~Ixv?5c{0V0F=wITu{gZQT+ec)QLNAfUI'
    'lR_KW0r1ZGPw*fk03w6<G$F6&yzu}J5YY!p@aF)(8T|kM00aOa022TpFINQsAE5^T00jUbz|;W%Pw*fjlK3ex04tTy04bBu()esKn@HmtgF=nj()e%zFtHjM04lh@QbMxp&<}&#Pw*fj!uW78lK3z&04sm=imj6P'
    'G%*7!KlXO70W*U5G%*42iTQ8mA1w^gIk}2R0V0F=wIY!Cv;e>dq}5OGAR_=GpyvQ09W8_Sry_s!_^wazAR_=GgZQ%|gZL>SllU<q$0~T)0V0F=I3bhxC?NnUb<u<PGa=&U9WCh4A1wmVJS~6p+^$dXARtfh01OZ#'
    '!1#1Q!1!!IfcQMXfcQDUfcP=N!-fDUK=9sxkoZ0^3$dX1J`vFPcrj;5;u^C1@$v!t0yDt)crlRpJuzWPnnF0gn;K8>AR;us+p+*7g7`f#y72%HUC;<COWBe5urM13P1H~DAS09bC?SHm0V0F=C?OysgZMTfllU_s'
    '04f0Rnt-$Uf&owPAS1*0Q~^)$AS09bDIp5E!}wf5N=n1{U?Bh^gZMHbgZMZhPw*fkllUni04hN6w1R{9rXm0%zv2NhgZMEag6EU?F(CyifA(vx)A)2DJ4vD%ib8+(WUc@rgZMKcgZL;Rqxe!GTjl{X+p+~Kg7`f#'
    't=IwZzxYq^AS09bpfUg}NzhD2k>(#QL(q}<wIGrBwh%(<0U{Ez04mhK0wMt-Pw*fhO!81R(D>*QVH&YQ2iOBD1<;WAr4j=v5YUQ34$uuNPw*fioWB7xf%rW!k@!6^3M-7i03!h-f%v2{Pw*fkgZQN)llY_}!}#bz'
    '04l!G4@#2wupkx(xzrF!)A-~v()b7^(;5y+lR~iBVdn!P#OEI^v(W}illZhS+y}1I0q}<TtLFgl^Z#V$ZxI0i00jUbAfX2U;FAOZ01yBmKMex_-}o5gp7_5|p7_8pp7^*Rp7^<dMd|}3p7^>jp7^`qrS*VSL+TDA'
    'Lh1-2we|XM8bpxzGcl;YPxSg_CF<pM04o6SlYo}^SzyrkSm6gQblG)9K=6!!u=#`$NE<;yK|xROARxypp!iTBt4gr>f?<;Qw;+J{Kp~vJ0W*O3Gcl0(GcmCEh9RK%h#>+iu=#``p!kL%p!kGg!1!2Ep!kAO0h49f'
    's~Z3-xW8LMC@Wvwvl;*^xW8LMC@WdqrRxF+xbXlFxWCBp00_A8C=blPPw)T;Pw)W<Pw*fkM)If})A(rNgZMRpr0Wg<u>1V*4Eq4?!}w_7v-nam-}o59m_j<g8ycIk03#4HPw*fho3fzzQZbzPu)rMf2oEaI03)FI'
    'QZb<TC^5S601rU$|9}DTzxw{>bwvizy72%HjnT0AgaL&@iO^5*ARw^#P+_t{gVAtFk@&Y@koZ6mi5nQd0U>(l8Af>LVMcc6Pw)T;u;-BYD8an(01rU$jDWcD01phmPw-j}Pw+Ahb49@Nf`G92pfW?bUrW&V<O0+9'
    '2sIlTT}XpMb=gnwAR_@FgZL-`03f6I3<HDsJOP9FI01wBG65hUgZMT90h<CV2HC3{2rH)R0s;@+2r3cW-S`B+03y8c0}m*_Pw)c_6GoIpMc9-3{PPIl2s7{62r}*32J1xw10s|A^7BvdAR@x}R582p01t%GPw*fh'
    'koYMf04jg<Q?AhXRKdXbTtTJl3<Hq(HbH~x<9Yxqs_Wx=)W1*g0uE2`0S=-?b=^nuFjK(zU@?&RGBKd|3?p+z0>5?{2J6;#b`XI0JRt_Z!1z>QfcP>YfcP@uCgxB80Pz4&0QCk?0Wz@p0ssR<t>;hhAR@c*01pSy'
    '03)LK3^RiGJTZd!DKR?dlK3exTd~skR56nHHUaAz04un^TS9|E0o{W5DY3lq01rR(D6dcOAS09bI3WNkoX`LwgZMHbgZMZh3`>*vQZNg%3rmyu#31Ui3Q7`q(z&zv)Bu38fB;YMAS1*0Q~`tM00jUb01yBmKMex_'
    '00aOa00sac022Tp0r0x|04RU-{I2}v0PsZq<>#@nkoZ3l0Vx#NkoZ0!11b>MNAfUJ!1!P>Qykl}1S^2}J~4mvwXFd$fcQTVu;qaGJ`s~j-}p@87I~8RS)fnwARu){Lh=xCbwiN&JRy+y3<C=L0r4(I0nq^}QP{fi'
    '2M<EoPw*fmmG}))04+SxxbXlF0MWv;Pw*fmPw)W_h4>BQfK37@1K3sgAmDLDDbi2yASD7Sn7;ush4>5un7@ViJRugbu|g=nF-8C@Pw*fhxW5B44C|u<Pw*fj!1!Ph!1z=#lK3()04qQAU#$QmSuBG1GBKRL1o0FD'
    'g7`KuROJCM&F2Cr1=wdv0qcMP0WgVe%jW<t7{4(_$LA?V)8~`;rXmO`KlVwj0Ww781MvV-lK8U~1Mwgt0W*U5K@pin^wCf7ASD1J0VdV>Q~`zfDv^cwDPe{9H!%V5&-esJ7_o);EMfom<hxHx*m0O~qxFbWgZMT8'
    'gZRt@gZRb-Pw*fik@%o8qq_wxGSNp$lK8VQ9V;!-lK8hUUI!`BLratRQZOsClK8YRlK8bCL+Sz}KT5Lr&>*ArfKZaM!t0;{04lh@QbGhO65IhIC@6vWJs^SjtRl$296K{g$cNa!95dOn!}A9tg7~x$g7~#CElZR5'
    'vmiVwC()DmwlEzABh*juAR{SBllUtzAxN?KU?3PXlCm)P6EFj@BQu&p6VW3`vG`yxu=vm*o3fI!13QyK3EZ&w&@h{_q4;1hPw*fk0V0F=J0TZK1o0LCz_I`$gZQBUgZQE#{`YsjPw*fk6H1(IpJhB7ltLrf03w6<'
    'JRlGv+J;Z?AR_=G!|5R+!|5X;!|5d=!|5j?72p8B+&BUVpoRee_<aHhpnU=e022Tp00jUb00aOa00sac;FAOZyGxux-Plj?AR@X*lK46>SsVlK2Lqb`6GVdeIuHON!}x@75k`vu1MwgufHPZY8?pNugF=|U0WtwG'
    '2r2T>11bgBPw*fkllUkR04Ye&Pw*fk0V2crfN+EOI3NHmNYDWAz5Jv~lK8YRlK8bC1}#JC0wV>#ph}YXDj)$O(y|+}0{a62vGw|IsJ~D2`e7mJ;c-v!ASIRfI55MpmrEOXOSu5>oBRtJmH0LgSwl#_4>17iArX;F'
    '8+b#xkV}*JQXtB?Pw*fjlK3egqPb7-AR_=GgZMchnP>m^n7Y&WfFOuSx*CE)h`)pQI1sewPw*fk*^kWUllW2~f=dGM{|sGuPw*fk04hN6+JGKxllUm%iW`FJ;&7nr;&8t401qV4O!81ZbVVT9s6rmygZMeX2u1+#'
    'iTnXZPw*fk0V3IlgZMolqxINR0rh}V!t)0r$+Cm^v=D>%wIGxDw;%%W_yU9Yw;=!bP`btI#RE_90}iwM{_}%E5Bi1tB-#KfNAfUJ)V~5E0V1423)oNaAS09bI{=VE4bdBINAfRF`x=8n2iQ;WAR_=GgZMchgZMij'
    'yys8wAR~kLJ0Krrvm7Jv0|B?^Pw*fkllVCxI<eYsOh~#Kf<lD903w6<IUrB)AR?0ZIWPb#LebY}Pw*fl03ek3IWSrrG&9n&g!nliB={2$14ffVMbiKw3r0`yAT9vwQUH+q^6-j6LfD||1`dwu?s%x{?s&NCOb^t*'
    '1t9|=ibBELPw*fl;ctH$Lh=uBk3zZGs71Hk68i%2N<$9&4)IDuTSE#VOGBDMtl0qY@B08F0Y-%QIWS@82rIkM03#YkQUC(+AR+-XviNEMqWEY42P^c^Pw*fjg7`Tws^<goGywrKH2Dz_2t=^w0r4~h0Wm)L6hI^z'
    '04%t_WI`iEujiO=3L1jy;&!I%;&uZh#p}fbv-|Y(o<dLXAS1lLlKb@X5g3_gDCYpbfH(mF-;)FY00jUb00ICY022Tp00aOaKtc}y+&BUV;FAOZvq}?q04sj<y{%91AS09bIsr(rgZMh3vG`yBfU<x90Pwp01V$?6'
    'llUnS04V_QpMaD2DIftV5YdzPHxU9U4A|57Q~?@n5*h$1xW7_D3@QWN0WpL4Hxc3IPw*fk)A(Qk04P56jjftV)A(FL(f9}@5*v_0KK6vImiSsAnz57k4kJpj(f9}@)A$H8(;7$eFH)02e)e>&Pw*fkllU$%04sj<'
    'ZLLr6AR_=GgZL>SllY(_lDU)kK_NUU4$+hNrXm9>3fY26)A(#L()b7^(;7tfAYzk3KK4?rPw*fk0V0F=q#}AsllUq@()b7^!}#bTR7E4$bxTk1AR*KE2sOd@WHA8n{rYlCllZeBA1VXUllZhS*asZc0PsZnPw*fk'
    'llY)A04sm=rmbm9llZeRA1i<KpsfJ#Rs5Xg3h^K!3h@9_lK4R(gZQ&03h@C7&gYT%pfVG=0PrgQi{$|DA^!j<_|b;tllY(l04PB4w}4kkk@&C>Nd_a-llZhU1S=oWlX>g8PfOc*)45SgllaCk1MvR>qq$5=)A$G#'
    'Pw*fk)A(dT2^&K45OkqJ2-(y4SOJ6hD<OmUv?9a!z#=K<LQ9kQurON&0P%=`Pw*fjlK8X|11S>GI!l~+e7W0sYq>j1llaCkOSv~o()eT{)A$HAn;J**FjA93VAxOaAS9Idr!ra|0V-$ME=tt+@Iun~2qh95E=;0A'
    'UfBaF2)_X%Pw*fj03iV@g7~Krg7~x&4$vk^vG~w1o3aEe2-&gt&@i(2$|9Sx2s4vH{`QirPw*fnw)xZ&q4l(L04un^TS8DP%)eSB03-nLSNpK_f`1&{miV&*7EJ)~0|Eu>LIOh^viM{`q3eVK04lh@QbOCZP%4J_'
    'voZ+W1MmX_1?xiv0x-4sWI%@avjR`>AR_=GgZL{Upa7}n0VA*H022Tp01yBm00jUb00saca1j9jpnU=ePw*fkllUtk04hH8N32^)k$C_qe)K}D(s=+Xe)K-9llUzm04jd;IjmJmlK93T04jd;Gpwk&llUkhlDU)k'
    'p&}BollY=CW3f(4Pw*fj)A$HA()jEmn;J~=PcoB2e)b%!Pw*fm03(I?D>2pSRWg<MC;<Q{48IUY7)Ai_7yXs^pfUtT04sm=gsheLC@}ylfAoK>)%e&l04u(~TSA)<rTD@!b>ufnlK7!86f4=Xe)jRIPw*fkllY(l'
    '04P56>Z+3Xu>erHlK8M70V*5WElQI3G%$nkKm&sKG%z12e)id_Crgv~x*#tqe)Q9-Pw*fjllZ$3g7~BmllZ(ag7~E{{`beallU|sg75(V0V;#|Gyvk!+UEl+{`XD111o;?Nv!_&O1uCnKJ+%P{`XtI2q}K_QL0by'
    'AS09bpdtV&e)OlRllUtzGel4D08*3qXfSv)TLIa!8w!H>mk@&Zm@sef3j+fy1MvX?KK9hA3r6_o022Tp00sac01yBm00jUb00ICY4NH^wGB61%h`#_MBPbBv3Q7X&LjwvSnu{Yi0s8>+WFP?h0x+`s@$yhZu>14y'
    'a7O?ja7O^Y00aOa+&BUVFtq_91V&HrASD1Gib4R{Fum3Im@yk0n;HY~e*@4n0WvlC6EGM=@aF&kPw*fkaJAF;lpz5s6Gk|{0VA10D8Cs-Ll~MuIKNOD|M%GcB1^OQVlY4f0qcPQo3gO`@$m*G03d@x3fw@k0XqgF'
    'Q$qvs08_L0>H>hW00D5l2KxZ=0`UM;wD{~&t+KJ}g&!8$0Wjw00`UM+wD{^mviR%*v-s*VfU=~ro3f$nfDi!dfB;(nko)uS!0QAM-RA%(+t32>08<1rv-s))fU*E6;L)`B>H^N^00aOa4@=Yd2qjPOAS2WG3=vWq'
    'fEv^I2qDw>1TmoU5<pNxC?b&i^6(f$0QCTHfD*9v`fsSePxSg=AnM?7a7O^Y01yBmPw*fkllZbC60x)SxB_rTZ}2Aoa7O?DaJ5hHASD$})%g4(*7yiDwfMk7n;NtG@$(cbioe$Q2o(eS0U-e+ghIvm{1Ob>BSeEj'
    'sJ{b7o3c;vAR-tVqWHiv7{37^aJ}OigF*w_qe7^^BS!D%14ixV01yBm8cWmo2qjPOAS09bI1pj87fA_tNxPHyF%dDdllV6f0x6uo0WpL4HxN(oAR}0A8E)BS!|50TllV6P11J>HQW^|Nib4?B03w6<Hz1SvHXs7)'
    'LIM*iPwJup0@;K3HV|+}1tNp^HXv|E01yBm022TpKMex_Pw*fkllUnh0V)i?7;Mw{`~YxA2uh&!f>RnhviM*C6Y(eyfU*SJm_n$(7)F2qa7S<OCjk2A00aOaPw*fk03w6<Js^Ylup)!_t|FuO#3G~ksv?8<tRjQ>'
    'J0XMkD<Px!EFpvVFd&2YFCcJ7@U>6yAR-lPlK4DeLmL1q)V~5G0VJ-m6G>NX(f9}z$r}<+xk3%tgX-gPq3h#uWGM&Sra}+U6YGNmNWTX&1?%GgPw*fk2TFtZJV4U;2qju&m}l_4lK3_-4=bF%0W*U5HZbky01yBm'
    '?@0mxPw*fk03w6<IU$4iH6ereF(IS)G9jb*C?TWxQXz0h2(|zB?f*~kAR_=GgZK_3gZMrngZMom0V0F=qap~s5VimJL;g6ku=;@W!|@*k4lLEb5j(^25d)Y&*gyv&03!hV0P(T$0AEk)LjzChkuW5`L+}9u$O{2F'
    '@zDe8#1H{6KoI^ou=U_?sJ~D2;9wx?;BXMVPxRnm`{w`vE$R3}Pw*fk)A*br!}ts#)A*DzXDbWX6d?d0|Mxup03`qdPw*fk!|6c<z3BLZ043k}sDN+q7zQjx1t)L-1R*jo|MwF9xcFiaiL%20Pw)l_0U!Z6v-|h+'
    '3Ht!@h(ZGK09+c|0`UM)1Te7p>Jo{v;kmr{>N1<M8vz6R22}z!8!j9~+0hy!AObA{ko)uSLGs#TmHYGc!sopB?BXB#j{dXjjvw9H0Wj6)0`UM+y!h%8viR)6u=wgCANq{^iL#Qiqw9<l1M7nWQUH_t^7F&%0Ta;Y'
    '00aOa8B3G+@-PD{1<@Ewv-n^DfU*cUa7Rz@AS09bvLX_(v-!FLa7UB)D=-mC7&9{X6EF@+i?Oo!U;r{Rl`DX<58aqTsJ|FSviM*yo3aQn2s@ZUsJ|FSa7VKEU;u!!^5>Qy@aF)(0096X00aOa+&BUV__YT{PxRb&'
    '03@Xu1?$yyZ4f9%|MwdIxI&D-Y#c5|v_kURPw*fkllY)AE4c<rviM*yo3f)q0o|Yg_`S0DU;u!!fB^aD00aOaE$R4A%1V;>xG<9Vxe!C@0VA{ZfK^DpqxSuElK8qXlK8tIL+Sz}v-N;kNWY`@{duhrPwJ@&O+~0i'
    'Pw*fsxWC9oO+~6ksK3fa|My7#yZFFz$LpX0|MznLv`drtv@qVX1Mmj}1}g+cAJI)kw7&o)0VSLGvH}M12nndWwDp32GTpiH01p+=wCh0+h(?M=65Ijt3Ijt$xW7Y2$14@xqe7^^BS!E$(BMr)tiJ#y0VUq&04?m$'
    'q45d=Qbnl0QbrQ-C=Y=0yMO^8Z}2ArPw*fj1M%<#qWHKn0VAULx<Z2ZvN8om|M!6X14g;=01p+=Pw*fj0P!3OlK8SB04fx}0!9ELB1E$5K@ZHo0VMz>p+d~Rq469Dr12aGPw*fj03hG^2*QH+u>zv_z5=rO%mQFV'
    '7{8+UyaE6%0PvoGPw*fj3OSPavLaDMsJ~H01MwFO04jUXYBOO)1KXKGsJ|ITj7D-xv-n^z1n~$0o3ffhsJ|LUBI@FDyzv_kqVXI8Pw*fiX59cIq4>r!Pw*foPxcu@xB0vhr})sqj76vT(lQ*{r11^|nL-%a0r3t4'
    'R3M}43<E<$U>d;j{s8bOsK4+a6ezgA6d<$v@bkzksK3Y~C@Z+XC?lu%zA`N8>~jGjPw*fh0`-7mfcUTy03m?*uM&~~N=XCtfMd|In*hS|2O@#^xBvhxf%v%~+Oos*2P1*_x*!Jd@CJeSyD$vD0wV?^9z#GQf%vpw'
    'f%vyDz3BLlr19_rlR~J!6Gj0b9V>tLJ+D3I10$6C^Yeh`%<&upo3f$!#xejal+ZIsu=vmbfU*N9j@SS%jM1U^z%q&F0r3g~LPZ1Hx$yuG2)~d<C`beGi~_LuU;sizfU*SKpz$06LPe;*LPk&UAS3`Fr1-`Hx$yuG'
    'BGI(@yaF6gxI!J!2^s(?xW7q43@I1f5gNepngEO_sK1OL6et1l4gpW_R0p`f6d-v+k^AuR$SJ75$RQ{xxW6bNr1-uPPw*fi04uD&03awJq4>xGK=S7>q4>}uq4?4Q1KSicPw@XSV&@zq`sV<@00jUb8T|kM00aOa'
    '00sac7fO=&QXm6Hg1Ht-5_kge{{ULKPw*fjlK3eQF|iVCni>EqxW7_D1}Yfc4oV#%g7~u#1NDGW*s{U%2O)y^v;czmwGaRyg7~)(g7~%&Pw*fj1t8Oh0V9I=Juq-b00aOa022Tp00jUb2(|zB$NxyNPw*fk03w6<'
    'Fd&2YFCYOTqxdW#2)zIRFtvF}c}$e}zc7^ez#y^sU;t0>AR*hbk@%oe(z1ZE04+f9tANq?*aC1$l=!$1l=!(YLFxk`lK8qXlK8tolK8hE2^d4_1S10Qe*#bNAS6h?12F(4!x{qX!U9OY12d%fz*6rjPw)W+PwJro'
    'PwJxsg!n5_eBBBqvitS&Rw}5!Rw5iFg!r){YD2X7yh2tbvitS&rSd&RtU?0u2m%t&04TV>12Dwvpa1|UxW7O`9w-RhU>$)%r11p+*uSA2gF>jkqaOkB4gf|;vG`yR2PlcMPTd?ifkLRi0Y*>oAS6KY=P;!B(gOb='
    'g!r%m4m(fq005-;&=Q3BuL7j_#sUS^!|@0JC@84EC?J5c5-YgB5+f2j8?uW+r1*X@sJ{zFr1;1J3Pb_*fM5glfMcZid?A1UD@vOH#Io74!1D(n!}A9tg7~;Vg7~=rg7~@+g7~{IlK8YR1Mu(zL+}Cvg7~yBKqG?q'
    'w=gih7$Sz}2qCiPL+Sz}l=!$Hl=!(&qxFDOLh1z~8bkszk`M<nf<maj0!AY0;&P$*d?A$hx*(MJyFfzf1R|Rn0yCQs0Xu_2sJ{b7BkJRGq4<C?2|I&AsJ{b7BkJRGq4<6=1xvyBj4=Ttf%q#i#peLO00aOa00jUb'
    'pN0Vd5VamlllZqFllZp~NwNSb0`PwVDcYm;Ky#D$DgXfR{{s-S5G$y^5F=AVC@T=%5=)c#xB!#*xj;bb1R$U&8r+lkx&V{-yD&iN10$d-65IeOyT1xcllUqy0VCV8T0<x*1Ka^15WN8--RA>KC?bRSw;=ZC03h|}'
    '00jUb00ICYPw*fk3`!YjkwOr)0@2g>lo1)Zz331?2um185Gg3X5Fr2{|MxKZ0qcPS7(@yqSwpb<@$eA6P(emF)gb~1aJ5BCPw*fl)A$HgB4|TPnnD86)cBM!8@avca6mvy7)L-#l=vwClK4^}0`UI^im?JH9KQe~'
    'g!m~iPw*fk03uyvgZL^SPw*fkllUnx0V`M01>gcG3DE%~g!m~irDRX=AR`!T0x*COaJ@*oe=A4XW^Aq-w)OgNLenTA|M&R$C?Nz!JRtw~^Z6ti04%t_WI`7#1KmURm?NG-Fxg}w03iSO<@rzWAR_@H0x*COgZL>R'
    '03sM<gZL^Son+4EqipLMv-SFaywjy*WFas{|M$-MBW$4Sg8%?1xW7O`FDuNy6eBPrgF+D6l=vzz0W;gO1uKO3Dlntjg!n075Fr2{|M#@{2rvK<tmlOIDqxrA01yBmP(emF`2+$800aOa2(?e}AR`t^8EBD00@2g>'
    'lp#{N6H2o9&@h{_1NDGon*f`#qWI1*2)&c|DIftV2hkX83rhg?fKY(4qxjAM^5+mC03iSOf%yV3fDo|t`fsSePxSg=AnM?7>gNEzP(emF00sacE$Q)3zDvJIv-s3ds<M;#09{Y;AR`n;9%zO_?Xp1dse@U03Auy#'
    'DG;|wk@!(C2rB^cpM&4{$fBC~#4rFW0PvWDYaRkC0P>WBPw*fn03(+8paQK*b8!GDK=6Wsn)t*p()b9K0xM7O08<pdPw@XZPw)W<0xiS%JOotHmiQ|%0V^5Nw)lK8w)uQPhWIN{s`%6}olCa(ejyrx5F!8fANeBz'
    'gF@B61S0|?Pw@XZPw)W<iulAZPw*fkllU(nszL+N)A$r2qC!*903rb)gZM8{!}t_IgZQo@gZQl?8is@Ts}iI5&LYG3{E`DLPw*fn0PvrHxbXoGw)ns@K=7%604o6SrhtJ<m`8^AFn}l_03iSOYxw{uK=6owhWIc5'
    'm*4>{#?iR(0S^(;|M&X(vG`yx0PzR}o3fljsJ|RWB<kdJqq3&>$}+0>)G)E<K=S7^rufP-|Mxuk04Tw~pz#O<qq3^_)G$x*|2U!NllZMN04uoAPw*fs+xQ$Ysp|s+F)LBo5FyL>9FYJZ|M#T$5FrOf86f}npZLe?'
    '1R6dX11$*q2KEU13i?3sw}80u0S`d%wt(CC+%f<wK=Z|b+xYw<sp|p)V=5!vpexJx{E`6khJf4n-~xw2K=XruI2z0N;BpcHWFfNq@$m^7PxMG|vitDzkwVzNQ5;(uPw*fjBkJRG!uZ@W2s0ZIqWHivPw*fl)cD*o'
    'petnEIZK#F#P}eQ0kFO3@Q=9h0S^b!w)n;}BeAylz#<B{rue`zPw*fk03xIK#v)JfASO@rfOEF^z;dSetTH<R#`xSa5Fr2{|MxcdsrCAE#`pj;#`qjDBumEl7%?PE#`xd@#`utt#`qwS#`ye_#`uge055;^ZLbg^'
    'I7a{X8~DKM1P}=O0Prv<Klfs<0W1XEmiVYL04qQATdxvJm`6|WAR+)Gg7~g7g7~a5g7~X4g7`2ng7_~mqV>>HH{r|p;Bo*Uedh{D3QL$rnCAe$00sacP(emF00aOa01yBm022TpEg=F3@!0?WpN0VdQ0)KzQ6>Ti'
    'xbgo#6VU-I5!|}<pnneBPw*fjlK3z%04qJw()f%q5IdhjDB2h=!s%mqE!|J>AR^NE7%}@A04un^TS7o9PTj)z7;(b*Adye-AS;{rFfafsK=8nTxbXoG0nh;~Pu;rlAP+>`m`j*PPw*fk0V0F=Fd#|i7%v9h()f@u'
    'sp|s+v-Ns^(b-S%AR_@HgZMBY!}$D?j7ykD0xeJQAR`OWv-rjW04P87dao!U|Mv{|04RU-DX((pllZ7204jg<Zm$C^v-rpY2GFzkz%nN*jK3%$WFhJ2@FC~t()b`TN%lZOsp|s+lR~W7SLXmO1>G1U3hRmrb3>X%'
    'vfTkK9?%0V7|~DgAS09bu|ib2v-rM3gt4>vyfVk@0~ZMU2lwAM2-{EaAS09btTIEn2J1!xqe2AQWJmz}2=GVXJ|s`@AR_@Hw(CR>gZQi>1o{H?4&8(Jt|D7YB}AA<w(DgNzxL3sPw*fk03w6<t|H0illZP804na$'
    ')A#@*sp|p)vi16Z71O30v-!><Pf5f00FwsmMg|7!)^-BxW&*PH`fsSePxSg?ibA-*3Pz*&&LS-%1N#K<Pw*fk0P?Fqv-!?47(@vB0PsLUKuhG}JWH5I87@Efm9Dz=pnneB0xf^^+OC`Uu`&QFKlIhEit6ffqwDH('
    'P%D4;&aO}JAS09bF(3jeKlaD20WyR5F(3dUl0}2~Fd)PDAd$cJajq;%lK8|h!|?_K+p>cA#4u;(n)t*J()b8<0x3`M08$jcPw@XZPw)W<0xiP$JTxBBmiQ|n0V*2N7)B5w{`aW<w)uQPw)lK8hWIN{s`%6}7)!SJ'
    'ejyrxu<HaLtG@&z0wYiG|2R+Z0SJot#4u0rASRahFEFb@1JTy_6fvVh9MAwG#_30QGlmOGhWIZ~#`qLL#`qX90xf^^A+9&)Eg=F3Q0)Kz;QaspQ6>Ti00sac022Tp@!0?W*7zJT`x-GTfA$Qn5Fy6+9B}|3{`X$~'
    '5Fvs_86f`mS^moF1Qe?400{#v2>S{72>S%|LeZA^D=`2oKG3%LfH43o%IgCZ48Ig203rzc1oWgD*7%Ge5IT}YmiRCrxWC5fW2dUQ04xgKGrPL+pARG4*7%SyLGo~N`x=u%9NCvkm`6|WAR_@HgZMBY!}$DiPw*fn'
    'w)n&{bFsShpnnV6j!T$Fw)n&X#`qv{C?Wp$m;L}KfAqAiPw*fj()buLs_O#-04un^TS7o9AKk+E7@@-WAaPIdASRahFfcp211$v6miQ|%04sm=nXMo!fA>VLx$yuGfA^BD7$XGhgaiZo3G<vnfA=`9h~?7wATdey'
    'KtlT(lS16tZ%dd*Pw*fj03(9<FEE1mFfh^OYD<_$x$zkfKlgI2pe*g(miRF+0xRj*0W)PvhWIfs03*iuj3I{jFfhjWAaOhAPw*fk03n7#gZQozgZQfwgZMBIgZM8H4bfUjk@!&%2q_5IJ-Lw{vGv-21JYJWk@&<A'
    'QMpg>AR_=GgZQc<T5(cK0kFO3@J|>=Pw)Uy!T3B>llZI>Ik}VgJrDpXQPA6uvg?x%P0>&AAS2z6tpHE(ASRahpfUg}O3`q604PV%3L*aYbNvb-1V$Mk{`YSEmiVe7D;tWrgX-gQqU+;wvh~Ps3f%xJ)V~5E0V0O@'
    'sv<T@()b7^#`yRmPw*fjlK843BC`T26u%%E02=`7fB*=;V;cbVAaIyM6WS|FPw*fi)A$HA(fIfhTN)@yi$Vz4Crd%{urL8C2)`IcK;{(zv*%CnAR_=GgZQc<Pw*fl9ZP3<)A$Hw053h!0V88^rC<~x#OVlTr*Sw&'
    '{`VaH7)i@}C>mrX6Z-}88xdn+10w(^BXLW6)W1*g|1tq004TV>Ktd2Ru<Jt)#OVVf2HgvLCvj6lZ}1ZUSVITq083-%Eg=F3pN0Vd00aOa00sac=@tSA01yBme>edEQ0)Kz+&BUVqi9<j04un^TS5mb9^Fsy00^aE'
    'W@3c+27n47Kt}%e*Zh?D1dzG$0uKj9rRx9%RoDt486f`m%lzVKRYOHZFx;j~m`4L6BXK5TPw*flPWE6UWomUBokDThpG%lWPw*fno=X5Fb#W9SgZRWyC`SJGt^5=r1V$(z{`aW-BpLuLxW8mV7c4*bNvu2}C`SJG'
    'o%{kYfDi&BFl2`KDKI_cx$y!I(9w=bI2ucPk9$x<AnM?7ctaE?u>1G$8T$hRKr@{}z}*Xbg!lx2Q$ug?698C4gG-o4w&#ILQ+tK#<#D0w<#7-*vFk$*8Qr<@1P`gu04*bF)W1*g|1kj}nL^=U1<=!bWFQm!0P`CW'
    'V_{G5AR_=E8DSW46MIWT)#thK1`m(X10y4G6MSSM6Z-=5rt8xKBVvW;BY6fZKlbda-{=$Y2LM0-Q2=}Zy8zGt4gm@w03iPNH~dfVASDDw3LzOF{`WBa)#(B<TS*%m0{a8}BN|gfh<i_aBkJRGLqilGv-|M#0w56k'
    '2Q!>SKlj3`i+)l}?qOrG0V6AM3wu&RT0?K}697;{BSrzRz3A{y7)Q%}C~;FmZ}1ZUSVQyYMM>jnihg7u^BNNS0P?fz5+DEcpQ{2RBXQzr%YEiy@8%F803iPN?fVcR1V$(z{`ctnPw*fi(dhy*AQ~GRQ$tWgG)h!{'
    '5`G}+;Ba6=0_&g>lR^gF%V|dPs1oxUlR|&?cdIH(m`6|WAR_}J8gU+C|MzaYBWfp4rt1R;JA7m!6Z-=5xa-po|MX(36d?d0{`a=~6d?pgC?Nj#vHK(%04)1_xW8mVv+INp1l&RLZ*!PMfA&nPC?NnK{`a8!Pw*fj'
    'd3=*-8ybV^<8-9!<8-m>L=Sb_1|t)37GnSRH@j15dqYUSKQo&VQ(*x$jo{;HVrlallS2RYDXRlZm`4R8BXK5T|Mw!hEg=F300sac+&BUVQ6>TiLQNxTDtu%i^BNNS0rIo!(hvXi533X*03iPNWBa0M<7g>;fErjs'
    '2PmUx72IllV`)=Es(erIWB^FNKQj{h0P>p=(h!qEsJ|0NPw*fiV=LId14c_>cjucL04un^TS7}i+Yy@qll$=VCM&qVCL>cTVri(qQzP2vBWm*+v-Os5|Mb?XWFY_`{`V^Tqi7yV8yZr4gX-gPq3h#uvg<()zxHIV'
    'O!81Nl|n!EU#?H^AR+)O6KNDo)W1*g|1kj}nL^QE7trH-WF-^(1@q;88xd<mTM<)XlX(a$oWB7xlW|Y*AR+-JlK2L|C?{n_|Mq9E5n)g8AR`1K!|4VF8gZk2OGE4B+&BUVPw*fk2}&7gkwOd6T6tQzllU+oLb;Rp'
    'FCYRc1kkhisxk|?0!tW2a7O^YP(emFeHQ`<E$R3}qf68H2t}hym`6|WAS0qm8EBD0K=28H)A-mB!}!=hVH!a8xG>ZBltGjDG9ZCM4n`=y21b7@l)nHa0VTuu5MhJ(GEe|20PyjEe=I=q?tr24?jeCfjK2UQ0V7ZF'
    'ASCwyg!nTs{`XA$040?8DKG&mK=9pwAZ)7u1Mwgu0W}FN!}#0)r|Sj>@6nX_GcY5u)cE``)cD*Wn;K8>AR>NA!uS9&k@!+D06Q4J0V9I=EijSzQZNJX{{eHkcT1D_#sE;UlK3nE04M<Pw19&6ED?kF#t?(}%n)%('
    'lKAo<Pw*fk11i(_{BR`DllUwk+iU_V0PwMZyF!5Sr+@(}0?-UIyFvxpPw*fk0V0F=EFj-xPw*fkllUwk0V+W7qk!6M3_7|(1>FK7gZL~U-(>#x>H1IbAR}5$llY(_04hN6wSbfOD==3`D@2p{Xb@9NfcSe5fcSI}'
    'gZSqVgZSVO0r7YQllZg{llZk@LFxt}vFk)1PwGSx3DVKB5(<O(v=D>%wIGA|wh)8(w;%!|!*oSS03#Si5%>Ws0W$*e08$4lg7_B#_R&x9AS09bs4@U6V9_~Cllby511mxDS^-?p{`X?~2t+nX!?M8h2Oxp?Brt*a'
    'B>?{S|N8*-f>0VT!?J<+CNRMB2Ov-IAR~eJCjgW9D=;fWllYJ@1M5Qr2P-_?1TzdGv-|S%KP#xeKO@_+f%qyg03(6;D=@w2_=5l=73cT}{`U;}ALo+zEfD}IKlDwng7_@~93q4G#~?=M0V+TAVXwPFfA?Om3_H6*'
    'fA?CiPw*fk0wPl90xEy>WUtz63^KYxzxH3R0U}rDLGoGvrRNAnqvru5$L9dQ01yBm2@(PbP(emF00aOa00sac0096X+&BUV00ICYpnU=e2k`<3PwJ=$xb@tBsJ~D2+;}MJ=y*Uz{`czoNK3}D!1D(rgZRi`Kt_Z3'
    '$w2=1CHVj-0Pul;LkI))`a`q(@biExcHCP+S{$gqPw@XU+p^#I?110+?2y~Ci1^Dex%glJfU>al+<&OQPxRby{`bE6G)lv=i1^Sj!1D(n03(R_(Ex(@Brp&og7_scx%gl(o3aD-fMc5g*|Nv;2Pebx2P1;`CJ=)7'
    'CoqWk>TrViU0{OvUO<@m%P`xrg7{!CnfO*PletguAS09bD<B2yLISe*L@<*0L?DRxv>+P_i1@WIi1@Z3i1@cKPw*fj6ibr$rVv?hlK7_}ns5g?4Jw<z5J^%P03y<P8gWnXAR@B(q!6O`rVx_&D<Bm_mH3b#gZL^S'
    '03w6<D<B}}Z}5Kuis%0$iRS>n0096X00aOa00ICYpnU=eE$R196-H0+AR+;fm_~j`6KI1%4@MHvGA$6%drOn}L=YV*3(=DJED-=HK+pgog7_>EFeOzY9d?8GMj%h{AR!BAgF-;?#DJ0bpt5jGyYT=IK=9^({`bQA'
    'ZA-KG)F71jQb3dV#E_BrDKG&mf<~6I<g#D-iTNhc2y6l{gAf2LK=7}C0WKui11lojPw*fkllZ7I04qT7rhr~cllby511k)_(jkH&BSswHlK3q_04&1Lg7_^F93q4GL?8hogZM=tx##}(8Twd8{`b82)8|%2!19TJ'
    '1Mv_7Qbnr2sv&|QQ$|nlAR@B(zygx_u)?G301LeF01qwDMoSua11c%eKuVJMHUJ<f1<;cCHXslx5z(7@d$~{WARw^$&?2kr0s~@3T0>ye0V9C;uQDJbG)jW_HZV`{AS1K+(!!JZumY>=3<5$!04mtO4C??3qxjOY'
    'E=!a6@-PD{OVIxJllTHglSKpD(?wcFsJ~K10`-DYBTE`G(6Y(0!t)0r*mr~YARvSIF#v=3G9X!ZJh8d)0uM3Jsqq8?R6<liqyPXSoOgrxJs^YlJ|KhmKOlqnKp=zoK_G+pLLh_qLm*G^AR~kLs2~$e0hmKZDn>a*'
    'q(%d<z3A{yU`GNWf9KL6Ugv@#d*_h&uQC8DozV~@oab-wCjztQOh(Y>P(emF00ICY00aOa00sac0096X022Tp;UfYFl=xCG04qT7%7BshEs(kK00|hsPw)W=Pw*fkllUnh0V+W7zknEQPw*fkllVO#Lb2SBqxH~J'
    'v-s37o3gX(ln(^Zj7zil)Ig-NqyV|`01p80v4Dw7llW3F1MvR>04o6StbimM04xCW!hk^V|9~P!0{a96wDtOLsJ~D2`eY>P<aB;X1oePZ!}A9t<g(0nf%qUW0QG=V#InQl2P1*_F+hR%GB9*Yv-n^zo3fh#B|EwC'
    '01phmZ}5Et0wjY%%)bC50V5?S%)bC20U!VYK<dK)MCt$o+p<e{x$yuGZO~8fAS2WG05JzEYupDjXWIcPXV3!h1Oi}7Pw*flns;yTe+&R3l=w3+5Jmwqi?NdcfdB*XAR__sAR*W@;4xchNoZRde=DfJe<Nc>xW8jY'
    '+p+-h08j@ifcQN!;?Yh_Pw*fiPw-U?k@%=E04qQADzE4qKqx=<Ca(qY09BFrsxXE46f&{+t}v1KuHc3E72+ETh4>aS!?GiGh4>l5k@%<}0XovMf%vE(03(`08QcX%*ym610SP(h{`Z>r03iMMJ^wrB03j>j03$Qt'
    'N=5)ATIUo-Sm#Pco96@~ndbr`m*-s^1@Ry*p7^Se1Mwg(TL1&`AR~_Ws*tnzu;8QkuHY+1(dSA=Pw*fk)A#@pQ9}{&2oKuZ04dYkM=8_XPw*TJ!SP4~4EqD~Pw-?6v-|w>-}qp_ocI91yzv7M3q%^x-}qF(-1tP}'
    'zVQGL6VOlaATHeaNW<Rv5aAB{4E#^@`cAz2{`?H_0SseB1KnXo3r4uVV@6a%oI<F-97X}>Pw@XTzUKhH00sac00aOa00ICY022Tp01yBmaI{bGAS4G(CTOlg1<{oFph5sF6u$x^X(9tmq(*SOU`GJIP(emF;UfYF'
    'pz%5b0V{B|B-l^zAS5D7B50aI9?_KepfYQ_A4=72#j!dlviM*i7113_5HirR!t)0r*l`+i0U`h+138gGA=m-&08s(;fKl4A!}A9t3UEtsaJ>^wnnH!Yl=v$E0{Z|^03g6zh`+$Hm{kEYv-R|U@X_DrIw<SV2uqas'
    'H6R*s*yjTA08jw+fKUN40C)pL)8_!cP(emF+&BUV01yBm2@n7v3l$a@7$6}A1`G@m5()|w6doQjG6xn30T>t=U>X6#3dF9)0muOX1pp2J00RI3000000000000RR60000O000000000800000000000000001N;C'
    'a1j9jKn()`AfX2US^!D`(f|Me'
    )
PST_SYM=dict(tick=0x08023908,favg=0x08024308,fpos=0x08024360,frep=0x08024484,mstall=0x080246E4,mpid=0x08024C48,start=0x08024504,near_=0x08024664)
PST_CODE=(
    '__a^)AS0DZ8EBD04bYTH03bv71PhBo`_Yn1)A$G#Pw*fknP-`18eon~Pw*fi)A$G_h;I`b6Du;=v-N*}DZc<C6e0^}f%qseD8GtkPw*fiJioL1^78`w0|JU?fl7i&D8B(C03b5>0!xZQ5c-7h`O#1CAS3}hVsB9Z'
    '0r4Oq0WzWZd;lSDe<_^50Wl$G0XqWle**B*Pw*fkT4!@glK4_E11nGPAR|H1Y)R4h2o>37lK4_EZAb$v1bGC}p$7uhYfBq=Be_rTAR_=GgZMEZVh4NGWJ<F5VlbPsSsp(roxcVlOG5+k08>x&+;f<}v-spPlK3(p'
    'n7^B{2`Y%c03r-BF!&M>!LbS*ogS(}3EEgqmH6^d11$v5QcackQBVjiQ`rC_6-Ei*Sa|>;0I?ZmPw*fkS#i1N3Pue^Pw*fo1n>a_hxjcZMoO~yU|_bgo<c{^o3a2cI?w?nhxjf~qWEAi04xl@1S0_>OG5+ofKxz9'
    '+_J;-2P1;`CP0GtCooU&AS09bEij9*HA|EDQZQ?|I8C+q&_IhGq_Uhs2HR7A0xJT)DkFvX#V}KM19_VV8PzRI8+fy^Pw*fk03w6<E+86Z_`MTG0V1jAqWEAiLGsXZLGttx04x~46Gq1804?><yys8wAS9IdE-(Nq'
    '=+GNYmH1L10`UI>04m|pmH1I01uEUqB5x-u+S!!&Eg*#WE-(Np)X)}4u=vmrwfJBliL#QikwVMawfJBllCq%q)F6cTDlj8u0Pu$SwfJB#o3fh#<7B(%P*YSfd?5fJ01yBm+6Dk1?gjuL00aOa+&BUV022Tp0096X'
    '00ICY00sacPw*fjaJ3U}0V^CvIKKfTp+YFXAx1<Pqe4_~IKNmLBpLuB0U#q91Mq(XTL1&`AR~A)0Wh10h(a1f^VuUyv-n~#03e&P1}0Jg0qcPQvitGzgF*`2K(PTk1|m~K1MvV;v-s))fU*DqaJ>fm0P+Iy093U2'
    '>{6|=vFn8&7TN(Y=H~+O08+I0>O!*k>;kj+>N0?`q_Uf`q3eJU0PBDNTL6&z^YFmy1Q6Zl04Uqg0`UM-1T(Yv>H>hW04U(mwD{@*&gTHX00aOa__cgXPw*fjv-s3N03(9<DlmCV8F|hJq_Pmy19%-P4bcO6T?Y!$'
    'u=oKmqxFDOwCke}0>4vZ0V9I=Dlkv*ARv(VEij9*Y)Z2DU@)7q1UsWb3furAfcPpfviM*?WJ{#70X(9zqxjSyO9w#llz>n0AR_=GgZM5WllUqi04f0Ri-25fT}smU2vw8#C?EkUK=6csnrlz+AR`!U04M<Pgn-*^'
    'PWE3R>l%wfjK2UQ0V7dKk@!+zPw*fo11|Y&e9?Y+04s9Q06rMM0VW42-}ofK2Hm{)U~s>(0Y9<phYu3locL03121XNR~i5>xW9iw7%yYo2P|RTy!c>nzp?>8wCjftTG|`20V4n|7{3Zep&9@yVbD+TASSbHoI+gC'
    '04Z9~km>;sSJeP0xW7O`f$HINqwC>w0P8>iu<Jt)OWT(CFE9uzI@wR~ARv(VFfbG=JJ?U~AR`%NoMhc)llU+&KPv>-Swl#_KQRL9p%hQ>AR{40++<JiAR_@HS!09vDj=iv&{M(lj{&3j)DZZ+qyTg06d?d0|M$fH'
    'f*g_%b>{;{f#(1&jnKYqv_j(09!7}g049d#03)a80W;gO0V{_1FEGT=z2^h#g9F<TfcP*lz2{HxAR_=EgZM81Kp=zoFaWgY00sac+&BUV00aOa01yBmIJFx~v-s3NqxArDq_UIvQZNH6Pw*fk9KQe}T5*&3Dj*WG'
    'Tx+BN6d?d0|M!0W0woVi4@!hWtiLQq1S9|<gZRWigZRZzgZRb}Rd<wkv-s8^lCq=t*dR~v08;}Z!}vTDgZNS;IK3nR+~)wl00sac00ICYE$R3}Pw*fl21aLj4Mu;v0VBle2oYm(pkNdsr*Sw&|My7#vq{T(WF-^('
    '1@jvbFdAcF10w(^BXLW5)W1*g|1tq004TV>Ktd2Ru<Jt)#OVVf2;B>MCvj6lZ}1ZUSVN^tm`4HNq)V7b03b5pqi7o%04un^TS5mb9NhpXpkQHQr*R4)I7a{X6aJL=1c12l0uO;krt1I(J=h8%86f}n2maz{Rzto*'
    '72K0cm`4L6BXK2SPw*flPWE6UW@@e*o<dpKj7ykDPw*fk03up(0U*8T_=C9d0uSragh{FE005Er3cyQxP(vW<;BXB40Ps)n6b!KY{O}n20|P)ao<i5%3wkGUQ$ug?698C4cuSZ^&gXVYQ+kH#=5e9x=5Y`+vFk$*'
    '8Qr+?1P{T`04^hG)W1*g|1kj}nL^=U1<=!aWFQm!0P`CWV_{G5AR_=E8DSW46M9QS)#teJ1`nsv10y4G6MJML6Z-=5rR&oJBVwKBBY6fZKlXI5-{=$Y2LL?)P5^iSya31m1_25o03iSOi~UdVASMJx3LzOF|M!Ib'
    '*69K=P)Qpb0{a8}BN|gfh<Z<YBkJRGLqilGv-|M#0w56k2Q!>SKle(ni+x8-^<hh~0V6YU3wlyQT0?K}697;{phr9B%X~0#Q$ug?698C4_UAlF<7tY0WFYGr68ix1v+EKc|MV)a0wW`F;%Li!<zX7<5Fr2{|Mx`w'
    '5FrFcC?Nm$KmAYeAR*D|0x}>P8yizYP(v$9RDBYCAnM?7U_%1ypc0cp2HnePM)If<>l%|nfA#{eBukh_Pw*fk10ou69b)<BBWfN`rRxI-J9}gz6Z-=5xa-po|Mc#z6d?d0|Mw346d?pgC?Nm$3H>A*04)1^xW8mV'
    'v+INp1l&RLZ*!PMfA-j}C?NnK|M&R(Pw*fjd3%#+8ybV^<8-9!<8-m>L=SP>1|t)36=K8YQ)zocNWVWbn-NoC0XB-@+&BUVQ6>TiEg=F3<7r}P>l%|n|Msx1MN61R1tTMIC1R=OLrx=VGJ9kp>lzaK0rIo!(hvXi'
    'pRN=k03iSOzx<+U<7hE_fErjs2PmUx72I-sV`)=EvU^YPWB^FNKQj{h0P>p=(h!qEsJ|0NPw*fiV=LId14c_>eCL}Q04un^TS7}i+Yy@qll$=VCM&qVCL>cTVri(qQzP2vBWmj!v-Os5|MX_AWFY_`|M!Ocqi7#W'
    '8yZr3gX-gPq3h#uvg<()zxIT#O!81NmO?-Ff38pPAR+)O6KNGp)W1*g|1kj}nL^QE7trH+WF`~)2J_~98xeCuTM<)XlX(a$oWB7xlW|Y*AR+-KlK2L|C?{q`|MqIH5n)g8AR`1K!|4VE8gZk1OG6vxEg=F3+&BUV'
    'Pw*fj5=#+inL-e>0nrn06S)ve5WE;i5Gzn`D8CRR03-n+LK*__e*#hf0`VXscrpPol8B2!6h!mV1M7nT3L+pxQ$rBEu>14ya7O^YP*YSf)gb~1MN4qCPw*fl)A$HgB4`8gic<siq7wu4RCAg_0nsCG8@avca6mmv'
    '7)L!yl=vtBlK4^}0`UI^im?JH9KQe~g!m{hPw*fk03w}cgZL>RPw*fkllUkw0V`9{1>gcG3DE%~g!m{h<z`RtAS0M-0x*COaJ?wIe=9@Trf#kqw)OgNKGP^6|M$}SC?Nz!JRtw~&HE%804%t_WI`7#1KmURm?NG-'
    'EZJls03iSOzxz+{AR_`WfDi#9m}44+-Dc9~<8JF3v-SFaz|-YsWFas{|M#r>qidk+g8%?1xW7O`FDuNy6eBPrgF+D6l=vwy0W;gO1uKO3DKMwmg!m|65Fr2{|M!yn2rvK<u;+yMDPWuD01yBm`2+$800aOa2(=tb'
    '7<mxz0RRutPw*fk8A=&wkwO8{8gGiZ7fZAF&@h{_1NDGon*aph6HBxB&@cn_fKw4lo3f(#&M*kQllUkg0V)U4m}?A60QG=SfU=|b&H(b~5F!8fSNj4mfDo|t`fsSePxSg=AnM?7>*oN!+&BUVP*YSf00sacIJHmk'
    'AR|vq03o#a)F6ZSF%XmZEijU@04qSyN=>!+U=WG21UZpHIo!1P&_K2LU=WG2q_PA#j6yKmLrDpFjRzjpLP-pG+_4OJ0xSX0Nqix*KTDWLPw*fj03#D+Q*k{>qV?cXg7{J}i+6(f#4;))OLv0!#WDdSg80TVIK44R'
    'k@!+TOt~&hwD{0KvG`yRiL#`!0x^t2+TBm^AR#VH4QQo89nlGICn*})B}tL^Q4k0z71$(633-eM0@Wi-BzSbWNe36y0V)dJ9Z9kHU=XwVgY${9TM41-Lj#jS3ffQbAR_=GT5%d>qxIlZ0wRO>QXs+S|MxEY5K6N6'
    ')G(W}0V@&NviQ^x4NFh(AR@E)U@(&SEg-V`g7TZPQVEH&qw7KgnL-5JPw*fk03up(+ULFKI6(jR54-@s00sac00aOa+&BUV022TpEg=F300ICYP*YSf2(?e}AR`${8EBD0E72HAlK4^}11cubTX`e16-yg=n+F2b'
    '6iXX;>$wz4viQ_6o3a5b7umA-)DR6zPw*fjv-n^zlK3qkvigGZo3c^~iL#^XLIasX1>FDl&-(xO&-(!&2)zIx{O16_P*YSf00aOa+&BUV022Tp00sacw@WSQ_fJpoAR@E))Ibqv1M!Me1NEX41NBv7nL?zp1JO`<'
    '2)TmzC;+ZaDtS-`K=GG>nL<GDwSlWkllV~(2q^&akb#j0K=F-%r$_;K04V_Qh=HO>k@&=504@OVf`I^d0VopKPw*fhkoYYC04M<Pc!9I{U@)7q1UsWb0P}Hyk@&<g0xLl9Y=KYkAR_=JU2&uJ&{LE6#4rLYPw)U!'
    '7{5>O|2Nb4ScC)hm{SP90Vk9A0FVJMU;2spe$lz{0uKq$qxEoOv-n_8t+D|<tU|QE03`t>?XrYR)A$IbPw)U!03yTqJS0!>AS09bF(4|j8*ZxW0|PNDK=OisPw*fk0g@0Q!}wsJ03iSO%lQx?gGL!3|M$lE0h+7p'
    '00ztJ1QC8i0s9B^Pw*fk04hq+0U(3;G9a2|gZME3f$HINqwC>wK=x$<lR`S(G9t74^7C3NsJ~hxPw*fjQ)R;VK(NC2WT3+MM4(UbAR}6As_Oy*04+w)K=!yZL-v><wDq8WsJ{zFnnEVoS4)^jPw*fk03w6<F(9M$'
    '&{Ko>#2{_6wDq8WD%t@r6u(j;Dk6jU#ULZ#0W8eF03`t>iRUXL$mbettLp*+04lh@QbI5)$=$>05V}wBAS09bF%SYN0P=`{g|T`ZAJGUbA>2Mom`6|WAR_}JgZMEZ1F*g5@Q*|Gm?ORCAS0YY@7(|{58b)(0uKc1'
    'gaioC04)r^5F->Lb3>d$;O7V<?dKRH_~*It0}m}q2G9rl2=G8c1F*g5@J|p&0Vz-LARr{sLv04@Mh3R)Ll5rT0waL<F)+aRWS~#*AR$X_qwyU8EhAV%i){e*#1I%nLGrLOm_n$(7)G%5mT$PfPxO{xKt-s(Kt^~&'
    '(dR>Ms_O#-v-SFa-_t{Ffo;I}WT2ZH1M5Qr1MAas0qbJ{vGw|I3rncKPxSg>nL@0;fn|eb$>#vS00sac+&BUV00aOa022Tp01yBmEg=F3Q6>TiQ2YP?kxGz904}({c0w60KlgmEx$y!IPw*fkfAl=BgzDsSqU+>x'
    'P%3}-HLsKSG9UsfKlU)M0WyR5G9UmfPw)W(!|4#ZgZMEZzxH0Qe@cK!lK8|h!|?_K+p>#yg80NRQs<dM9?^SCllW0E2rC)blLrFTcuO02qqzYr65UVmASZN7m-sCpv-n^zvigGZo3c^~qw7Kgqe27QYfF>(#4tm-'
    'Pw*fk03up(YfA&Lz3A{y7)NSL6d?d0)A$Hw|MztGPw)U!03yTqJS3O+Dlh;mV$geQwCke}UeTNYPw*fk+H0ahAHM)1gZL~UgZL{T++$DhAR}6NqOlrz0xA*N1S${EllUueXSpI8X?g%ExW7_DAThG*K@Y;e0V0F='
    'D<EHSPw*fmYI!oTD{R9W04un^TS71^Fx^k^AS1)+5C$5t8hHXL0N7q)F-9Op|M$@O04P87)vizQASjslEN}uZJlH5903iSO9r!3A1x7p||MwX9EgAqVxW8>e4lOO+0XH#5AV!GzEN}y`z3A{y|M#xBBmtl2D|rGd'
    ')YxlmM)If<^BR*v&e<hPm`5c_03&O0g80NRmG~_%04qQApROWHv-n^zo3aEuv+E=uKlhfdDkFmU#W0cP8A<>ng80NRPw*fkllUz#Q?VCIv-n^zo3aEuv+E=u+`lR#g80QS6d?d0{`buP6d?pgC?Nj#$NwZ604%t_'
    'WI`7#Klg5~JRtxe{`b89Pw*fk0x*CO0wS1WgZL;QVCDe7Eg=F300sac00ICY00aOa022Tp=@tSA01yBmPw*fk1xguckwOH~T6rS5llU<(3%LSI7)NkNP*YSfeHQ`<'
    )
# <<< native_af code
PST_CFG=44; PST_MAGIC=b'PST1'       # settings of stop_only.c: +4 flags (1 = unit 1:1, 2 = Drive / Scan handled, 4 = steadier AF), +6 closest distance cm, +8 stop control (NAF_STOP), +24 per lens: end of the travel for AF
PST_ON=0x20002005                  # its 'a Move is under way' (struct S, z.on)
OLD_OPTIONS=(('natspeed',True,'掃描依機身指定的速度'),('natnow',False,'相對移動從目前位置算起'),('soft',False,'版本 36 的精準停止'),('ea9',False,'位置回報比照 EA9'))
def drop_old_options(p):
    """options of versions 30, 34, 35 and 36 that the focus procedure of version 37 has replaced: back to the program of version 32.  Returns the names of those that made a difference"""
    r=[n for k,v,n in OLD_OPTIONS if p.get(k,v)!=v] if p.get('native') and not p.get('naf') else []
    for k,v,n in OLD_OPTIONS: p[k]=v
    return r
def naf_limit(focal,near):
    """end of the travel for AF (units of 10 um) for a closest distance in cm; 0 = all of it"""
    if not near: return 0
    x=int(round(100.0*focal*focal/max(1.0,near*10.0-focal))); return 0 if x>=440 else max(60,x)
def steady_limit(focal,near):
    """the same for the adapter declarations with steadier AF: 0.6 mm more.  The infinity of an M lens lies some 0.3 to 0.4 mm out from the stop, and a search has to come out behind the subject"""
    x=naf_limit(focal,near); return x+60 if x and x+60<435 else 0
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
# +0 'PRN2' ('PRNT' up to version 24) +4 ver +5 ev(0=0.3,1=0.5) +6 power save +7 unit/PID flags  +8..+30 exit pupils and option flags (OPT_HDR)  +31 EA_HDR
# +32 aperture table 16 x (lo,hi,idx,res) -> 128  +128 kick, creep, Fn flags  +136 select apertures
# +134 derivative gain  +176 EA_HDR  +178, +179 option flags  +180 per-lens slots  +420 ID07_HDR  +428 D08_HDR  +452 PROTO_HDR
def parse(raw):
    if raw[:16]!=HDRTXT: raise ValueError('檔頭不是 GFX2CANON_V1.001，不是 PRONTO 韌體')
    img=raw[16:]
    if len(img)<STOCK_LEN-16: raise ValueError('檔案太短')
    base=to_stock(img)
    # hooks must belong to stock or to us
    ours=bytes(img[0x3714:0x3718]) in (SIG,SIG_17) if len(img)>0x3718 else False
    if not ours and not stock_check(img): raise ValueError('不是原廠 V1.03 也不是本工具輸出的檔案（關鍵位址不符）')
    if len(img)==STOCK_LEN-16 and not stock_check(img): raise ValueError('不是原廠 V1.03')
    p=dict(len117=False,x05A=[[0]*3 for _ in range(10)],x05B=[[0]*3 for _ in range(10)],native=False,ffa=False,natspeed=True,natnow=False,ea9=False,soft=False,naf=False,exact=False,steady=False,optea9=False,eamax=EA_MAX,eamin=EA_MIN,**NAF_DEF,posfix=False,rechist=False,caps=caps_decode(img[0x34D5:0x34DD]),fnstep=False,fnsnap=False,ver=0,fnmin=img[0x1444],fnauto=False,tol=img[0x0AF4],unit=False,pid=False,kick=1040,creep=650,ev=0.3,stop=False,optfile=False,xpd=None,drivescan=False,dsspeed=True,dsabsorb=True,scanpwm=2500,lensid=STOCK_LENSID,fam07=list(STOCK_FAM07),proto=STOCK_PROTO,pl13=STOCK_PL13,donems=0,kd=STOCK_KD,subtype=1,atype=[STOCK_ATYPE]*10,pl15=STOCK_PL15,pl22=STOCK_PL22,lib14=False,fl85=False,ap20=False,fnmax=img[0x143E],s05A=[list(DEF05A) for _ in range(10)],s05B=[list(DEF05B) for _ in range(10)],s28A=[list(DEF28A) for _ in range(10)],s28B=[list(DEF28B) for _ in range(10)],sel=[float(x) for x in STOCK_SEL_F])
    # stock image: slot values are the defaults above; tool files carry their own in the header
    p['focal']=[img[REC-BASE+4*i] for i in range(10)]
    p['maxap']=[img[REC-BASE+4*i+1] for i in range(10)]
    p['minap']=[img[REC-BASE+4*i+2] for i in range(10)]
    p['defocus']=[img[REC-BASE+4*i+3] for i in range(10)]
    p['name']=[bytes(img[a-BASE:a-BASE+20]).split(b'\0')[0].decode('latin1') for a in NAME_AT]
    p['nafunit']=[unit_default(f) for f in p['focal']]
    if ours:
        h=img[0x3714:0x3714+128]; v=p['ver']=h[4]
        if v<MIN_VER: raise ValueError('這是舊的測試版工具產生的檔案（標頭版本 %d），已不支援。請改匯入原廠 BIN；之前儲存的設定檔 .json 仍可讀取。'%v)
        if v>READ_VER: raise ValueError('這個檔案是較新的工具（版本 %d）產生的，本工具是版本 %d，無法正確還原。請用新版工具開啟。'%(v,HDR_VER))
        p['ev']=0.5 if h[5]==1 else 0.3; p['stop']=bool(h[6]&1); p['unit']=bool(h[7]&1); p['pid']=bool(h[7]&2)
        ex=img[0x3714+128:0x3714+136]; p['kick'],p['creep']=struct.unpack('<HH',ex[:4])
        p['fnauto']=bool(ex[4]&1); p['fnsnap']=bool(ex[5]&1); p['fnstep']=bool(ex[5]&2)
        p['sel']=[x/100.0 for x in struct.unpack('<10H',img[0x3714+136:0x3714+156])]
        p['rechist']=bool(img[0x3714+178]&1); p['posfix']=bool(img[0x3714+178]&2)
        if v>=30: p['native']=bool(img[0x3714+178]&4); p['natspeed']=not img[0x3714+178]&8
        if v>=40: p['exact']=bool(img[0x3714+179]&1)
        if v>=56: p['steady']=bool(img[0x3714+179]&8)
        if v>=41:
            p['optea9']=bool(img[0x3714+179]&2); a=img[0x3714+31]; b=struct.unpack('<H',img[0x3714+176:0x3714+178])[0]
            p['eamax']={0:EA_MAX,255:0}.get(a,a/10.0); p['eamin']={0:EA_MIN,0xFFFF:0}.get(b,b/10.0)
        if v>=37: p['naf']=bool(img[0x3714+178]&128)
        if v>=36: p['soft']=bool(img[0x3714+178]&64)
        if v>=35: p['ea9']=bool(img[0x3714+178]&32)
        if v>=34: p['natnow']=bool(img[0x3714+178]&16)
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
        # up to version 40 the button "LA-EA3 + A-mount lens" filled in the same fields; that is the declaration of its own now
        p['ffa']=not p['native'] and (bool(img[0x3714+179]&4) if v>=41 else ff_fault(p) is None)
        if v<41: p['optea9']=p['naf'] and p['native']
        p['len117']=bool(h[7]&4) if v>=58 else p['naf'] and p['native']
        a=(img[0x3714+EXT05[0]]|img[0x3714+EXT05[1]]<<8)*4 if v>=58 else 0
        if a:
            t=img[0x3714+a:0x3714+a+60]
            if len(t)<60: raise ValueError('檔案不完整：找不到 0x05 第 7–9 個 byte 的資料')
            for i in range(10): p['x05A'][i]=list(t[6*i:6*i+3]); p['x05B'][i]=list(t[6*i+3:6*i+6])
    if p['naf'] and p['native']:
        h=img[NAF_AT-BASE:NAF_AT-BASE+NAF_CFG]
        if len(h)<NAF_CFG or h[:4]!=NAF_MAGIC: raise ValueError('檔案不完整：找不到新對焦程序的設定區')
        if p['ver']>=58: p['nafunit']=list(h[144:154])
        p['nafwait']=h[4]; p['naftol']=h[5]/4.0; p['nafnear']=struct.unpack('<H',h[10:12])[0]; p['nafap']=min(0x50,max(0x08,(struct.unpack('<H',h[68:70])[0]-4096)//32+8)); p['tol']=h[88]; p['naffirst']=max(7,h[89])/10.0; p['nafkeep']=bool(h[90])
        p['caps']=[i for i in p['caps'] if i not in NAF_IDS+OPT_IDS+DS_IDS+[EA9_ID]]
    elif p['exact'] and p['ver']>=56:
        h=img[NAF_AT-BASE:NAF_AT-BASE+PST_CFG]
        if len(h)<PST_CFG or h[:4]!=PST_MAGIC: raise ValueError('檔案不完整：找不到精準停止的設定區')
        p['nafnear']=struct.unpack('<H',h[6:8])[0]
    if p['optfile']: p['caps']=[i for i in p['caps'] if i not in OPT_IDS]
    if p['ea9'] or p['len117']: p['caps']=[i for i in p['caps'] if i!=EA9_ID]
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
    for key,nm in (('x05A','0x05 slot A'),('x05B','0x05 slot B')):
        for i,v in enumerate(p[key]): need(len(v)==3 and all(isinstance(x,int) and 0<=x<=255 for x in v),'索引%d %s 的第 7–9 個 byte 需要 3 個 00–FF'%(i,nm))
    need(set(p['caps'])<=set(STOCK_CAPS),'宣告的訊息 ID 只能是原廠已有的子集合（不能新增沒有實作的）：'+','.join('%02X'%i for i in sorted(set(p['caps'])-set(STOCK_CAPS))))
    need(1 in p['caps'],'訊息 0x01 一定要宣告')
    for i in range(10):
        need(10.0<=p['xpd'][i]<=273.0,'索引%d 出瞳距離必須在 10–273 mm'%i)
    if p['drivescan']:
        need(p['rechist'],'Drive／掃描需要同時勾選「記錄歷史修正」（否則會送出長度錯誤的完成回覆）')
        need(300<=p['scanpwm']<=5040,'掃描推力上限必須在 300–5040 之間')
    need(not (p.get('native') and p.get('ffa')),'只能宣告成一種：原生 E 接環鏡頭，或轉接環')
    if p.get('ffa'):
        t=ff_fault(p); need(not t,'宣告成「轉接環，上面是全片幅鏡頭」時，'+(t or ''))
    if p.get('native'):
        need(p['drivescan'] and p['rechist'] and p['posfix'],'宣告成原生 E 接環鏡頭時，需要同時勾選「Drive／掃描」「記錄歷史修正」「位置回報修正」')
        need(p['optfile'] or not p.get('ea9'),'「位置回報比照 EA9」需要同時勾選「光學檔」')
        bad=sorted(set(p['caps'])&set(DROP_CAPS)-set(DS_IDS))
        need(not bad,'宣告成原生 E 接環鏡頭時，不可宣告沒有實作的訊息 ID（機身會送出要求並一直等回覆）：請移除 '+','.join('%02X'%i for i in bad))
    if p.get('steady') and not p.get('native'):
        need(p.get('exact'),'「加強對焦穩定度」需要同時勾選「精準停止，停住後位置固定」')
        need(isinstance(p['nafnear'],int) and 0<=p['nafnear']<=500,'「最近對焦」必須是 0–500 cm 的整數（0 = 整段行程）')
    if p.get('native') and p.get('naf'):
        need(isinstance(p['nafwait'],int) and 0<=p['nafwait']<=255,'新對焦程序的「重新確認」必須是 0–255 秒的整數（0 = 確認兩次後不再動）')
        need(0.7<=p['naffirst']<=25,'新對焦程序的「第一次停住」必須在 0.7–25 秒之間')
        need(p['naffirst']<=0.7 or not p['nafwait'] or p['naffirst']<=p['nafwait'],'新對焦程序的「第一次停住」不能比「停住後最久」長')
        need(2<=p['naftol']<=20,'新對焦程序的「連續對焦容許」必須在 2–20 之間（單位 0.01 mm）')
        need(isinstance(p['nafnear'],int) and (p['nafnear']==0 or 10<=p['nafnear']<=500),'新對焦程序的「最近對焦距離」必須是 10–500 cm 的整數，或 0（整段行程）')
        need(0x08<=p['nafap']<=0x50,'新對焦程序的「回報光圈」必須在 f/1.0–f/22.6 之間')
        for i,u in enumerate(p['nafunit']): need(isinstance(u,int) and UNIT_MIN<=u<=UNIT_MAX,'索引%d 離焦單位必須在 %g–%g mm 之間'%(i,UNIT_MIN*UNIT_MM,UNIT_MAX*UNIT_MM))
        # without the sleep the MCU starts anew at power-off, and the A7 IV is then known by its request for 117 bytes only
        need(p.get('len117') or p['stop'],'新對焦程序選 105 bytes 時，需要勾選「省電睡眠」（否則 A7 IV 關機再開時會被當成舊機身）')
    a,b=p.get('eamax',EA_MAX),p.get('eamin',EA_MIN)
    need(a==0 or 1.0<=a<=22.6,'光學檔（比照 EA9）的最大光圈必須在 f/1.0–f/22.6 之間')
    need(b==0 or 1.0<=b<=45.0,'光學檔（比照 EA9）的最小光圈必須在 f/1.0–f/45 之間')
    if p.get('len117') and not p.get('native'):
        need(p['subtype']==1,'117 bytes 的 0x05 需要轉接環 subtype 1（機身對其他 subtype 只收 105）')
    if p.get('optea9') and (p['optfile'] or p.get('native') and p.get('naf')):
        for i,(x,y) in enumerate(ea_range(p)):
            need((2560 if y is None else y)>=(EA_LMAX if x is None else x),'光學檔（比照 EA9）的最小光圈（f 值大）不可小於最大光圈（索引%d）'%i)
    need(0x08<=p['fnmin']<=0x50 and p['fnmin']>=p['fnmax'],'Fn 開機最小光圈碼必須在最大光圈碼與 0x50 之間（f 值：最小光圈不可比最大光圈寬）')
    need(isinstance(p.get('lensid'),int) and 0<=p['lensid']<=0xFFFF,'0x07 Lens ID 必須是 0000–FFFF（hex）')
    f7=p.get('fam07'); need(isinstance(f7,list) and len(f7)==4 and all(isinstance(x,int) and 0<=x<=255 for x in f7),'0x07 pl[15..18] 需要 4 個 00–FF 的 byte')
    pv=p.get('proto'); need(isinstance(pv,int) and 0<=pv<=0xFFFF and pv not in BAD_PROTO,'0x07 pl[2..3] 協議版本必須是 0000–FFFF，且不可用 0C05／0C06（機身會走特殊流程）')
    b=p.get('pl13'); need(isinstance(b,int) and 0<=b<=255,'0x08 pl[13] 必須是 00–FF')
    need(b&0x60!=0x60,'0x08 pl[13] 的 bit5 和 bit6 不可同時為 1（例如 E1、61）。要送 117 bytes 的 0x05，請選「117 bytes」，這兩個 bit 會自動設定')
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
# --- native E-mount declaration (version 30) ---
ID07_PL0=0x20000057                # 0x07 pl[0] in the RAM template: 01 = native, 02 = adapter
D08_PL9=0x200000A0                 # 0x08 pl[9]: which 0x06 position the body's AF uses; 01 as Sony's natives (pl[2..3]), stock 02
FLAG05_RAM=0x200001CA              # 0x05 pl[22]: bit 6 = focus in motion
NAT_VAR=0x20001340                 # speed-controlled scan: +0 set point (1/256 unit), +4 signed speed (1/256 unit per PID step), +8 magnitude
SCAN_LEAD=40                       # the set point never runs further ahead of the lens than this (sensor units)
EA9_ID=0x35                        # exposure state, asked for instead of 0x28 when 0x08 pl[13] has bits 5 and 6
EA9_08=bytes.fromhex('0010001a000000800014010012e10103000000001000000018000000000000160000000000000000e04300e0ff84a40000083225402f000000000000004325043200000000000000f3f307fbfb000402040420460080010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000bae00010001')
                                   # 0x08 payload of the EA9 firmware (unclemate, MIT licence): pl[9] = 14 (body's AF uses the 8 positions per frame of 0x06
                                   # pl[32..38]), pl[13] = e1 (117-byte 0x05), pl[85] = 80 (positions are one frame late, not two)
RING=0x20001400                    # position ring: 64 x u16, one per ms; +128 next index, +129 readings since the last frame, +130 age at that frame
def dist_pos16(focal):
    """Move mode 3: distance codes 0, 8, 16 ... 0x700 -> extension in 1/16 sensor units (10 um each), infinity = 0.
    Inverse of the distances in the optical file: D = f + f*f/x."""
    r=[]
    for c in range(0,0x708,8):
        d=1000*2**((c-384)/64.0)-focal; x=5.0 if d<=0 else min(5.0,focal*focal/d)
        r.append(0 if c>=0x700 else int(round(x*1600)))
    return r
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
EA_MAX=1.8; EA_MIN=32.0; EA_LMAX=round(512*math.log2(EA_MAX))     # aperture range of the EA9's optical file; in the settings 0 = the values of the lens table
EA_HDR=(31,176)                    # version>=41, header: widest aperture (u8, f x 10, 0 = f/1.8, 255 = lens table), narrowest (u16, f x 10, 0 = f/32, FFFF = lens table)
def ea_code(v,dflt,table): return table if v==0 else 0 if v==dflt else int(round(v*10))
def ea_range(p):
    """per lens: widest and narrowest aperture for the EA9 layout, 512 x log2(f); None = as the EA9 sends it"""
    a,b=p.get('eamax',EA_MAX),p.get('eamin',EA_MIN); lg=lambda f: round(512*math.log2(f))
    return [(32*(p['maxap'][i]-8) if a==0 else None if a==EA_MAX else lg(a),32*(p['minap'][i]-8) if b==0 else None if b==EA_MIN else lg(b)) for i in range(10)]
def naf_file(focal,xpd,lmax=None,lmin=None):
    """LF optical file in the 296-byte layout of the EA9 firmware, chosen by default with the focus procedure of version 37 (unclemate, tools/gen_optical.py, MIT licence).
    Type 0 = exit pupil x PUPIL_COUNTS, + 67 at the closest focus.  Rows for type 1 / 2: those of the EA9's lens with this exit pupil (450 = 30 mm, 675 = 50 mm, 900 = 70 mm and longer).
    lmax, lmin (512 x log2(f), None = EA9: f/1.8 and the rows it has at its end marker, about f/32): the effective f-number wide open and at the last aperture row.
    The aperture axis stays 0 and 2645 (10.3 stops down), so the file keeps its size and layout."""
    NF=8; T=4500; lmax=EA_LMAX if lmax is None else lmax; t0=round(xpd*PUPIL_COUNTS); k=min(max(30+(t0-450)*20/225.0,30),70)
    YT1=(382,440,528,645,803,1008); YT2=(382,384,397,426,473,541); rise=512*math.log2(6-0.06*k)
    t1=[round(lmax+rise*(v-YT1[0])/(YT1[5]-YT1[0])) for v in YT1]; t2=[round(lmax+rise*(v-YT2[0])/(YT1[5]-YT1[0])) for v in YT2]
    blk=lambda n,i: struct.pack('<5H',1,2,0,0,NF-1)+struct.pack('<12H',*n,*i)
    z0=blk([t0+67]*6,[t0]*6)
    if lmin is None: e1=e2=blk([2646]*6,[2572]*6)
    else: e1,e2=[blk(m,m) for m in ([max(lmin,v) for v in t] for t in (t1,t2))]
    ed=struct.pack('<4H',6,1,NF,2)+z0+blk(t1,t1)+blk(t2,t2)+z0+e1+e2
    xs=[(T*(NF-1-i)+(NF-1)//2)//(NF-1) for i in range(NF)]
    cs=struct.pack('<4H',1,NF,2,0)+struct.pack('<8H',*[_dist_code(x,focal*10) for x in xs])+struct.pack('<2H',0,2645)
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
def bcd_wide(code):
    """nameplate max aperture (BCD) that is not narrower than an aperture code: the widest marked third stop up to 3 % above it"""
    f=code_to_f(code); n=max([v for v in NOM03 if v<=f*1.03] or [1.0]); t='%g'%n
    return int((t.replace('.','') if '.' in t else t+'0' if len(t)==1 else t)[:2],16)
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

def check_branches(src,code,addr):
    """Keystone puts a BL / B.W to an absolute address 2 bytes off when a short branch before it in the same block has to grow.
    Decode every branch that leaves the block and compare it with the source; stop instead of writing a wrong BIN."""
    import re
    end=addr+len(code)
    want=[int(t,16) for t in re.findall(r'^\s*(?:bl|b\.w)\s+(0x[0-9a-fA-F]+)\s*$',src,re.M)]; want=[t for t in want if not addr<=t<end]
    got=[]; o=0
    while o+2<=len(code):
        h,=struct.unpack_from('<H',code,o)
        if h>>11 not in (0x1D,0x1E,0x1F): o+=2; continue
        if o+4>len(code): break
        l,=struct.unpack_from('<H',code,o+2)
        if h>>11==0x1E and l&0x9000==0x9000:             # B.W (T4) and BL
            s=h>>10&1; i1=1^(l>>13&1)^s; i2=1^(l>>11&1)^s
            d=(-(s<<24))|i1<<23|i2<<22|(h&0x3FF)<<12|(l&0x7FF)<<1
            if not addr<=addr+o+4+d<end: got.append(addr+o+4+d)
        o+=4
    if got!=want: raise RuntimeError('組譯檢查失敗：跳躍位址不符（0x%08X），沒有產生 BIN'%addr)

def build(raw,p):
    from keystone import Ks,KS_ARCH_ARM,KS_MODE_THUMB
    ks=Ks(KS_ARCH_ARM,KS_MODE_THUMB)
    def asm(src,addr):
        b=bytes(ks.asm(src,addr)[0]); check_branches(src,b,addr); return b
    def ld(r,v): return "movw %s,#%d\nmovt %s,#%d\n"%(r,v&0xffff,r,(v>>16)&0xffff)
    validate(p)
    native=bool(p.get('native')); naf=native and bool(p.get('naf')); user=p
    if naf: p=dict(p,**NAF_FORCE)       # this procedure has been tested with these values only; the header keeps those of the GUI
    natspeed=native and p.get('natspeed',True); ea9=native and bool(p.get('ea9')); soft=native and bool(p.get('soft'))
    exact=bool(p.get('exact')) and not naf        # the focus procedure of 37 has the same stop control in it
    steady=bool(p.get('steady')) and exact and not native
    long5=bool(p.get('len117'))                   # (45) 117-byte 0x05; with the focus procedure an older body still gets 105 bytes (naf.c: q05)
    ask35=ea9 or long5                            # a photo then asks for the exposure state with 0x35 instead of 0x28
    _,img=parse(raw); img=bytearray(img)
    off=lambda a:a-BASE
    for i in range(10):
        o=off(REC)+4*i; img[o:o+4]=bytes([p['focal'][i],p['maxap'][i],p['minap'][i],p['defocus'][i]])
        nb=p['name'][i].encode('latin1')+b'\0'; nb=nb.ljust(20,b'\0'); img[off(NAME_AT[i]):off(NAME_AT[i])+20]=nb
    fmx,fmn=fn_codes(p); img[off(0x0802143E)]=fmx; img[off(0x08021444)]=fmn
    ents=table_entries(p)
    tbl=b''.join(struct.pack('<HHBB',lo,hi,i,0) for lo,hi,i in ents)
    tbl+=struct.pack('<HHBB',1,0,0,0)*(16-len(ents))
    hdr=SIG+bytes([HDR_VER,1 if user['ev']==0.5 else 0,7 if user['stop'] else 0,(1 if user['unit'] else 0)|(2 if user['pid'] else 0)|(4 if long5 else 0)])+bytes(6)+bytes(5)+b'\0'+bytes(10)+b'\0\0'+tbl
    assert len(hdr)==128
    hdr+=struct.pack('<HHBBH',user['kick'],user['creep'],1 if user['fnauto'] else 0,(1 if user['fnsnap'] else 0)|(2 if user['fnstep'] else 0),user['kd'])+struct.pack('<10H',*[int(round(f*100)) for f in sel_values(user)])+struct.pack('<10H',*[int(round(av_of(f))) for f in sel_values(user)])+struct.pack('<HBB',ea_code(user.get('eamin',EA_MIN),EA_MIN,0xFFFF),(1 if user['rechist'] else 0)|(2 if user['posfix'] else 0)|(4 if user.get('native') else 0)|(0 if user.get('natspeed',True) else 8)|(16 if user.get('natnow') else 0)|(32 if user.get('ea9') else 0)|(64 if user.get('soft') else 0)|(128 if user.get('naf') else 0),(1 if user.get('exact') else 0)|(2 if user.get('optea9') else 0)|(4 if user.get('ffa') else 0)|(8 if user.get('steady') else 0))
    hdr+=b''.join(bytes(user['s05A'][i])+bytes(user['s05B'][i])+bytes(user['s28A'][i])+bytes(user['s28B'][i]) for i in range(10))
    assert len(hdr)==420
    hdr=hdr[:OPT_HDR]+struct.pack('<10H',*[int(round(x*10)) for x in user['xpd']])+bytes([(1 if user['optfile'] else 0)|(2 if user['drivescan'] else 0)|(0 if user.get('dsspeed',True) else 4)|(0 if user.get('dsabsorb',True) else 8)])+struct.pack('<H',user['scanpwm'])+bytes([ea_code(user.get('eamax',EA_MAX),EA_MAX,255)])+hdr[OPT_HDR+24:]
    assert len(hdr)==420
    hdr+=struct.pack('<H',user['lensid'])+bytes(user['fam07'])+bytes([0x80|user['subtype'],0])
    assert len(hdr)==428
    hdr+=struct.pack('<10H',*user['atype'])+bytes([user['pl15'],user['pl22'],0x80|(1 if user['lib14'] else 0)|(2 if user['fl85'] else 0)|(4 if user['ap20'] else 0),0])
    assert len(hdr)==452
    hdr+=struct.pack('<HBB',user['proto'],user['pl13'],user['donems'])
    assert len(hdr)==456
    cur=APP_END; out=[(cur,hdr)]; cur+=len(hdr)
    def place(b):
        nonlocal cur
        a=cur; out.append((a,b)); cur+=len(b)
        while cur%4: out.append((cur,b'\0')); cur+=1
        return a
    # (38) the C code of the focus procedure and its settings, always right behind the header (it is linked for this address)
    if naf:
        import base64
        av=4096+32*(user['nafap']-8)
        cfg=(NAF_MAGIC+struct.pack('<BBHHH',user['nafwait'],int(round(user['naftol']*4)),2500,2000,user['nafnear'])+NAF_STOP+struct.pack('<10H',*[10*f for f in p['focal']])
             +struct.pack('<10H',*[naf_limit(f,user['nafnear']) for f in p['focal']])+struct.pack('<10H',*[av]*10)+bytes([user['tol'],int(round(user['naffirst']*10)),1 if user['nafkeep'] else 0,0]))
        wc=[min(a,fmx) for a in p['maxap']]
        cfg+=struct.pack('<IH6B',0,0,user['pl13'],1 if user['lib14'] else 0,user['pl15'],user['pl22'],0x44 if user['fl85'] else 4,0)+bytes(wc)+bytes(bcd_wide(a) for a in wc)+struct.pack('<10H',*user['atype'])+bytes(user['nafunit'])+bytes(2)
        assert len(cfg)==NAF_CFG and cur==NAF_AT; place(cfg+base64.b85decode(NAF_CODE))
    # (39) its stop control and steady position on their own, in the same place
    if exact:
        import base64
        cfg=PST_MAGIC+struct.pack('<BBH',(1 if p['unit'] else 0)|(2 if p['drivescan'] else 0)|(4 if steady else 0),0,user['nafnear'])+NAF_STOP+struct.pack('<10H',*[steady_limit(f,user['nafnear']) if steady else 0 for f in p['focal']])
        assert len(cfg)==PST_CFG and cur==NAF_AT; place(cfg+base64.b85decode(PST_CODE))
    # (45) what 0x05 slots A and B have more in the 117-byte form (EXT05): 10 lenses x 6 bytes, only if there is anything in it
    a_x5=None
    if any(any(user[k][i]) for k in ('x05A','x05B') for i in range(10)):
        a_x5=place(b''.join(bytes(user['x05A'][i])+bytes(user['x05B'][i]) for i in range(10)))
        h=bytearray(out[0][1]); q=(a_x5-APP_END)//4; h[EXT05[0]]=q&255; h[EXT05[1]]=q>>8; out[0]=(APP_END,bytes(h))
    def ext05(r,to,n):          # code: r = address of the six bytes of this lens (r0 is changed), and n copies of three of them each to (register, offset)
        return ld('r0',IDX_RAM)+"ldrb r0,[r0]\ncmp r0,#9\nit hi\nmovhi r0,#0\nadd.w r0,r0,r0,lsl #1\n"+ld(r,a_x5)+"add.w %s,%s,r0,lsl #1\n"%(r,r)+''.join("ldrb.w r0,[%s,#%d]\nstrb.w r0,[%s,#%d]\n"%(r,3*j+k,to,n[j]+k) for j in range(2) for k in range(3))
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
    # (22) message 0x08 pl[13], only when it differs from stock.  (45) bits 5 and 6 together: 117-byte 0x05
    b13=p['pl13']|(PL13_LONG if long5 else 0)
    if b13!=STOCK_PL13: s+=ld('r2',D08_PL)+'movs r3,#%d\nstrb r3,[r2,#13]\n'%b13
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
    # (30) declared as a native E-mount lens: 0x07 pl[0] = 01, 0x08 pl[9] = 01, 0x05 pl[59] = 00 (natives have no adapter sub-type)
    if native:
        for a,b in ((ID07_PL0,1),(D08_PL9,1),(SUB05_RAM,0)): s+=ld('r2',a)+'movs r3,#%d\nstrb r3,[r2]\n'%b
        if ea9:
            e8=bytearray(EA9_08); e8[13]=e8[13] if long5 else e8[13]&~0x40       # E1, or A1 for 105 bytes
            a_e8=place(bytes(e8))
            s+=ld('r1',a_e8)+ld('r2',D08_PL)+"movs r3,#0\ne8:\nldrb.w r12,[r1,r3]\nstrb.w r12,[r2,r3]\nadds r3,#1\ncmp r3,#%d\nblo e8\n"%len(EA9_08)
            s+=ld('r2',0x2000021D)+''.join('movs r3,#%d\nstrb r3,[r2,#%d]\n'%(b,k) for k,b in ((5,0x10),(15,0x1b),(16,6),(17,6),(18,0xc6),(26,0x6c),(27,2)))
            s+=ld('r2',0x20000213)+"movs r3,#0x11\nstrb r3,[r2]\n"            # 0x05 pl[95]
    elif p['subtype']!=1:
        for a in (SUB09_RAM,SUB05_RAM): s+=ld('r2',a)+'ldrb r3,[r2]\nbic r3,r3,#3\norr r3,r3,#%d\nstrb r3,[r2]\n'%p['subtype']
    if p['stop']:
        s+=ld('r2',BOOT_SLEEP_VAR)+"movs r3,#0\nstr r3,[r2]\nstr r3,[r2,#12]\n"
        # the stock init copies the name without clearing the rest: after a STOP wake a longer old name would stay behind it
        s+=ld('r2',NAME_RAM)+"movs r1,#%d\nnclr:\nstrb r3,[r2],#1\nsubs r1,r1,#1\nbne nclr\n"%NAME_LEN
    if p['drivescan']:
        # RAM above the stock variables is undefined at power-up: clear the Drive / Scan state
        s+=ld('r2',DS_VAR)+"movs r3,#0\n"+''.join("str r3,[r2,#%d]\n"%(4*k) for k in range(6))
        if natspeed: s+=ld('r2',NAT_VAR)+"str r3,[r2]\nstr r3,[r2,#4]\nstr r3,[r2,#8]\n"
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
    # (35) native: the body takes the aperture limits from 0x08 pl[0..3], read at a full handshake only.  Camera off, Fn held, camera on is a
    #      short handshake (no 0x08), so the limits of the last full one stay in force and the dial would not reach the Fn values.  Declare
    #      the lens's range widened by the Fn range at every start.  (For an adapter the body follows 0x05 pl[44..52] every frame.)
    if native:
        #      Every other field that carries the range follows it, as in the EA9: 0x08 pl[20] (nameplate, stock 20 = f/2.0), 0x05 pl[0..3],
        #      pl[44..52] and 0x28 (all made by the stock code from the codes in 0x20000430 / 31).
        av=lambda code: 4096+32*(code-8)
        wd=[(min(p['maxap'][i],fmx,user['nafap'] if naf else 0x50),max(p['minap'][i],fmn)) for i in range(10)]
        a_ra=place(b''.join(struct.pack('<HHBBBB',av(a),av(b),a,b,bcd_wide(a),0) for a,b in wd))
        ix=ld('r0',IDX_RAM)+"ldrb r0,[r0]\n"+ld('r2',a_ra)+"add.w r2,r2,r0,lsl #3\n"
        a_rc=place(asm(ix+ld('r1',0x20000430)+"ldrb r0,[r2,#5]\nstrb r0,[r1,#1]\nldrb r0,[r2,#4]\nstrb r0,[r1]\nb.w 0x08021468\n",cur))
        img[off(0x08021464):off(0x08021464)+4]=asm("b.w 0x%08x"%a_rc,0x08021464)
        ra=("movs r0,#0\nstrb r0,[r1,#0x18]\nstrb r0,[r1,#0x19]\n"+ix
            +''.join("ldrb r0,[r2,#%d]\nstrb r0,[r1,#%d]\n"%(k,6+k) for k in range(4))+"ldrb r0,[r2,#6]\nstrb r0,[r1,#26]\nmovs r0,#0\nstrb r0,[r1,#27]\npop {r3,r4,r5,pc}\n")
        a_rr=place(asm(ra,cur))
        img[off(0x0802157A):off(0x0802157A)+4]=asm("b.w 0x%08x"%a_rr,0x0802157A)
    # (4) body unit 1:1 (0..500) -- flag bit0
    if p['unit']:
        for a in (0x08020A10,0x08020A42,0x08020ACA): img[off(a):off(a)+2]=asm("movs r1,#0x0a",a)
        img[off(0x08021226):off(0x08021226)+2]=asm("movs r1,#0x28",0x08021226)
        img[off(0x08020A6E):off(0x08020A6E)+4]=asm("movw r1,#0x11F4",0x08020A6E)
        img[off(0x080213C8):off(0x080213C8)+4]=asm("movw r0,#0x11F4",0x080213C8)
    # (5) PID: zero error cut-off + minimum thrust -- flag bit1
    if p['pid']:
        e=ld('r2',NAF_AT+6 if naf else EXT_AT)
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
    # (31) native: sweep of a Scan at the speed the body asked for.  The PID follows a set point that advances by that speed at every
    #      step (10 ms); only the PID sees it, the target the end tests use is the end of the sweep.  A lens ahead of the set point
    #      waits (error 0) instead of turning back.  The 100 ms stall test is held off while the set point is on its way, but not
    #      when the lens has fallen SCAN_LEAD behind it, so a blocked motor still ends the scan.  Not used while the lens parks or
    #      homes (states 9 and 0x0A), which has a time limit.
    if natspeed:
        w=(ld('r2',DS_VAR)+"ldrb r3,[r2]\ncmp r3,#3\nbne.w go\n"+ld('r2',0x20000451)+"ldrb r3,[r2]\ncmp r3,#9\nbhs.w go\n"+ld('r2',NAT_VAR)+"ldr r3,[r2,#4]\ncmp r3,#0\nbeq.w go\n"
           "push {r4,r5}\nldr r4,[r2]\nadd r4,r3\nstr r4,[r2]\nasrs r4,r4,#8\ncmp r3,#0\nblt dn\n"
           "cmp r4,r1\nbge fin\nadd.w r5,r0,#%d\ncmp r4,r5\nbgt lead\ncmp r4,r0\nbge use\nmov r4,r0\nb use\n"
           "dn:\ncmp r4,r1\nble fin\nsub.w r5,r0,#%d\ncmp r4,r5\nblt lead\ncmp r4,r0\nble use\nmov r4,r0\n"
           "use:\nmov r1,r4\nmovs r5,#0\n"%(SCAN_LEAD,SCAN_LEAD)+ld('r2',0x2000043C)+"str r5,[r2]\nb end\n"
           "lead:\nmov r1,r5\nlsls r5,r5,#8\nstr r5,[r2]\nb end\n"
           "fin:\nlsls r5,r1,#8\nstr r5,[r2]\nend:\npop {r4,r5}\ngo:\n")+w
    a_w=place(asm(w,cur))
    img[off(0x080219F0):off(0x080219F0)+4]=asm("b.w 0x%08x"%a_w,0x080219F0)
    # completion history (one 'ID b' pair per finished record in 0x06), 5 entries: when it is full the oldest one is dropped, so
    # the newest command (a Stop above all) is always answered.  r1 = ID, r3 = 0x200006C4 (kept); uses r0, r2
    if p['rechist']:
        ah=("adds r0,r3,#3\nldrb r2,[r3,#8]\ncmp r2,#5\nblo free\n"+"".join("ldrb r2,[r0,#%d]\nstrb r2,[r0,#%d]\n"%(k+1,k) for k in range(4))+
            "strb r1,[r0,#4]\nbx lr\nfree:\nstrb r1,[r0,r2]\nadds r2,#1\nstrb r2,[r3,#8]\nbx lr\n")
        if native:       # natives answer the latest instruction only, one reply per frame (autofocus.md 4.2)
            ah="strb r1,[r3,#3]\nmovs r2,#1\nstrb r2,[r3,#8]\nbx lr\n"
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
        # (33) native: the Move record 1D lo hi 00 mode (autofocus.md 3.1).  The stock code knows bit 2 of the mode only: it takes a distance
        #      as a position, ignores the defocus scale, drops the remainder of small steps, counts every relative step from the present
        #      position and restarts the motor with full thrust at every new record.  Here:
        #        mode 0 position, 3 distance code, 4 relative, 6 relative x the defocus scale of 0x06 pl[13..14], others ignored
        #        a relative step in the direction of a running Move adds to that Move's target (natnow: counts from the present position,
        #        as the stock code; in simulation a body that already allows for the lens's motion then swings much less)
        #        a new target ahead of a running motor is taken over without a restart
        #      r3 = 0x200006C4, record at sp+4; ends in the stock code (0x08020AE8 start, 0x08020B44 nothing to start)
        if native:
            foc=sorted(set(p['focal'])); a_dt=place(b''.join(struct.pack('<%dH'%len(dist_pos16(f)),*dist_pos16(f)) for f in foc))
            a_di=place(bytes(foc.index(f) for f in p['focal'])); DL=2*len(dist_pos16(50))
            nm=("ldrb.w r0,[sp,#5]\nldrsb.w r1,[sp,#6]\norr.w r2,r0,r1,lsl #8\nldrb.w r0,[sp,#8]\nand r0,r0,#7\nmovs r1,#1\n"
                "cmp r0,#0\nbeq nabs\ncmp r0,#3\nbeq ndis\ncmp r0,#4\nbeq nrel\ncmp r0,#6\nbeq ndef\nb.w 0x08020B44\n"
                "nabs:\nuxth r0,r2\nbl 0x%08x\nmov r4,r0\nb ngo\n"%A_TOS+
                "ndis:\nuxth r2,r2\ncmp.w r2,#0x700\nblo nd1\nmov.w r2,#0x700\nnd1:\n"+ld('r0',IDX_RAM)+"ldrb r0,[r0]\n"+ld('r1',a_di)+"ldrb r0,[r1,r0]\nmovw r1,#%d\nmuls r0,r1,r0\n"%DL+ld('r1',a_dt)+"add r1,r0\n"
                "lsrs r0,r2,#3\nadd.w r1,r1,r0,lsl #1\nand r2,r2,#7\nldrh r4,[r1]\ncmp r2,#0\nbeq nd2\nldrh r5,[r1,#2]\nsubs r5,r5,r4\nmuls r5,r2,r5\nadd.w r4,r4,r5,asr #3\nnd2:\nadds r4,#8\nasrs r0,r4,#4\nbl 0x%08x\nmov r4,r0\nb ngo\n"%A_CL+
                "ndef:\n"+ld('r5',T06)+"ldrb r1,[r5,#0x13]\nldrb r5,[r5,#0x14]\norr.w r1,r1,r5,lsl #8\n"
                "nrel:\nmuls r2,r1,r2\n"+("" if p['unit'] else "adds r2,#2\nasrs r2,r2,#2\n")+
                "ldrh r4,[r3,#0xc]\n"+("b nadd\n" if p.get('natnow') else "")+ld('r0',V)+"ldrb r0,[r0]\ncmp r0,#0\nbne nadd\n"+ld('r0',MV)+"ldrb r0,[r0]\ncmp r0,#0\nbeq nadd\nldrb r0,[r3]\nldrh r1,[r3,#0x10]\n"
                "cmp r2,#0\nbeq nadd\nblt nneg\ncmp r0,#2\nbne nadd\ncmp r1,r4\nble nadd\nmov r4,r1\nb nadd\nnneg:\ncmp r0,#4\nbne nadd\ncmp r1,r4\nbge nadd\nmov r4,r1\n"
                "nadd:\nadds r0,r4,r2\nbl 0x%08x\nmov r4,r0\n"%A_CL+
                "ngo:\nmovs r0,#0x1d\nbl 0x%08x\n"%A_CAN+ld('r3',ST)+"strh r4,[r3,#0x10]\nldrh r0,[r3,#0xc]\nmovs r1,#0\nsubs r2,r4,r0\nbeq nst\nmov.w r1,#2\nbgt nd\nmovs r1,#4\nrsbs r2,r2,#0\n"
                "nd:\ncmp r2,#%d\nble nst\n"%p['tol']+ld('r0',MV)+"ldrb r0,[r0]\ncmp r0,#3\nbne nst\nldrb r0,[r3]\ncmp r0,r1\nbne nst\n"
                "movs r0,#0\nstrb r0,[r3,#2]\nldrh r1,[r3,#0x12]\nstrh r1,[r3,#0x14]\n"+ld('r1',0x2000043C)+"str r0,[r1]\nb.w 0x08020B44\n"
                "nst:\nstrb r1,[r3]\n"+("" if not soft else
                # (37) start with the PID instead of the stock 10 ms of full thrust, which carries a short move past its target
                "cmp r2,#%d\nble.w ndone\nmovs r0,#0\nstrb r0,[r3,#2]\nmovs r0,#2\nstrb r0,[r3,#1]\nldrh r0,[r3,#0x12]\nstrh r0,[r3,#0x14]\n"%p['tol']+ld('r0',T06)+"strb r1,[r0,#7]\nmovs r1,#2\nstrb r1,[r0,#6]\n"
                +"movs r0,#0\n"+ld('r1',0x2000043C)+"str r0,[r1]\nmovw r0,#1000\n"+ld('r1',0x20000434)+"str r0,[r1]\nmovs r0,#3\n"+ld('r1',MV)+"strb r0,[r1]\nb.w 0x08020B44\nndone:\n")+"b.w 0x08020AE8\n")
            a_nm=place(asm(nm,cur))
        # record hook at 0x080209C6 (r3 = motor struct, records at [sp+4])
        rec=("ldrb.w r0,[sp,#4]\ncmp r0,#0x3c\nbeq.w drv\ncmp r0,#0x1f\nbeq.w scn\ncmp r0,#0x1c\nbeq can\ncmp r0,#0x1d\n"+("bne back\nb.w 0x%08x\n"%a_nm if native else "bne back\n")+
             "can:\nbl 0x%08x\nback:\n"%A_CAN+ld('r3',ST)+"ldrb.w r0,[sp,#4]\nb.w 0x080209CA\n"
             "drv:\nldrsh.w r2,[sp,#6]\nmovs r3,#0\ncmp r2,#0\nit gt\nmovgt r3,#1\n"+ld('r1',V)+"ldrb r0,[r1]\ncmp r0,#1\nbne dnew\n"+("" if p.get('dsabsorb',True) else "b dnew\n")+"ldrb r0,[r1,#17]\ncmp r0,r3\nbne dnew\n"
             "ldrb r0,[r1,#1]\nstrb r0,[r1,#3]\nmovs r0,#1\nstrb r0,[r1,#2]\nldrb.w r0,[sp,#5]\nlsrs r0,r0,#2\nstrb r0,[r1,#1]\nmov r0,r2\nbl 0x%08x\nb.w 0x08020B44\n"%A_DCL+
             "dnew:\n"+("" if not native else
             # (32) native: a Drive in the direction a Scan is moving takes the running motor over (no restart); the Scan is answered now
             "ldrb r0,[r1]\ncmp r0,#2\nblt.w dstart\n"+ld('r0',MV)+"ldrb r0,[r0]\ncmp r0,#3\nbne.w dstart\n"+ld('r0',ST)+"ldrb r0,[r0]\nmovs r1,#4\ncmp r3,#0\nbeq dd\nmovs r1,#2\ndd:\ncmp r0,r1\nbne.w dstart\n"
             "movs r0,#0x3c\nbl 0x%08x\n"%A_CAN+ld('r1',V)+"ldrb.w r0,[sp,#5]\nlsrs r0,r0,#2\nstrb r0,[r1,#1]\nmovs r0,#1\nstrb r0,[r1]\nstrb r3,[r1,#17]\nmov r0,r2\nbl 0x%08x\n"%A_DCL+
             "movs r2,#0\ncmp r3,#0\nbeq dt\n"+ld('r2',MX)+"ldrh r2,[r2]\ndt:\n"+ld('r3',ST)+"strh r2,[r3,#0x10]\nldrh r0,[r3,#0x12]\nstrh r0,[r3,#0x14]\nmovs r0,#0\n"+ld('r1',0x2000043C)+"str r0,[r1]\nb.w 0x08020B44\ndstart:\n")+
             "movs r0,#0x3c\nbl 0x%08x\n"%A_CAN+ld('r1',V)+"ldrb.w r0,[sp,#5]\nlsrs r0,r0,#2\nstrb r0,[r1,#1]\nmovs r0,#1\nstrb r0,[r1]\nstrb r3,[r1,#17]\nmov r0,r2\nbl 0x%08x\n"%A_DCL+
             "cmp r3,#0\nmov.w r2,#0\n"+("beq.w settgt\n" if native else "beq settgt\n")+ld('r2',MX)+"ldrh r2,[r2]\nb settgt\n"
             "scn:\nbl 0x%08x\n"%A_CAN+
             "ldrb.w r0,[sp,#9]\nldrb.w r1,[sp,#10]\norr.w r4,r0,r1,lsl #8\nldrb.w r0,[sp,#11]\nldrb.w r1,[sp,#12]\norr.w r5,r0,r1,lsl #8\nldrb.w r2,[sp,#5]\n"
             "tst r2,#1\nbeq endp\nldrb.w r0,[sp,#16]\nldrb.w r1,[sp,#17]\norr.w r0,r0,r1,lsl #8\nadd r4,r4,r0\nsub.w r5,r0,r5\nb conv\n"
             "endp:\nand r0,r2,#7\ncmp r0,#6\nbne conv\nmov r0,r4\nmov r4,r5\nmov r5,r0\n"
             "conv:\n"+("" if not natspeed else
             # speed code: units per body frame (60 Hz), in defocus units (x 0x06 pl[13..14]) when bit 7 is set -> 1/256 sensor unit per 10 ms
             "ldrb.w r0,[sp,#8]\nand r1,r0,#0x7f\ntst r0,#0x80\nbeq ns1\n"+ld('r3',T06)+"ldrb r0,[r3,#0x13]\nldrb r3,[r3,#0x14]\norr.w r0,r0,r3,lsl #8\nmuls r1,r0,r1\nns1:\n"
             "cmp r1,#0\nbne ns2\nmovs r1,#1\nns2:\nmovs r0,#%d\nmuls r1,r0,r1\nmovw r0,#%d\ncmp r1,r0\nit lt\nmovlt r1,r0\nmovw r0,#%d\ncmp r1,r0\nit gt\nmovgt r1,r0\n"%tuple(v//(2 if soft else 1) for v in (154 if p['unit'] else 38,154,25600))+ld('r3',NAT_VAR)+"str r1,[r3,#8]\n")+
             "mov r0,r4\nbl 0x%08x\nmov r4,r0\nmov r0,r5\nbl 0x%08x\nmov r5,r0\n"%(A_TOS,A_TOS)+
             "cmp r5,r4\nbge up\nadds r4,r4,#%d\nsubs r5,r5,#%d\nb nb\nup:\nsubs r4,r4,#%d\nadds r5,r5,#%d\nnb:\n"%((28 if naf else SCAN_RUNUP,)*4)+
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
        fr=("push {r4-r7,lr}\n"+ld('r4',V)+ld('r5',ST)+fn+("ldrb r0,[r4]\ncmp r0,#2\nbeq.w s1\ncmp r0,#3\nbeq.w s2\ncmp r0,#1\nbne.w ph\n" if native else "ldrb r0,[r4]\ncmp r0,#2\nbeq s1\ncmp r0,#3\nbeq s2\ncmp r0,#1\nbne ph\n")+
            "bl arr\ncmp r0,#0\nbeq.w ph\nldrb r1,[r4,#1]\nstrb r1,[r4,#3]\nmovs r1,#1\nstrb r1,[r4,#2]\nmovs r1,#0\nstrb r1,[r4]\nldrb r2,[r5,#8]\ncmp r2,#0\nbne.w q1\nstrb r1,[r5,#2]\nq1:\nbl 0x%08x\nb ph\n"%A_RC+
            "s1:\nbl arr\ncmp r0,#0\nbeq.w ph\nmovs r0,#0\nldrb r2,[r5,#8]\ncmp r2,#0\nbne.w q2\nstrb r0,[r5,#2]\nq2:\n"+ld('r1',CL)+"ldr r0,[r1]\nstr r0,[r4,#12]\nmovs r0,#1\nstrb r0,[r4,#16]\nmovw r0,#%d\nstr r0,[r1]\n"%p['scanpwm']+
            "ldrh r2,[r4,#8]\nstrh r2,[r5,#0x10]\nldrh r0,[r5,#0xc]\nmovs r1,#0\ncmp r2,r0\nbeq g\nmov.w r1,#2\nbgt g\nmovs r1,#4\ng:\nstrb r1,[r5]\n"
            +("" if not natspeed else
              # start at the asked speed: set point = present position, PID right away (motor state 3) instead of 10 ms of full thrust
              ld('r3',NAT_VAR)+"lsls r0,r0,#8\nstr r0,[r3]\nldr r0,[r3,#8]\ncmp r1,#4\nit eq\nrsbeq r0,r0,#0\nstr r0,[r3,#4]\ncmp r1,#0\nbeq.w slow\n"
              "movs r0,#0\n"+ld('r3',0x2000043C)+"str r0,[r3]\n"+ld('r3',0x20000434)+"str r0,[r3]\nldrh r3,[r5,#0x12]\nstrh r3,[r5,#0x14]\nstrb r0,[r5,#2]\nmovs r0,#2\nstrb r0,[r5,#1]\n"
              +ld('r3',T06)+"strb r0,[r3,#6]\nstrb r1,[r3,#7]\n"+ld('r0',MV)+"movs r1,#3\nstrb r1,[r0]\nb.w lead3\nslow:\n")
            +ld('r0',MV)+"movs r1,#2\nstrb r1,[r0]\n"+("lead3:\n" if natspeed else "")+"movs r0,#0x10\nstrb r0,[r4,#20]\nmovs r0,#0x20\nstrb r0,[r4,#21]\nmovs r0,#2\nstrb r0,[r4,#6]\nmovs r0,#3\nstrb r0,[r4]\nb ph\n"
            "s2:\nbl arr\ncmp r0,#0\nbeq.w ph\nmovs r0,#0\nldrb r2,[r5,#8]\ncmp r2,#0\nbne.w q3\nstrb r0,[r5,#2]\nq3:\nbl 0x%08x\n"%A_RC+
            "ldrb r1,[r4,#6]\nadds r2,r4,#20\nmovs r0,#0x30\nstrb r0,[r2,r1]\nadds r1,#1\nmovs r0,#0xff\nstrb r0,[r2,r1]\nadds r1,#1\nstrb r1,[r4,#6]\nmovs r0,#0\nstrb r0,[r4]\n"
            "ph:\nldrb r1,[r4,#6]\ncmp r1,#0\nbeq.w ev\nldrb r0,[r4,#20]\nldrb r2,[r4,#21]\nstrb r2,[r4,#20]\nldrb r2,[r4,#22]\nstrb r2,[r4,#21]\nldrb r2,[r4,#23]\nstrb r2,[r4,#22]\n"
            "subs r1,#1\nstrb r1,[r4,#6]\ncmp r0,#0xff\nbne wp\nmovs r0,#6\nstrb r0,[r4,#7]\nmovs r0,#0\nwp:\n"+ld('r2',PH)+"strb r0,[r2]\n"
            "ev:\nldrb r0,[r4,#7]\ncmp r0,#0\nbeq.w done\nsubs r0,#1\nstrb r0,[r4,#7]\ncmp r0,#0\nbne.w done\nmov r3,r5\nmovs r1,#0x1f\nbl 0x%08x\nmovs r0,#1\nstrb r0,[r5,#2]\n"%a_ah+
            "done:\npop {r4-r7,pc}\n"
            "arr:\n"+ld('r0',MV)+"ldrb r0,[r0]\ncmp r0,#0\nbne.w a0\nldrb r0,[r5,#2]\ncmp r0,#1\nbne a0\nbx lr\na0:\nmovs r0,#0\nbx lr\n")
        a_fr=place(asm(fr,cur))
        # (34) native: 0x06 pl[0] bit 7 = at rest, clear while the motor runs
        rest=("" if not native else ld('r1',ST)+"ldrb r0,[r1,#1]\n"+ld('r2',MV)+"ldrb r2,[r2]\ncmp r2,#0\nit eq\norreq r0,r0,#0x80\n"+ld('r2',T06)+"strb r0,[r2,#6]\n")
        stub=("bl 0x%08x\n"%a_fr)+rest+ld('r0',ST)+"ldrb r0,[r0,#2]\nb.w 0x08021B9A\n"
        a_stub=place(asm(stub,cur))
        img[off(0x08021B96):off(0x08021B96)+4]=asm("b.w 0x%08x"%a_stub,0x08021B96)
        # 0x06 tail: append the 4-byte Drive reply 3C p 00 00 (0x08021C16)
        #   native: the Stop reply is 1C 01, a Move's and a Scan's end in 00 (the stock code writes a counter there, 0 for the only one)
        tl=(("" if not native else ld('r2',T06)+"ldrb r0,[r2,#1]\ncmp r0,#0x32\nbne nostop\nldrb.w r0,[r2,#0x2d]\ncmp r0,#0x1c\nbne nostop\nmovs r0,#1\nstrb.w r0,[r2,#0x2e]\nnostop:\n")+ld('r1',V)+"ldrb r0,[r1,#2]\ncmp r0,#0\nbeq.w out\nmovs r0,#0\nstrb r0,[r1,#2]\nldrb.w r12,[r1,#3]\n"+ld('r2',T06)+"ldrb r3,[r2,#1]\ncmp r3,#58\nbhi out\n"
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
    img[off(0x080234D5):off(0x080234D5)+8]=caps_encode(sorted(set(p['caps'])|(set(OPT_IDS) if p['optfile'] else set())|(set(DS_IDS) if p['drivescan'] else set())|({EA9_ID} if ask35 else set())|(set(NAF_IDS) if naf else set())))
    # (15) messages 0x3D, 0x3A, 0x3B: the lens's optical file (one per lens index, built from the GUI values)
    opt=p['optfile']; OWN=([0x3D,0x3A,0x3B] if opt else [])+([EA9_ID] if ask35 else [])
    if opt:
        ea=ea_range(p); files=[naf_file(p['focal'][i],p['xpd'][i],*ea[i]) if p.get('optea9') else optical_file(p['focal'][i],p['maxap'][i],p['minap'][i],p['xpd'][i]) for i in range(10)]
        FL=len(files[0]); assert all(len(f)==FL for f in files) and FL+16<=488
        a_files=place(b''.join(files))
        if naf and p.get('optea9'):          # (43) an older body gets the files of version 32
            old=[optical_file(p['focal'][i],p['maxap'][i],p['minap'][i],p['xpd'][i]) for i in range(10)]; assert all(len(f)==len(old[0]) for f in old) and len(old[0])+16<=488
            j=[a for a,_ in out].index(NAF_AT); b=bytearray(out[j][1]); struct.pack_into('<IH',b,92,place(b''.join(old)),len(old[0])); out[j]=(NAF_AT,bytes(b))
    if OWN:
        RX,TXQ,BUF,VAR=0x200005A0,0x20000494,OPT_BUF,OPT_BUF+0x200
        # dispatcher entry: take 0x3D / 0x3A / 0x3B (and 0x35), queue the reply, leave everything else to the stock code
        d=("push {r3-r7,lr}\n"+ld('r0',RX)+"ldrb r6,[r0,#5]\n"+("cmp r6,#0x3d\nbeq mine\ncmp r6,#0x3a\nbeq mine\ncmp r6,#0x3b\nbeq mine\n" if opt else "")+("cmp r6,#0x35\nbeq m35\n" if ask35 else "")+"b.w 0x08020B68\n"
           +("m35:\nmovs r1,#0\nmovs r2,#48\n"+("b q\n" if opt else "") if ask35 else "")+("" if not opt else
           "mine:\nldrb r1,[r0,#6]\nldrb r2,[r0,#7]\n"+ld('r3',VAR)+"strb r1,[r3]\nstrb r2,[r3,#1]\n"
           "movs r2,#72\ncmp r6,#0x3d\nbeq q\nmovs r2,#32\ncmp r6,#0x3a\nbne big\ncmp r1,#0\nbne out\nb q\nbig:\nmovw r2,#500\n")+
           "q:\nmov r0,r6\nmovs r3,#0x14\nbl 0x080223E0\nout:\npop {r3-r7,pc}\n")
        a_d=place(asm(d,cur))
        img[off(0x08020B64):off(0x08020B64)+4]=asm("b.w 0x%08x"%a_d,0x08020B64)
        # frame builder: our replies are built in BUF and sent from there (0x3B is 500 bytes, the stock
        # transmit buffer is 256); every other reply points DMA2 stream 7 back at the stock buffer first
        b=(''.join("cmp r0,#0x%02x\nbeq mine\n"%x for x in OWN)+ld('r2',0x400264C4)+ld('r3',TXQ)+"str r3,[r2]\n"
           "push {r3,r4,r5,lr}\nmov r4,r0\nb.w 0x0802225C\n"
           "mine:\npush {r4-r7,lr}\nmov r5,r0\nmov r7,r1\n"+ld('r4',BUF)+"movs r0,#0\nmovs r2,#0\nz:\nstrb r0,[r4,r2]\nadds r2,#1\ncmp r2,r7\nblo z\n"
           "movs r0,#0xf0\nstrb r0,[r4]\nstrb r7,[r4,#1]\nlsrs r0,r7,#8\nstrb r0,[r4,#2]\nmovs r0,#3\ncmp r5,#0x3d\nbne c3\nmovs r0,#2\nc3:\nstrb r0,[r4,#3]\nstrb r5,[r4,#5]\n"
           +("" if not ask35 else
             # 0x35: as 0x28 with the two rows split (msg_0x35.md): distance 0x0700, focal length, 01, slot A, its 3 bytes more, slot B, its 3 bytes more
             "cmp r5,#0x35\nbne n35\nmovs r0,#2\nstrb r0,[r4,#3]\nmovs r0,#7\nstrb r0,[r4,#7]\nmovs r0,#0xff\nstrb r0,[r4,#9]\nmovs r0,#1\nstrb r0,[r4,#14]\n"
             +ld('r1',0x20000261)+''.join("ldrb r0,[r1,#%d]\nstrb r0,[r4,#%d]\n"%(k,10+k) for k in range(4))
             +ld('r1',0x200001D4)+''.join("ldrb r0,[r1,#%d]\nstrb r0,[r4,#%d]\n"%(k,(17 if k<6 else 20)+k) for k in range(12))
             +(ext05('r1','r4',(23,32)) if a_x5 and long5 else "")+"b.w sum\nn35:\n")
           +("" if not opt else
           "cmp r5,#0x3d\nbne n3d\nmovs r0,#1\nstrb r0,[r4,#6]\nb sum\n"
           "n3d:\ncmp r5,#0x3a\nbne n3a\nmovw r0,#%d\nstrb r0,[r4,#7]\nlsrs r0,r0,#8\nstrb r0,[r4,#8]\nmovs r0,#1\nstrb r0,[r4,#11]\nb sum\n"%(FL+16)+
           "n3a:\n"+ld('r3',VAR)+"ldrb r0,[r3]\nstrb r0,[r4,#7]\nldrb r0,[r3,#1]\nstrb r0,[r4,#8]\n"
           +ld('r3',0x20000432)+"ldrb r0,[r3]\ncmp r0,#9\nbls okidx\nmovs r0,#0\nokidx:\nmovw r1,#%d\nmuls r0,r1\n"%FL+ld('r1',a_files)+"adds r1,r1,r0\n"
           "adds r2,r4,#9\nmovs r3,#0\ncp:\nldrb r0,[r1,r3]\nstrb r0,[r2,r3]\nadds r3,#1\ncmp r3,#%d\nblo cp\n"%FL)+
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
    #      (39) a Move that stop_only.c is doing goes on to the new target instead
    br=("" if not exact else "add r0,sp,#4\nbl 0x%08x\ncbz r0,end_\nb.w 0x08020B44\nend_:\n"%PST_SYM['near_'])+"bl 0x0802212C\nmovs r0,#0\n"+ld('r1',0x200006C4)+"b.w 0x08020AFC\n"
    a_br=place(asm(br,cur)); img[off(0x08020AF8):off(0x08020AF8)+4]=asm("b.w 0x%08x"%a_br,0x08020AF8)
    # (25) message 0x04: the records (r0 bytes from 0x200005B3) are copied into a 24-byte stack buffer without a length check, and
    #      behind a 0x2F record (3 bytes) r0 - 3 bytes are copied, which wraps around below 3.  At most 24; nothing behind 0x2F = no command.
    ln=ld('r1',0x200005B3)+"ldrb r1,[r1]\ncmp r1,#0x2f\nbne lim\ncmp r0,#3\nbls none\nlim:\ncmp r0,#24\nit hi\nmovhi r0,#24\nb.w 0x08020980\nnone:\nbx lr\n"
    a_ln=place(asm(ln,cur)); img[off(0x08020D02):off(0x08020D02)+4]=asm("bl 0x%08x"%a_ln,0x08020D02)
    # (14) position report fix: 0x06 pl[20..21] ('focus position now') = the reported position, pl[6] bit 4 ('position valid') set
    if ea9:
        # (36) as the EA9: 0x06 pl[32..38] = the movement within the last frame.  L1..L8 are the positions at each eighth of the frame, L8 = now
        #      (0x06 pl[20..21]); pl[32+k] = L(k+1) - L(k+2).  Every reading of the 1 ms loop goes into a ring; the points between are interpolated.
        sm=("push {r4,lr}\nbl 0x08021208\n"+ld('r4',RING)+ld('r1',0x200006CE)+"ldrh r1,[r1]\nldrb.w r0,[r4,#128]\nand r0,r0,#63\nstrh.w r1,[r4,r0,lsl #1]\nadds r0,#1\nstrb.w r0,[r4,#128]\n"
            "ldrb.w r0,[r4,#129]\ncmp r0,#200\nbhs sx\nadds r0,#1\nstrb.w r0,[r4,#129]\nsx:\npop {r4,pc}\n")
        a_sm=place(asm(sm,cur)); img[off(0x08022F42):off(0x08022F42)+4]=asm("bl 0x%08x"%a_sm,0x08022F42)
        # r4 ring, r5 frame time T (10 us), r6 k = 1..8, r7 L(k-1), r8 now, r9 age of the newest ring entry (10 us), r10 destination
        DIV=".short 0xfbb0,0xf0f1\n"       # udiv r0,r0,r1
        tr=("push {r4-r10,lr}\n"+ld('r4',RING)+ld('r0',0x20000438)+"ldr.w r9,[r0]\n"+ld('r0',0x200006CE)+"ldrh.w r8,[r0]\nmovw r10,#0x%x\nmovt r10,#0x2000\n"%(0x217+6+32-1)+
            "ldrb.w r0,[r4,#129]\nmovs r1,#100\nmuls r0,r1,r0\nadd r0,r9\nldrb.w r1,[r4,#130]\nsubs r5,r0,r1\nmovs r0,#0\nstrb.w r0,[r4,#129]\nstrb.w r9,[r4,#130]\n"
            "movw r1,#600\ncmp r5,r1\nblt.w none\nmovw r1,#4500\ncmp r5,r1\nbgt.w none\nmovs r6,#1\n"
            "lp:\nmov r2,r8\nrsb.w r0,r6,#8\nmuls r0,r5,r0\nlsrs r0,r0,#3\ncmp r0,r9\nblo near\nsub.w r0,r0,r9\nmov r3,r0\nmovs r1,#100\n"+DIV+
            # r0 = whole ms back from the newest entry, r1 = rest
            "muls r1,r0,r1\nsubs r1,r3,r1\nldrb.w r3,[r4,#128]\nsubs r3,r3,r0\nsubs r3,#1\nand r3,r3,#63\nldrh.w r2,[r4,r3,lsl #1]\nsubs r3,#1\nand r3,r3,#63\nldrh.w r3,[r4,r3,lsl #1]\n"
            "subs r3,r3,r2\nmuls r3,r1,r3\nmovs r1,#100\n.short 0xfb93,0xf3f1\nadds r2,r2,r3\nb got\n"          # sdiv r3,r3,r1
            "near:\ncmp r6,#8\nbeq got\nldrb.w r3,[r4,#128]\nsubs r3,#1\nand r3,r3,#63\nldrh.w r2,[r4,r3,lsl #1]\n"
            "got:\ncmp r6,#1\nbeq nx\nsubs r0,r7,r2\ncmp r0,#127\nit gt\nmovgt r0,#127\ncmn.w r0,#128\nit lt\nmvnlt r0,#127\nstrb.w r0,[r10]\nb nx\nnx:\nadd.w r10,r10,#1\nmov r7,r2\nadds r6,#1\ncmp r6,#8\nble lp\npop {r4-r10,pc}\n"
            "none:\nmovs r0,#0\nmovs r6,#7\nnn:\nadd.w r10,r10,#1\nstrb.w r0,[r10]\nsubs r6,#1\nbne nn\npop {r4-r10,pc}\n")
        a_tr=place(asm(tr,cur))
    if ask35:
        # frame builder: the 117-byte 0x05 is the 105-byte one with 12 more payload bytes (the template has no room for them): pl[96..98] slot A, pl[99..101] slot B, the rest zero
        lc=("cmp r0,#117\nbeq long\nb.w 0x08020574\nlong:\npush {r1,lr}\nmovs r0,#102\nbl 0x08020574\npop {r1,lr}\nmovs r0,#0\nmovs r2,#102\nlz:\nstrb r0,[r1,r2]\nadds r2,#1\ncmp r2,#114\nblo lz\n"
            +(ext05('r2','r1',(102,105)) if a_x5 and long5 else "")+
            "movs r0,#117\nstrb r0,[r1,#1]\nmovs r0,#0x55\nstrb.w r0,[r1,#116]\nbx lr\n")
        a_lc=place(asm(lc,cur)); img[off(0x08022350):off(0x08022350)+4]=asm("bl 0x%08x"%a_lc,0x08022350)
    if p['posfix'] or ask35:
        pf=("ldrb.w r0,[sp,#1]\nstrb r0,[r1,#9]\n" if not p['posfix'] else "strb r0,[r1,#0x1a]\nldrb.w r0,[sp,#1]\nstrb r0,[r1,#9]\nstrb r0,[r1,#0x1b]\nmovs r2,#0x10\nstrb r2,[r1,#0xc]\n"+("" if not native else
            # native: 0x05 pl[22] bit 6 = focus in motion
            ld('r1',FLAG05_RAM)+"ldrb r0,[r1]\nbic r0,r0,#0x40\n"+ld('r2',0x20000452)+"ldrb r2,[r2]\ncmp r2,#0\nit ne\norrne r0,r0,#0x40\nstrb r0,[r1]\n"))
        # 117 bytes when the body's 0x0A asked for it (ff ff; kept in the echoed reply), else 105
        pf+="b.w 0x08021B88\n" if not ask35 else ("bl 0x%08x\n"%a_tr if ea9 else "")+"movs r3,#0x99\n"+ld('r1',0x20000191)+"ldrb r0,[r1]\nldrb r1,[r1,#1]\nmovs r2,#105\ncmp r0,#0xff\nbne l5\ncmp r1,#0xff\nbne l5\nmovs r2,#117\nl5:\nb.w 0x08021B8C\n"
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
    if p['stop'] or naf or exact:       # own 10 us tick; the C code of versions 37 and 40 needs it as well
        tk=ld('r1',BOOT_SLEEP_VAR)+"ldr r0,[r1,#8]\nadds r0,#1\nstr r0,[r1,#8]\npush {r4,lr}\nmovs r1,#1\nb.w 0x08022770\n"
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
        dn=("push {r4-r6,lr}\n"+ld('r0',0x20000452)+"ldrb r0,[r0]\ncmp r0,#3\nbne.w out\n"+("" if not exact else ld('r0',PST_ON)+"ldrb r0,[r0]\ncmp r0,#0\nbne.w out\n")+ld('r4',0x200006C4)+"ldrb r0,[r4]\ncmp r0,#0\nbeq.w out\n"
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
    # (37) PID period 5 ms instead of 10 (the scan speed above is per step)
    if soft: img[off(0x08021D48):off(0x08021D48)+4]=asm("cmp.w r0,#500",0x08021D48)
    # (38) entry points of the C code, (39) those of stop_only.c
    if naf or exact:
        def target(a):                   # where the BL / B.W at a goes now
            h,l=struct.unpack_from('<HH',img,off(a)); s1=h>>10&1; d=(-(s1<<24))|(1^(l>>13&1)^s1)<<23|(1^(l>>11&1)^s1)<<22|(h&0x3FF)<<12|(l&0x7FF)<<1; return a+4+d
        N=NAF_SYM if naf else PST_SYM; hook=lambda a,x: img.__setitem__(slice(off(a),off(a)+4),asm(x,a))
        a_=place(asm("push {r4,lr}\nbl 0x%08x\npop {r4,lr}\nb.w 0x%08x\n"%(N['tick'],target(0x08022EBC)),cur)); hook(0x08022EBC,"bl 0x%08x"%a_)
        if naf:
            a_=place(asm("push {r4,lr}\nbl 0x%08x\npop {r4,lr}\nb.w 0x%08x\n"%(N['photo'],target(0x08020B64)),cur)); hook(0x08020B64,"b.w 0x%08x"%a_)
            a_=place(asm("push {r4,r5,r6,lr}\nmov r4,r0\nmov r5,r1\nbl 0x%08x\nmov r0,r4\nmov r1,r5\nbl 0x%08x\npop {r4,r5,r6,pc}\n"%(target(0x08022258),N['fix3b']),cur)); hook(0x08022258,"b.w 0x%08x"%a_)
        else:                            # a Move starts: stop_only.c decides between its own way and the stock 10 ms of full thrust
            a_=place(asm("add r0,sp,#4\nbl 0x%08x\nb.w 0x08020B44\n"%N['start'],cur)); hook(0x08020B18,"b.w 0x%08x"%a_)
        for a,k in ((0x0802120A,'favg'),(0x08021214,'fpos'),(0x0802121C,'frep'),(0x08021D3A,'mstall'),(0x08021D54,'mpid'),(0x08021B70,'vdpos'),(0x08021B90,'q05'),(0x08021C20,'q06')):
            if k in N: hook(a,"bl 0x%08x"%N[k])
        img[off(0x08021220):off(0x08021220)+2]=asm("pop {pc}",0x08021220)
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
