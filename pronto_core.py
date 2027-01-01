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
HDR_VER=74                       # 22: RAM init, name clear, PA1 after wake, Fn during a scan; 23: header +455 = move-finished time (ms);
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
                                 # 59: header +37 = option 'first strict, then wide' of the stop control: bit 7 = on, bits 0..6 the wider tolerance in steps of 0.0025 mm (0 = never set);
                                 #     settings blocks 12 bytes longer (the tolerance of each lens in 1/32 unit, 0 = off).  With the option off the program does the same as that of 58
                                 # 60: header +43 = option 'contrast first' of the focus procedure of 37: bit 7 = on, bits 0..6 how far a Move may be off to be left out (0.01 mm, 0 = never set), +49 for how many seconds;
                                 #     settings block +154, +155 (0 = off).  With the option off the program does the same as that of 59
                                 # 61: header +49 and settings block +155 bit 7 = the option of 60 the other way round, 'phase first': the place of the last Move is kept.  With it clear the program does the same as that of 60
                                 # 62: header +179 bits 4, 5 and settings block +91 = what AF-C does with small scans while phase detection works (AM_NAMES): 0 as before, 1 none, 2 one after the subject has
                                 #     come to rest.  With 0 the program does the same as that of 61
                                 # 63: header +55 and settings block +166 = how far (0.01 mm) the lens has to have been moved before mode 2 of 62 scans once; mode 2 stands after two scans at the first focus
                                 # 64: mode 1 of 62 is gone (a file with it is read as mode 2); header +179 bit 6 and settings block +167 = one-shot AF stops more exactly
                                 # 65: the option of 64 no longer makes the stop tighter, only the filters of AF-C are left out in one-shot AF; same place in the file
                                 # 66: the window no longer has four options (drop_retired); format and programs as in 65
                                 # 67: power saving, the corrections of the records and positions, Drive / Scan and the trimmed list of message IDs are always on (RETIRED, FIXED_CAPS)
                                 # 68: new focus procedure: the state byte as recorded from both bodies (09 is not the button let go, AF-C is told by what comes after it), looks that find nothing, offset kept over a photo
                                 # 69: new focus procedure: a lens that has turned round three times within 3 s stands, and goes on only to the middle value of what is asked for while it stands
                                 # 70: new focus procedure, older body, AF-C by contrast: the lens stays where the search of the body has sent it, the small scans that follow wait
                                 # 71: as 70, but the first small scan is done (the body shows no green frame without one); small scans of an older body in AF-C at half the speed
                                 # 72: new focus procedure, older body, AF-C: drives that follow right after the body has been content wait 0.5 s and longer; small scans without the state 09 count as AF-C after two of them
                                 # 73: new focus procedure: the wait of 72 starts at 0.5 s again after 20 s, phase to contrast in one half-press, the lens that has been swinging stops at the mean of the last requests
                                 # 74: new focus procedure, older body: no way to 0.9 mm after power-on and MF any more; AF-C by contrast looks again sooner (2, 3 s, half of the longest wait) and lets the body search when nothing is found
READ_VER=74                      # newest header version that can be read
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
NAF_CFG=168; NAF_MAGIC=b'PAF7'      # +4 longest wait s, +5 AF-C tolerance (counts of 2.5 um), +6 thrust at the start, +8 thrust while moving, +10 closest distance cm,
                                   # +12 stop control (16 bytes), +28 / +48 / +68 per lens: focal length 0.1 mm, end of the travel (units, 0 = all), aperture value, +88 arrival tolerance of the GUI,
                                   # +89 first wait (0.1 s, 0 = 0.7 s), +90 1 = a photo does not start the waiting anew
                                   # +92 for older bodies: address and length of the optical files of version 32 (0 = the BIN has only those), 0x08 pl[13], [14], [15],
                                   # [22], [85], and per lens the widest aperture (code; BCD on the name plate) and LensType
                                   # +154, +155: Moves so close (0.01 mm, 0 = off) to a place that contrast AF has confirmed are left out, until so many seconds after its last scan
                                   # +144 per lens: how far the lens moves for one defocus unit of the body, in steps of 2.5 um (UNIT_MM); bodies such as the A6300 get whole 10 um
                                   # +156 per lens: wider tolerance of the stop control after three pulses (1/32 unit, 0 = off), 2 reserved
UNIT_MM=0.0025; UNIT_MIN,UNIT_MAX=4,80
def unit_default(focal):
    """defocus scale of versions 54 to 57 (steps of UNIT_MM): 0.04 mm, 0.03 mm from 35 mm to below 75 mm"""
    return 12 if 35<=focal<75 else 16
def unit_old(u):
    """the same as bodies such as the A6300 get it: whole steps of 0.01 mm, up from two thirds of a step (naf.c: OSC)"""
    return max(1,(3*u+4)//12)
NAF_STOP=bytes((213,163,148,192,64,80,116,42,39,105,235,113,125,62,51,38))      # found on the user's adapter with the motor test files
PD_MM=0.15; PD_MIN,PD_MAX=0.05,0.5; PD_SEC=10; PD_SMAX=60          # contrast first: distance (mm) and time (s)
AM_LOOK=0.05; AM_MIN,AM_MAX=0.03,0.5; AM_WARN=0.15          # mode 2 of 62: scan once after the lens has been moved by more than this (mm); above AM_WARN small moves go without a scan, and without it the body often shows no green frame
STOP_TOL=NAF_STOP[5]/3200.0        # mm: the stop control has arrived within this (0.025)
WIDE_DEF=0.04; WIDE_MIN,WIDE_MAX=0.03,0.075; WIDE_F=2.8          # mm; lenses with a wider maximum aperture than WIDE_F keep STOP_TOL
def wide_steps(mm): return int(round(mm/UNIT_MM))
def wide_of(p):
    """tolerance (mm) that the stop control has for each lens after three pulses.  With the option on: the value of the GUI, at most 0.015 mm x the f-number (three quarters of the depth of focus
    for a blur of 0.02 mm); lenses faster than f/2.8 keep the strict one"""
    r=[]
    for a in p['maxap']:
        f=code_to_f(a); n=min(wide_steps(p['wide']),int(f*0.015/UNIT_MM+1e-6)) if p.get('widen') and f>=WIDE_F else 0
        r.append(max(STOP_TOL,n*UNIT_MM))
    return r
def wide_bytes(p): return bytes(int(round(x*3200)) if x>STOP_TOL+1e-9 else 0 for x in wide_of(p))+bytes(2)
def stop_used(p): return 2 if p.get('native') and p.get('naf') else 1 if p.get('exact') else 0          # 2: inside the new focus procedure, 1: on its own, 0: the stock motor control
def tol_advice(p):
    """do the three tolerances fit together?  A list of (text, {field: value that puts it right}); empty = nothing to say.  Only values that the present mode uses are looked at.
    arrival <= stop (strict): else corrections are left out that the stop control could still make.  AF-C (new focus procedure only) > stop: else the body has the rest that the lens is allowed to be off corrected again and again"""
    u=stop_used(p); r=[]
    if not u: return r
    if u==2 and p.get('pd') and p.get('pdph') and p['pdmm']<=0.08+1e-9: r.append(('「相位優先」的範圍 %g mm 沒有大於 0.08 mm，等於沒有作用。請把範圍改成 %g mm'%(p['pdmm'],PD_MM),dict(pdmm=PD_MM)))
    if u==2 and p.get('pd') and not p.get('pdph') and p['pdmm']<=p['naftol']/100.0+1e-9:
        n=min(PD_MAX,round(p['naftol']/100.0*1.5+0.0049,2)); r.append(('「對比優先」的範圍 %g mm 沒有大於連續對焦容許（%g mm），等於沒有作用。請把範圍改成 %g mm'%(p['pdmm'],round(p['naftol']/100.0,4),n),dict(pdmm=n)))
    if u==2 and p.get('amode')==2:
        b=p['naftol']/100.0; x=p.get('amlook',AM_LOOK)
        if x<=b+1e-9: n=max(AM_LOOK,round(b+0.0149,2)); r.append(('「停下後掃一次」的 %g mm 沒有大於連續對焦容許（%g mm），鏡頭每次一動就會掃。請改成 %g mm'%(x,round(b,4),n),dict(amlook=n)))
        elif x>AM_WARN+1e-9: r.append(('「停下後掃一次」的 %g mm 太大，目標小移動後不掃，對焦框容易白。請改成 %g mm（最多 %g）'%(x,max(AM_LOOK,round(b+0.0149,2)),AM_WARN),dict(amlook=max(AM_LOOK,round(b+0.0149,2)))))
    w=wide_of(p); top=max(w); far=top>STOP_TOL+1e-9; g=lambda x:('%.4f'%x).rstrip('0')
    if u==2:
        b=p['naftol']/100.0
        if b<=top+1e-9:
            n=math.ceil(top*150-1e-6); t='連續對焦容許 %g（%s mm）沒有大於停止容許 ±%s mm，鏡頭停好後機身可能又要求修正，一直微動。請把連續對焦容許改成 %d'%(p['naftol'],g(b),g(top),n)
            if far: t+='，或取消「先嚴後寬」' if b<=WIDE_MIN+1e-9 else '，或把放寬後的停止容許改成 %s mm'%g(min(b/1.5,top) if b/1.5>=WIDE_MIN else WIDE_MIN)
            r.append((t,dict(naftol=float(n))))
            if p.get('pd') and not p.get('pdph') and p['pdmm']<=n/100.0+1e-9: r=[(r[-1][0]+'，並把「對比優先」的範圍改成 %g mm'%round(n*0.015+0.0049,2),dict(naftol=float(n),pdmm=round(n*0.015+0.0049,2)))]
    else:
        a=p['tol']/100.0
        if a>STOP_TOL+1e-9: r.append(('到位容許 %d（%s mm）大於停止容許 ±%s mm，小修正不會出發，停得準也用不上。請把到位容許改成 1（最多 2）'%(p['tol'],g(a),g(STOP_TOL)),dict(tol=1)))
    return r
NAF_IDS=[0x22,0x2E,0x2F]           # position / distance queries and the row index: answered by this code only
NAF_DEF=dict(nafwait=10,naftol=3.0,nafnear=35,nafap=0x08,naffirst=0.7,nafkeep=False,widen=False,wide=WIDE_DEF,pd=False,pdmm=PD_MM,pdsec=PD_SEC,pdph=False,amode=0,amlook=AM_LOOK,afsx=False)         # nafnear: for the steadier AF of the adapter declarations as well
NAF_FORCE=dict(ea9=True,soft=True,natspeed=True,natnow=False,unit=False,donems=0,tol=1,kd=650,pid=True,scanpwm=5040,dsspeed=True,dsabsorb=True,drivescan=True,rechist=True,posfix=True,optfile=True)
# >>> native_af code (written by native_af/build_blob.py)
NAF_SYM=dict(tick=0x08023984,photo=0x08023D68,favg=0x08027E7C,fpos=0x08027EBC,frep=0x08027FE4,mstall=0x0802804C,mpid=0x08028E18,vdpos=0x08028E4C,q05=0x08029700,q06=0x08029250,fix3b=0x0802972C)
NAF_CODE=(
    '__eW0lK3((viM>klCn`A2`h-d03$ysp1%emN<#wi08*++n7^|4<N{CdAR?H*fU*>5h`&$t+;EIS8qgC)03-tSd2&Pe1WS`b`_Z6F)A$G_Pw*fk!}zEn8f6e7gZM%q8DOLJ;8T<MGB61%h`#_MPw*fll}d#8H!#xp'
    '2o==$s8LEA6Dm2`vh{y|DZc<B6d}a;pdp0#H6SRzA!SeSAS67$vitG!0s8_`#Q3NYhe?P`D8B(B03|W_0&Af{75awt`O#1CASMAi*7&3m0rAuXWB>&5AS3}XrGVD>ph15uoWB7y#`vH?0XhNje*x{%Pw*fj!uX^S'
    'aY~Z-QXn$9bV?C;8M%>p3AxgFGO=z-()b7!Pw*fj!s)&dPw*fjlK3?dA+cyl(f9}z!uT8$Xi5=y8M%>p3AxgFGO=Px()b7!Pw*fj!uTu`Pw*fmmH4be04zSyUrCYp@*o2$3D8+e)%g5U()b7^QX5Y8U?r+T1ldpU'
    'AR+)Ig805tk@)f;11eAOAR<8Ui+}(jqWH8D!uZS*NlKFVQXtZ~OiB`X0`UI_s<}__AR@B(&Qbs^0PvWANKUr+&=85T6e$4mk$|@N&=8{d&T<v{f$^gF%o0FKlKAo<11cHOPw*fjlK3<rqPaCmk@!*|0xA#DIZBfF'
    '#83h)3emFo)KIbbU=XdciL#AC1iyi@qWIJhGD;XTGWZiPd$A)km_iKMEJ~92@*o2$2hb!+lK4>|1u6p304x~47)BsVv-n^jlCpwA2hdOOAR?0ZM<Eiqg0iFdU?7wDQ6L2>Pw*fi0nq>~UC{s|f%rNw6HAl$QZNH6'
    '9=}iUAR_=GT5%Oillby511nGPAS6KWgn$7fg!nWt03(F>z%qpRM=|)l2uafT{8G{Q2o*^i3{9y*guehGqWH8DZ07*K00aOaP(emF01yBm+6Dk1?gjuL022Tp0096X00sac+&BUVpoReePw*fjviQsr04YE8aIZ5-'
    'jd=hqfAnjw$$0_r{{;XkfAnRqE=kh({9@7g2o;GNN%lZSu|kNyqWH{GSLc!VIv|3(llW6W04$x*gZNV*0V9F<Ixr$j)A$HA!T2ySAWIvHTLuZ#9ZOH}AR^QF2sP69Fd>^7lPiVUPw*fk0wRO>Iv^NJv-p}Yo3a2a'
    'fAo5<Pw*fjg7`Wx6H5UigZNV*aOVLk+Ry?jfAnmx>F1RAG%x@wKlFdE03(F>G%x}1%lZmSv-r?3o3evKl)nHY0V9O?Mlo*Z022Tp01yBm00aU+00jUb00aOa00sacE$R19rc0+vllY|oPw*fkz_J-=kwQT5{(z%R'
    'mH1j904hSzllU|-04qMwpG%YYQ4j?w1JINBQ7{K9HPH$v6VMwd5ztTYAS09b8Z%?F3n&WEpz#?4+p-)hCD@coBKiaK+y_AMX@O7hAR_@HgZLUFk4n<`2qnY#6e9{KK=53FPw*fkllU7W04hN6!hnNHlK7?&|0zK5'
    'ynvGUryvprK=HSL*Wdvt3D5^92ha*A2had20Pxd*7AQdQ(0~9Y2H;QdAS09bJYxVp7{37~Pw*fk3MiBKKa*ejhWbg-llVe&06!SN0VfJ5llVh}LeZ1>tRes^KGBo-QbTmHllY(`04h1rX-d=hoHNq+2u0)?XG@$y'
    'jK2UR0VGfGAS>JWI3od)0q`990h&Cs0V9j}QZoP}i}<56TuamV2sO+2oHJTW)A$G#Pw*fk!}xF!gZMn79<hV?Ka<1wI3t&_Pw*fk0V0F=LL-CtLxT$704KQT03^`o0VK}nR_X@>-_eWsJVOB}S<z4MAR~kL8v~>D'
    '*i)1Ep&%$KI@y!>uOJU92iTMNuplD2llZX!05}-G0U%HCAR_=GgZQihgZRKAgZQ%|qxiHUgZQo@gZQl?!}!c1@VTS)*i)1EsxTM^7}Zbk08^9rG9Uu*{Q`sdG9Z)qGav%+p8|vUGa!@rG#~=-?*fDPG#~@8z3A|d'
    '03goiPw)U!llU?qLhu3tgZMHallU_rLhxV$gZMKbllU|sLhuj*<>v<|fAkrz6ibu%rZ5=?-_=j>AR_@HgZQi>+2;r-YSB;dAS09btRes^(b1FmH!v$iPw)UzllW*bcr#l8*|Hl7g7}vZg7}y)Z}1BP11kgZ0Ra!#'
    '3r6|p00jUbP(emF+&BUV00aOa0e}Dy01yBm-;)FY1MvV;03x|5gZQT)3r6G7y-5>B3V29(0`UM+0y7dTg7}vJ0r3I>^wCf708^FtVjzR~q#%{}V<3b0r685~WFUk1rXWx7AR?0ZHz27P1?xfrk@#{DgZQfumH1^4'
    'gZQlwviN)ulK6ZegZQ~13JQbxx*(PKW*~$3>>zCC8z?~V!iJ$sllWFJ04sm=WUo)~AS09btRes^KlEL%llV6<1?xitv-m_HllVjsmrD`~gZQQpgZQT)gZQWrgZQZ+N#~MFllY-<llY=AN9qG7r|}j8Vk<xPKCe&k'
    '015*?R7O@t6Ch9UASs7J0P?Ybhf9<A@-PD{FVKWalK8MNPw*fi1Mmm~f%vX66R`m!f%vU5lK8MN6YxO~Pw*fk0Pq%plK8L?llVg;PX++-3V{eJ0@wjEgZM)uPw*fkllVFz6Doqga!S(p2qnY#03%QIfO4bwIw5RJ'
    'llZVO1Moou0V@j8Yf2G#Ik}N}DY?>l8o5vKAR>bJq%%+OAS09bLvsQzP}yKglK8M7PzFoXUP_Yq@*o2$M$lSHlK4^}04hPzTS^jm04hDvllV2jyzv1KIMI{%Jt3;IllV0Okh@b#)A;xj()b7^QW`||AYqC^DB0O;'
    'gZNUz)A*FbgZQHZq3a9)04TV>Kteny*uP;$llZ3t)A*1h!}yRBSg}$X04lh@QbGVAJSv0urvpIq%7BCTrUN}o)A$G_Pw*fk!}y#dy72%HK=90fHcONE@-PD{K=74=GD{XT<gx%FgZQC9gZQE#f#v}509>5-pe50='
    '96HjnE-F9vc&;r=1M30~p7=vB04qQAaIOIB0|-Y&|MY9FE-4MrH`pI3InW2#0xCAqBStVr21Xo4Kt?9#A}ROLnfSD@ocN&yocN+8yYT}Lz_QY^?ASo+0w4?VAR;0ug7~%&EYYC${&0X0u=U)3sJ~D2+;AZ3;BW!('
    'MfeNx0Rm6zOA8C}AS-~fiTJc2tN6MA%;zsD9MC)|$k7V%0Sd?G1(*T|00aOa00jUb0096X01yBm022Tp)RzJXu=U_?1lj@c`S<|!fKb-w03iD3ocN(7iTJP}ocN+8iTJS~q~`)EKlb>p03!3|llU4VQn5Bl)A$rK'
    '()b7^(;7$eFH)02fA;sTPw*fjlK46?$16Yf@U8(fmH1i^+p>cAIxzq#0Ps46lK3<s04f0RFoh2*fArt3Pw*fkllVI!gZMll0PueQ)#j7<rXvC>oWB7wgZQQ+981&q2qjPOAS1*0v?D0z8B3G+urL$wK@S+v2Jrw>'
    'llY)D94ivg0xt{LPw*fkllZI>llVU&dAXDLr88r(0V)L9Pw*fk0V0F=LL&z809F7a2KBUN8Q=pd_t^zYPw*fj)A$HA()jQqn;HX3lS1a_01yBm00jUbKtc}y@>~P)08!Gif%vl}0W+gQ_R&x9AS1a>llZJM04qT7'
    'Qi7KFw}7=t2=E68xbX%L1;4XPllUrd1Sh`$0PtS^k@&MPPw*fn9V@o@%pySWVS!O2Bl-yQ*#|_`miV<Yrbz)a+p+>HhWNEIguekJhWNBHPw*fn03)XO&N8O>&@#C301p80@_>=}v@ntQwGcz<0V5l-dqcDJ`cIij'
    'sJ~D2`a_FCpzDGFxW5ZV7(@UnK=9*$04N07miV+H04f0R+<=Wr*|Nj)2P1;`v=D;$wJ?(Sw=e_n_ya@m1OtNjw=hreAR_=GllZI>gZM@v04YH57=nOGlK8VAJSqjzfJzd00V)B}llVIjPw*fhkoY`c0Pqg}F|h$7'
    'fcQHQfcQLMfcUpEb4rr<voIYi8_|;Zw=hreAR!a*2M-Lt0V4n-f%r)<lK8YRlK8bCL+Sz}qxFDOv-SFKsJ~D2`eP&N<8z_-N-!Ws0q{Wk1t<hY4bfmrllZeR9V-aYPw*fkllVy>8nLtZN+84dlp{~@AR&?XtTL;+'
    '1uQesRZ5chvoIYiF42<sw=i1=D$!L-llW3FGqaNTv@nwRwID<40wYmMviQ&-qxFDLlCr|<paK9YxW7_D1S%8U0U{_Uf%r)vf%v#0$iEyrK}w<cN&wiu95dOn!}A9tg7~x$g7~#CJ4=)JvmiVwfAsdPllZnU9|k}5'
    '@vTqrAR{?SllV6<viM*S7&D2oHTV-S1F<7BnL>Z`;jJ@BviM*yu=vmro3e?r13QaCKlj$Hu=vn0o3f(#U@%YcAR_@HgZM`w%H@&xv@ntQwE#ov03ZPHN&QdoAS09bz9NFLv-!j#1Uj(mf)54Tv-!p{1T(PfgAWAV'
    'Pw*fk03w6<z9Il3Pw*fkkV2#Q%pwQcllZhEBDuiv0s@i{qxjAu5K9b7v-n^zo3fh#gF>jk14bk2<8uS`fKl7Bg7~yB!Se?rg7~#ClK8hU1Mv6*^X34*00jUb00ICY0E7Sk022Tp00aOa00sack@&MPA1grc#()4L'
    'rufb>rueink@&PQ+Xr0Lk@&bUk@&eFL+Sz}n*c}l|8kQ;sJ|0N*s{a(2P1*_xB!9pxiFFVx-gOWy8uJ#03(|KlR~J!6Gqyy!}A9tf%v*0f%v;Hk@&wbk@&y>L+St^0Pw{8gG<Kv<N~w!U@)7qn*f7CsJ{b7BkJRG'
    '1NDGX+p>Z9zc9k{2P1*_z%Y7CllZqFllZqV83qFIe*$jRc1x4^Di8ti{{sLiXV3&IsJ{dwQ$u9Xn*e_+sK0+BZA#m+d**FRk@&YDllUqCk@&PQ9|zL1z_L!%k@&YT9tKL)k@&PQ0`PwV1Mmj}68ix11}jhMLIN_;'
    'k@&hWk@&k1L+Sw|qxFJQ8ao<96S7b6AR<^vqWIV{k@&bUk@&d)L+St^0PtY^0QG=V!}A9tz_Nk(xB!9pxiFFVx-gOWy8uJ#03ZPHPy7J&fK$Ws2P43;f%v)rf%v;HmFJQ8xG<6Uxe!C@0VAXJf>Rnhn;ILk%jZE$'
    '$>#whnCAf_oad4FvoJg>fAkry03)XO&N8O>v@$3oruft{59XHmvoIYifAkBkmiV_Y1Mmj}11o>@1g@6&v;da)wJ<>H10b;V;BUY7`mF%)_5CPIv-n^zo3fh#m_n$(7)BuK;BWx-fK$Ws2P43;hWNAqhWNEGmiV_Y'
    '1Mv6*hWNKI-Q^KR@Z}mwk@!+D04sm=Wvm-Y6L<hCfAnCiPw*fkllVpfNU?+XMxn9zU;u!!fB*pSzyAbAP~?;NH4y+Q0Pxm;llV0t0V*5OllVgs0x1{R)A(Qk+H4XU04lh@QbG(W4&4DUgZM)c;pYIq00aOa00jUb'
    '00ICY8T|kM022TpPw*fk)A(!w04P87C9JPW)A(p%(f9}@k{gghKlU7~mH1j9nz57k8Y4=v(f9}@)A$rK(;7$eFH)02fA$QlPw*fkllVF@04sm=1*}i-AR_=GgZMQellZJ6lDU)kO(8rg4$+hNvLXX23fY%R)A)EX'
    '()b7^(;7tfAYzk3KlbXYPw*fkllVL%qOp_sO(7pD5YYi5gZMrp)A(Q^!}v5KllVO&GP#rZKqCk$oWB7wgZMxrPw*fk03w6<JtF}kgZQu_fJ&42HbK((2qnY#^deM6FxY%cPw*fi)A$HA!T4}70Ps-zcuSM`vmhTT'
    '1JRTCv@qTWDb!E!AR&?Xs529>0V9F<r!xQ}f%vF10V9F<MKb{KyZe#&tTF&AfApBEX-kv%voIekfAo^80PrOJ|M!l&3h^K!3h@9_lK4#_gZQ&03h@C7!RL|qtTG$90Py<$|Mz^m0q`*R04Vp-|MzygllZIx04PB4'
    'w}4hjk@&C>O$H;>llZ_g1S=oWlX>g8QA^u-)45SgllaCk1MvR>qq$2<)A$G#Pw*fk)A(>vNgG1)5Ot|S2-(y4WC4TtHz9-gz#_x=%p&sUK}(bPurOH$0P%=`Pw*fjlK8+911S>GJWHK<eYx9tYq>j1llaCkOSv{n'
    '()e&8)A$HAn;J**FjA93VAxOaASIRfvocy90V-$MElSn+{8G~R2qjV*E={UJUfBaF2)_X%Pw*fj03iV@g7~u%g80A^4$vk^vG~w1o3aEe2-&gt&@i(2)*_p-2s4vH|Mvc>Pw*fnw)x-^q4l(L04un^TS8DP%)eSB'
    '03-nLBmA)Sf`1&{miWH{7EJ)~0|Eu>LIOh^viNd9q3eVK04lh@QbOCZP%4J_zcL8i1MmX_1?xiv0x-4sazKXozXDJ2AR_=GgZMWgpa62_0VA*H01yBm00jUb022Tp00saca1j9j)RzJXPw*fkllV6w04hK9v#L}|'
    'k$C_qfAp@Z(s=+XfAp%VllVCy04jg<rK(O!lK93T04jg<pQ_NgllU|ty1A41LL;KNNJ^6Uupkl#0@RcE!ZKsIMN3ccAR^QF2sP69_#&GcO!7}MlR|&?gQ`#PASD1Jh4?oy)#+F=mH0FP04NN<5JnhA0Px`bmH4bO'
    '1V#WWfAnsumH0F<04sm=X{y!u<T3y&zQ0>Sn-Hb=&NBb^U%D(xlK7!86f4=XfA-_3Pw*fkllZIx04P87+^CZHu>erHlK8M70V*5WBTAC^G%$nkKm&sKG%z12fA-6$97~h<x*#tqfAqzuPw*fjllZ$3g7~lyllZ(a'
    'g7~p8|M$7LllVX&g75(V0V;#|Kmg*=+UEl+fAr0&|M$+i11tac$+`q6KlEFv11PxAJ1Bqjpr{8+llY`CPw*fj0W*U5K`{UKmbd`F022Tp00sac00jUb01yBm00ICY4NH^wGB61%h`#_MBPbBv3Q7X&LjwvSnu{Yi'
    '0s8>+WFP?h0x+`s@$yhZu>14ya7O?ja7O^Y00aOa+&BUVFtq_91V&HrASD1Gib4R{Fum3Iq%j*Cn;HY~e*@GrTL1&`AR_@Xn}`@h?&kmiPw*fkaJAF;pdkS&6Gk|{0VA10D8Cs-Ll~MuIKNOD|M%AaB1^OQVlY4f'
    '0qcPQo3gO`@$m*G03d@x3fw@k0XqgFQ$qvs08_L0>H>hW00D5l2KxZ=0`UM;wD{~&t+KJ}g&!8$0Wjw00`UM+wD{^mviR%*v-s*VfU=~ro3f$nfDi!dfB;(nko)uS!0QAM-RA%(+t32>08<1rv-s))fU*E6;L)`B'
    '>H^N^00aOa4@=Yd2qjPOAS2WG7!gt$fEv^I6d}|25HX<g5<pNxC?b&i^6(f$0QCTHfD*9v`fsSePxSg=AnM?7a7O^Y01yBmPw*fkllZ<O60x)S!~$?fZ}2Aoa7O?DaJ5hHASD$})%XY_*7yiDwfM|Jn;NtG@$(cb'
    'ioe$Q2o(eS0U-e+ghIvm2ont2BSeEjsJ{b7o3c;vAR-tVqWH`*7{37^aJ}OigF*w_qe7^^BS!D%14ixV01yBm5Vb!`)A$G_Pw*fkllVjs04Yw;J4p$60r39-04Ye(llVOm04YS!)A-C2HcU|(p+ZmaAR&mqgZNMb'
    'k@!$EQ@O$T%p(Ca+p<saARz)Pf%s4}2iXDO2rKm2Pw*fkllV*%F|$wbAS09bLl78m0x6uo0WpL4LlD_+nP$W38v>K~LjVIP6VXx{A4!Tr57+=AgZM)rllVd)0_#Eo6Dm*Yq5+n_1tNp^LJ))aLLd;mllVgu04dba'
    '6iJczrx01OllZI>L9r4^k@&C>3<t>6llZPO04v1NPw*fk0U^WqOcMYh!|CD?5Fvy3Q4>$_|1rb(*dxREgcGvo01yBm022Tp;FAOZKMex_+&BUV00jUbPw*fkllV0t0V)i?*lg4I2mx?M2uh&!f>RnhviM*C6Y(ey'
    'fU*SJm_n$(7)F2qa7S<OCjk2A00aOaPw*fk03w6<Ng#vxyds16x+0_a&?2MwwjzW0xFUo2M<IjwHzA|=I3a`hJRpPkJ0NgJ@U>6yAR^UllK4nqLmL1q)V~5G0VJ-m6iF9u(f9}z$r}?-xk3%tgX-gPq3h#uWGM&S'
    'ra}<V6YGNmNWTX&1?%GgPw*fk2ug$aNI=r~2qhY3!}x>%@V%1wLNE_2oWB7xg7`u(?B@W#01yBm?@0mx5VaFa7<o_dAR|ojP%@MFp%at%L^DD|aj_0e2rC5p0PqCZPw*fl0W*a7L^Fay0oVb#5JnKa8?gZ^1JMRZ'
    '@aG0d?&k<A^w<za>gNEz+&BUVpoRee;FAOZKn()`Pw*fk03yTb&LV^Opd-WhBqM|PMInRuK_P?qJt3p`J|Uy{G$Et-ULkNt2(|zB=l@UeAR_=G0U?9<8Y6@FN+E;zNg;#yuM&g!QX_--p(CUCq9cR&K_jF1LL-Ct'
    'r6Z&GrXz#+s3Qoy03#VjgF*t)k^A%Ta7P32!~#+P0`VXs0W-4s1|Shc@aF&k6G>0-AR^M~STGQ^k@%WGz#8PSk@%Z1k@=et04WyQlK3YRnX!QC;Bler;Bm3*gbxhd2T9WS93#>A2o;JN1xW+&e*;THnnIYr03Z;('
    '+&BUV01yBmpoRee5VimJY5h2}u=;@W!|@*k4lLEb5j(^25d)Y&*gyv&03!hV0P(T$0AEk)LjzChkuW5`L+}9u$O{2F@zDe8#1H{6KoI^ou=U_?sJ~D2;9wx?;BXMVPxRnm`{w`vE$R3}Pw*fk)A*<%!}u5>)A*n<'
    'XDbWX6d?d0|Mz7503`qdPw*fk!|6l?z3BLZ043k}sDN+q7zQjx1t)L-1R*jo|MxikxcFiaiL%20Pw)l_0U!Z6v-|h+3Ht!@h(ZGK09+c|0`UM)1Te7p>Jo{v;kmr{>N1<M8vz6R22}z!8!j9~+0hy!AObA{ko)uS'
    'LGs#TmHYGc!sopB?BXB#j{dXjjvw9H0Wj6)0`UM+y!h%8viR)6u=wgCANq{^iL#Qiqw9<l1M7nWQUH_t^7F&%0Ta;Y00aOa8B3G+@-PD{1<@Ewv-n^DfU*cUa7Rz@AS09bz9JH_v-!pXa7UB)H!u-O7&9{X6EF@+'
    'i?Oo!U;r{Rl`DX<58aqTsJ|FSviM*yo3aQn2s@ZUsJ|FSa7VKEU;u!!^5>Qy@aF)(0096X00aOa+&BUV__YT{PxRb&03@Xu1?$yyZ4f9%|MwdIxI&D-Y#c5|v_kURPw*fkllZJME4c<rviM*yo3f)q0o|Yg_`S0D'
    'U;u!!fB^aD00aOaE$R4A%1V;>xG<9Vxe!C@0VA{ZfK^DpqxSuElK8qXlK8tIL+Sz}v-N;kNWY`@{duhrPwJ@&O+~0iPw*fsxWC9oO+~6ksK3fa|M$TCyZFp<$LpX0|MznLv`drtv@qVX1Mmj}1}g+cAJI)kw7&o)'
    '0VSLGz5)jD2nndWwDp32GTpiH01p+=wCh0+h(?M=65Ijt3Ijt$xW7Y2$14@xqe7^^BS!E$(BMr)tiJ#y0VUq&04?m$q45d=Qbnl0QbrQ-C=Y=0yMO^8Z}2ArPw*fj1M%<#qWHuz0VAUL#zKPlzA^<y|M#f;14g;='
    '01p+=Pw*fj0P!3OlK8$N04fx}0!9ELB1E$5K@ZHo0VMz>p+d~Rq469Dr12aGPw*fj03hG^2*QH+y#k{6$^x?a*aBch7{8+U$N~T@0PvoGPw*fj3OSPaz9LaYsJ~H01MwFO04jUXYBOO)1KXKGsJ|ITj7D-xv-n^z'
    '1n~$0o3ffhsJ|LUBI@FDyzv_kqVXI8Pw*fiX59cIq4?4=Pw*foPxcu@xB18tr}*5$j76vT-ZC88r11^|nL-%a0r3t4R3M}43<E<$U>d;j{s8bOsK4+a6ezgA6d<$v@bkzksK3Y~C@Z+XC?lu%$}%kK>~jGjPw*fh'
    '0`-7mfcU%;03m?*yAqNBN=XCtfMd|In*hS|2O@#^xBvhxf%v%~+Oos*2P1*_x*!Jd@CJeSyD$vD0wV?^9z#GQf%vpwf%vyDz3BLlr19_rlR~J!6Gj0b9V>tLJ+D3I10$6C^Yeh`%<&upo3f$!(lP)ml+ZIsu=vmb'
    'fU*N9j@SS%jM1U^%rc4R0r3g~LPZ1Hx$yuG2)~d<C`beGi~_LuU;sizfU*SKpz$06LPe;*LPk&UAS3`Fr1;VTx$yuGBGI(@$O0TsxI!J!2^s(?xW7q43@I1f5gNepngEO_sK1OL6et1l4gpW_R0p`f6d-v+k^AuR'
    '$SJ75$RQ{xxW6bNr1;7bPw*fi04uD&03awJq4?ASK=S7>q4?Y)q4?ec1KSicPw@XSV&@zq`sV<@00jUb8T|kM00aOa00sac7)p}(QXm6Hg1Hw;5_kge{{ULKPw*fjlK3?cF|pEYni>EqxW7_D1}Yid4@w;&g7~u#'
    '1NDGW*s{U%2O)y^v;czmwGaRyg7~)(g7~%&Pw*fj1t6mMN-zN<g7`@=a7O^Y00aOa022Tp00jUb2(|zB#s5gLPw*fk03w6<JRpPkJ0Jlfqxd)>2)zIRaJ868m`;}Xzc7~gz#y^sU;t0>ARz!Gf%v3Dk@&1a+p^NK'
    'fU*EAK=9{)miV|pjY^jIxiHcA<WfZH10<68x-gRXyAYE2w;)660V7ZFAR%NKNWTL#03hock@!Mmq4>-KNWTL!0U)Fhn-Bu<e*%H{HvvAmk@%$pAhD77KLG$Z7{37^0_(y8?<zp^oq!4<vitG!Rw}5!RwB`|Pw*fn'
    '04PB4lYoZ!y%HQDN<&s5vitG!0`Uj|Pw*fjviZnjX-bwt63{9hxW5B3#_OU204lh@QbHao2;6cVltQNQ1p?T=v>lT|sK2ux04RFUPw*fjlK4C$04fZ>2_g<6B1BhAwD@2^2P&kpZQUF^ltQS#6h;6jY0yvbAR?0Z'
    'JR<-q48I8`4kl0VASFQZ=Q5@E-Xi}Zh4{Q8n;TE?00O1>+(L!;yCS9d(jo=b!|@0LC@QGGC?b-w04SyS)FKSO5+VvBAw-ixrTB;uKi!)e8?sOEAR?neqWFq21oePnsJ|mdqV?EPi2wujfMdwAn*hP{2O)y^xB!Cq'
    'xe(d1!}A9tg7~@+g7~{IlK8YR1Mu(zL+}Cvg7~yBKqG?qw=i(M7$RopA1bK79wCPKy%NFe!2yW?RwA+c^6>;QXy*<hisuL<ljja5o96%{zvn~h0wb3AxFDAJxj>`!fKx*11R@$l0y2^i2Qq>}sJ{Y6BI@FDq4<a)'
    'miW3LmiW6sLh1w}n;HT$n-BpzgF>jk14bk2<8z_-j4=s2gF>jk14bk2<8z_-iZKRD!T6Xl0V9F<H!-s300aOa00jUb8T|kMpN0Vd5VamlllZqFllZp~NwNSb0`PwVDcYm;Ky#D$DgXfR{{s-S5G$y^5F=AVC@T=%'
    '5=)c#xB!#*xj;bb1R$U&8r+lkx&V{-yD&iN10$d-65IeOyT1xcllUqy0VCV8T0<x*1Ka^15WN8--RA>KC?bRSw;=ZC03h|}00jUb00ICYE$Q%2kFc#vtx5xs)A$IblKAo<11bRU0)f-`2vr01Kyw>-04rkAPw*fk'
    'llV1Z06rMM0VbnJkodE3Pw*fjA1~7Qa52*Od=dPzQPGh2w6GiS0Sg<@lK8B0053rB6M>NUxFC@Dxxhl|3?j1i$bSIy41tjNy0DP=yC6&I0xP@q$bZbgPw)T>Pw)W?Pw*fjlK2_}04PB4`+(~jPw*fhkoZL*0xCf8'
    'W`dCTJOLoNNAfUGgF*oEUV^*v01p803V~1XARy5Acroi5Ik8$A04lh@QbMxp(GS4#`G8OGAR@x}d@%th_TT{~q30YdK=8|elK89wV7Zd`voZlI2+?p$8+ZXLhQ9+Ng7~vCqWH`LPw*fkllV0u04h|`llUbw04o%~'
    '0wDn*Pw*fkllU}2gZM=e!}xGf)A(Q!04#XX04P+^llZ_A0Vz<?04h$=llZd|llVd-04YN7P=J&8KM?>a0`N<K04iD0Q%aKfupkx(1JslF!ZH9WP|*S@PS^n=O-qyburM441=LUQAS09b!ZH9WKhaO{AS09b!4d!|'
    'InaW!MM(*GDY?`55Hmzc>l%wf4cSldAR`1KgZRKA6W{_NuIJPE5HmhW>l%wf3)oNaAR$TiKS0s=_%iDngF+bC10#X>z%nySllZq#llZeR9V_j!2GIrZ2L(|h>p<KG0r97TPw*fk03w6<MIZy1FW>+w&C%xPPw*fk'
    '03y@)WD&#o%p!yMz#>oZAR_=GgZMQeqxIlZllW3FQ@I{X8+bdp|Myt=KpFrjxW7O`7%0fy2uA<+2mJsj!_ZIgAR_@HgZMci10sX?HzEHhxzG==z3A|dPw)W?0OwEe01N%*lK4e20xJd4yYT=I0?+{?g7`HtPw*fj'
    '03(9<MKOZ-8Z*N9cv11@01yBm0096X00jUb022TpFINQsAE5^T0V9C;H8B7uPw*fi03(t3uOh+ta8ZHyMKKz&f%va7!T9h}k@&1)04_oBcZbpV{4&A#{8H;0NcOk_lR_2Q|M&R#Pxcu@q4>x$rc0st-~xg8!D7Mq'
    '5L1)*urLGg2?JOjLqbDAf%w8Q9V}1qAR`pN0U`n-JS>Cwz#>5KhJgVhgZRNB0wRO>vm%#BPw*fkkocM)!}x$v!}xen8nKZ1n;-xx0o%j)98&-ygZM}wgZM=tgZMom5F(@aLLiX%TOa_ETCtP(LL+*)g-Vk6upki!'
    '1Jq8rlla0iGr3RjAR_=GgZNM*gZNA%Pw*fkyYT=IK=7l4llV#@3bCX3O0fVgO3?tD04qn(Pw*fkllVd-I=OR7lK8M75(hohlla0i)3Z<TAS09bQX{IfllZ42lDm`ms3S75)A+D6O!81N>l%|n4B1ccAR}i<)A+O_'
    '!}zRIsv3$yguehHgZQQ+Pw*fkVM&wtrX$n%tOLXNuu}r?0|HU_A`mJXib7BD0Rq7AgoA_lup)!_ry~F&gZN1ygZQW;Pw*fiR7lbIgfZ$GvitDz0Q&+n!T5wRk@!h5nnF6in;P4)03(6;NihH}0Pu-}A1nsY(fITt'
    'O!81Msv3$y2H6NJp1)7<AR+-Xg7`@>Pw*fkllVy?!}#=41u8)D)`OGyLNhD5H%pWFurM130P)R(Pw*fkllU|tqPc_kCnJOSBqJaqgZM%rllVU&0U?9<G!XzQ0Pz2Vv-yqzPw*fk!}wqU0Gs2nPw*fkllVd-Lb)VL'
    'lK8M75(g607P*u7!ZLHQPw*fkllW32O0m=UoFgGgsv3$yoWIlfkR!wRU?ETNAS09bH6aSQ!}w@X8cM_XY#{(5gZMrngZM-t4&zVoASajjtO8KE-}p4ZocOT79PmL81JIZFLvsQzAlO>5NAfUIlR_KW|MzJ4Pw*fk'
    '03w6<Kp~RmmbnN@^5+1*00jUb+&BUVKtc}y)RzJXAfX2Ue}o<Y;FAOZz|;W%Pw*fkllV0u04hK9c&@wg01rR(bgt9*cp-XAsv4R?fA(#zIk8h304un^TSBwz(GUOjWUf!}AS1*0d?AzgJR=gZ04YE8TCS7$JRtxo'
    'fAn3gllVX(11dlEP_9t9X-Sdzun-aOK@SAbllVh30xLiEM6OTpAR_@XgZMxp|Mv{|JLVrO57E2v01pV!T}c5VgZRNBk@&O_$p?S+aIR1AAR_=GYvuqV9V~<Rvm$@=vaOT&MH88^gZM=wQA(2dw;&Sm2LTJwv-nCN'
    ')A*1B5*h$1xW7_DFe=EugZN1iPw*fk0V0F=r6ZI0s3StL03w6<KOuwopd*9$G$Dids3Sp3KT1JK)A$GllK8hkk@#CM<gx%O0Puo<Pw*fkllVe&N4b*tupkl#c+?)blla0i04sCQ1n>t0Q6u9(-v@2gPw*fkllVO$'
    '0V)O9)A%eSE>D6Qx<XyqPw*fk0V0F=JR<-i!}urzgZL*Sqxd8vPw*fk)A-CH04h(>04xCT41xal&;A}tlK8YRlK8bC1}sDB0wV;!9ZHh;Dj*xO48PK{0U`qX0{~C(AS09bJ|h4s0PysH03w6<J|olV&BCDT3<DEH'
    '04{^-<9Da)<98IlJS1c!r$WfTtm^^*Pw*fjr$WfT03*WqI5Pnw!uT))g7`l(5a0m6ZxI0i00jUb01yBm+&BUVpoRee00ICYllVL{04u4{bxU?g)A$Hwk@%WGkodQ7|FQrq0PyU9k@=e-k@%Z104l)p<$zD{AR?0Z'
    'G{L;_01p80-GGw#B*VP%01p80*MO4vM8UlA01rU$(SVZpLc_fA01ph&kod3w00#i^$AFUftO6jplK8?R04f0Rzkmnu2M19i`aseLK=HVMPw*fh-}qR;(D)o94EqD~vKpE~0P?JW051UWmVo~EGyYCWlK8YRlK8bC'
    '1}{VE0wV;!OG=XXDj*xO48PK{0U`qX0{~C(AR^NEU@^cNfa>6Pr|aN%x9fxtc-;UflK3Wb)V~5C0U(D$2GP>^AR|ojPdBm}x<Yx`Pw*fjg7_u_!uTL#Pw*fjlK3?dDX{<{g7`HN0U?6;B@;4AlK4^}in%dL5_odC'
    'Pw*fjlK3?cNwLyw(Ha0LxW7q43@O~d0x}}-0|QU+AR+-FqWDTMg7`@gqV?EP1NDGW+p>cAv@pT*2P1;`wJ?(Sw=e_n_ydCYw=e^kf8?|HN&p1s)A%?e04hK9Ij;~zu=V<HsJ~D2`d}dH;BWyVqxebygZN1x3`+p@'
    'fKtNq2O_|-gZQ)ngZQ-|llZqF0`T|(gZQ@~8t1V1N&tH203m|-CKH$E01yBm00jUbpoRee00ICY00aOa022TpPw*fk03w6<CL^y(llV0OlK8hE(y{<3K=6}*llUcL06rMM0VV(-gZL!_04z_?k@=ed04Ph^llU|N'
    '04PV$llUY904PJyllVddSh=1^kod3w2M0UUllZIx7`c=9!ZH9WG|&?82M27>0`LU`1S>7k{`XM*lS-2Kv@nwRwIBvBL+Sz}1iz3<lK3hh8?p?)(y{>}0{a61Pw*fk)A(R9MzO#e04TV>KtizVgb&oe0VV(@Pw*fk'
    '0V0F=CnJMOgZL$5()b7^!}uH{Pw*fk03w6<zaoS9H6fGuJt4;`oWB7wgZMom0V0F=L?M&-G$C5Mk@#C6(y^2HLL*YSa7vQ+upkfz64aCUtRfP*lla0iW3f;0AS09bJs|-q2GP^_EHi3K>l%|nfA(psPw*fk03w6<'
    'KOz73V!Ht*Z|6_&AS1K*N&uzjllVO$1uB2`R;$zafFWK<sv3$yfA&wS03w6<KOuwoG$Et-ULpVYM!SRfs3U{;pd*9$G$F(3S^)qegZMrngZM-tgZL*SgZLyP!}vHO)A*1h!}wq!Pw*fk03w6<B_osgH6Z{hK=7u8'
    'gZQ!{03!hKvb`THc+fvdk@&SBk@&U{Lh1n`60!g))V~5D0U=NDARtWgP&d%{^dhPnx<Uuo11Sa2kod7811coYkwPNS4J%LZAR?T<0W*U5NihJMlK4ph04r0_lK4V104q(=C`*(0urMD7O4O40!ZH9W6u$-|3L}_8'
    'Pw*fj%)bC50V9I=urg2ZAS09bH6g?J^iqTPu@aK8llZ73dbyMMG$CTKllV;`A1VmY)9G3vsv3$y1Je<)0V0F=MI%q}AS09bup&CM0V0F=MI-+A<NQzXAS09btTF&AfAn*%A1r_LaIObSllZhS*#|%MYOenGNB(B!'
    '10j&-1|z!X3M07Z00jUb00ICY01yBmpoRee;FAOZllVm=04mnellVd-Lb<+5lK8M75C_iGlla0i04vJSx=T;+AR*KE2sP38@FJTUw@Q;jzuA%ar!xR6KlJXax##}(`}_a*|GSg;s3TIb03w6<L?MItKOuwopd+LB'
    'G$Dids3WLLllZ?tllZ_OMCt-0llZtGllZydllZz2llZ&9LFx=4Pw*ftr1gMQLh248wDtOL3PhavKM|<EPxSg^B<kdJ04V_QIf0P)SpWwpK=K2D0GNQWocKZm04PB4{D71AurM132h;#AK=Ac|ocO{r04qT7@PJS7'
    'ARy5AWHFpVK=2EJu=$XYp+ywGPw)T<Pw)W=Pw*fkv-n&wn;ICu0V4&IPw*fheM_+TT*09DTp^SAw=jVCOfdj10PqTd04V_Q8G+FFWHFpV0Pq)qc1x4^QZOUAbxRv~04o6S?tlOz0+UbhAS1^qv-pxBv-yzWv-ysJ'
    'qxh5|n7;urBC@0SlHsHHkb%SaWI+Lvn7@PgKM|AoKf$B;jv>790uMm)?trB02m=5sxW8LMC@TQ-=76Z{4g&xyxW8LMC@TQ--hia*4g&xyxW8LMC@ajr03!h-Pw*fj0h7}BbP)lYg7`r(M)If-YZ|lr@bdus0};ab'
    'bP=-nULli0I=|8ylCl6I5Hgdp1d~tjAR`2tqxfDSllVL%va^%;LL)-CK1!1KupkfzF4Pvella0iQ?me@L$gotAR;|T()cJdlK3<c>l%YXK=PY_iLsLSH35?NL@@(HK=7P^()eI8lK4U);~D@fxW8LMlR`lAk$_L|'
    'AR_=G!}vHOqxd`{gZMrpgZLy9Pw*fjlK4WiyYT=ILGVU^AWM_@un-9c2h;#ALGZSKlK8?R04hQ7v4BtTAR_=GqxfDSqxdu-04@OVT7mxe{r><cKlJ&mQ{hkWAS2WGWRXlo1kuL1v-yxQoI(`PPw*fkv-n&Af<g|_'
    '2}qOpOyQ9Dw*ZDk2ho%GpaU?mllY`F8@WtH`R3V1{N_*a015f#00jUb01yBmKMex_00aOa022TpKtc}yiADvH^5*{ciTWTK04TV>Ktc*A%)bC50V4<Jfw9o|WHFpVfAj&bu=%PpoI-!}{I0C)0u0>o00Tqo3<LG%'
    'p!ljo@#X;|@a6y`DCar30V9I=L@|Q+G%+9}g7`u)Pw*fk03wt4L=l7dJ|TnnCnKZyBqOP@gZMQeqxIlZllW3FE3?E)lla6S3bVsX5_s~tv-s2ifU<x9Pw*fk!}wqUPw*fk-?0E9gZMoogZM-tgZMQecDerdFaA&P'
    'AR_@HgZMrp)A(Q^!}v5KUF81vBl_Xz{`Xq{04VIy?dOyDJ|h4sW6;z1V8Mg<K69k&3<0_E01p80j(|S9f$HIWtn1-?WFuom7TZtoARquP(D*nb0qX(-gX-gPq3h#u6u&$oWFnD52Hd>y2oJ=+!1y>b!1!Q6Pw*fk'
    ')A(Q^!}u^G0V0F=KO->UllV&k0VoC8f$HIWtn1-?EF;qAllV#@11j~{qPdg!LF2yh01pVz)A&d;tm^{<04un^TS9m%=G{;5AR_@GgZM!c!}v(UQykl}Pw*fj1S<%?0WgC2N-+q(g7`}T0VhxJAR?0ZH8D%Or@4~&'
    'KQoK5()eI8()chVn;LXV04tLCrXaY#TSBwzf)C8UPw)W?Pw)T>Pw*fjg7`hN!uV)WyYT=I0PyRF03(9<Kr^qgNAfUNPw*fk!}x4*Pw*fk03!eQx48f=f$HIWgZN5utn1-?6u&GZWFu_nN%lZT=;s<n0Psh@Pw*fj'
    '0W*U5qci^ZY5o8Apu4;A01p80Q-@FRAR_{qllU|t5kpMTyzv4LN!g_92m$~qxW7_DC@MnS0V0F=86$)ENFjsxKO=+qBqM|PG$E$DBeFw9G10i|4gwgz0U}ZWPw*fk0w9C<7$X28gZL*SgZL#QgZM-tgZMrn!}vHO'
    'AR>eKLLvV50s2qyAS1*0FayK*U;zLwK=A#B0V0F=pd$hzgZLODFd~EaL}P>aLLtNWkOKhl?!E#d(C54H01p803WoqLK=2iZPw*fkllU|d04Y|{yzvDOK=Kub0U%HGfqaAbCliDCL=l7dJ`uzCI1@xgPw+eeLPmr5'
    'NCAWRKLdmKGy$Xd7{jCZBm;x^LJ<|+@I?dMrbTi_sJ|jcPw*fk!}yRR!}u^G!}wq!0V0F=pd$bxgZM-v0Pv~4bVUT*#zk^QsJ}u+=;tCv=H~#v00sac022Tp+&BUV2s42442K9Zfbt242<t=u10#_8^YBmbAS1*0'
    'U;zN|h`vwoAR_=Ta?k)GqxcvjgZM}xgZMQePw*fkllU|t04hK9(X9Y4fAr3+llVj-%CUp^K5>KiL~*-IllW3F04rzExl5Dy#2^4FV$irs5_kYAUeUAo)Bu38fB;YMAS1*0U;$6?ASajjB_o&kH8B7xQP2P@fAqGi'
    '{`Xe-m-s?404TV>Kth;8fA_4bPw*fo$M|Sb{`W}v04SIELNS2q;Bler;BnNy0wMt-nL>KqNAfUJm-wJl$M|e903(<9J`sobL^G%O7&C|XNHG8{T+mPSfp7sOkwT~V7z2m+NKqWnhxk4r|Mz^mllV0u04k5r{`VO9'
    'Pw*fk04S6ALLs=nKthm0$iIX5HF1IG{`VmGq2~ZAfAnOlw&$el2ne|G01vpo$ngLOxbY|thxk4*BHWkwp)>or0wDhP;rN&MqBB#m*Z7ztgBk!UxW8LMFe}`@5Jrdip;J%rAS2WGU?Ic!m?HrqgZQE&!}yQ`!}wqU'
    '|MxVz{`Xw?Pw*fk!}x3g|Mx7rkwU4_0wDhPxA=$nCsW7xU;&5tK2iVoAG^8n01r0Mm-tH&0Vy=tm-wJVm-tFC04xl@1SJL~t3oQ;0Gg7qyYT=I2+>zclK8M75(f&@7P*)B!Xh%UPw*fjlK4m=0V)94tg!(z+p<sa'
    'AR?VYNAfUGg7``?2)|1l!uV_f2)}~(OECZ}KlJ9RG3JN(N|8lNMNA)gllWOsPw*fiLh=xDd_$4=NHLN47!w8i0`dXT0V`tI2Q5_D0G)lYyYT=IPti9`mH4nwEe8kG04_+;Pw*fmmH5I^04+k%Pw*fmmG~J`04+Sx'
    '0i6Z8%d=1LASD4Nh4>j`EKUL`1K3vhAyBG9E7DK!ASD7Tn7;uth4>f~n7@ViNHG+#qCzOYB1TW}AS9IdpfkkyY#}qV{r9^6#Q1ChPw*fkllVR%04hK9hpGS~gZMrnllVd*St^{r6f%SOLLvY6d%6KJ%jW_q1=tcw'
    '0_%YS0WlJ3$>#tp7{4M$#pfbM(dX3oU@-tFxW5B11M8pz#Q0z_(&qrb00aOa00sac022Tp00jUb+&BUVpoRee<d*^n)RzJXllZbC2r57JSE>Or|Myb51MvV-lK8U~1Mwgt0W*U5O%Vf{nnLr@Pw*fl0VMz<)c9Zl'
    'g!ncgg!na4g!n@-{`a2x7_o%-I8pxhoV}<^*m0O~qxFbWgZMT8gZRt@gZRb-03iPNkiAdvAS0nlTyDeoWT2|+1O${q5!nDDgZM}w5F(@aLLg7@AR_=G!|5a<!|5g>!|5m@!|5s_0^pTPoI>!}Pw*fhlTMKMMlf0&'
    '1Mmj}Br|~cMj$}=BcK2y8b$)~Bmq$PArK+4s_Ov(u|k-?0W$$I2rBZ?11kmCPw*fkllU|d04X-mPw*fk0V2crjG%+~L?8eyH_-j}h5mj@lK8YRlK8bC1}#JC0wV>#dP<V`Dj)$O(y|+}0{a62vGw|IsJ~D2`e7mJ'
    ';c-v!AS09bJs|-q9MRMGEF*A8s_Oy*f<hJ803w6<MIgiYgb@Ds<h;}Pj38=As_Oy*f<lPDgZM-c#ph4(AS1K*N)X)VNAfUJoI(ZIT1y&u0`UI>04hPyPw*fk03w6<$RkhiAR-O2lK99oSR4cO?sLGhg80Y-BKQ+f'
    'lK4zx04@OVY=TTn8+ZUKK=5aRQA?BfQZOUAlK3?+04o6SUV=~XAR?0ZLo)y?0Ps?RMN5<TurL$wKm$PVOM(F|g7`%+PSFA(g7{1mLP?SMQa}Xo{{if?8Aco6Pw*fjlK99Y2r9hM8b(q80`VXs0W-4rx&xy4xB~|('
    '^wCf7AR>bJ$TO_x0rl>50WmW96hI?HfkOAwll$=T!uW&}Pw*fk0V1RLN)UtiNg$*3*i!-ZfKtNq2O`O`gZQ)%gZQ-|llZqF0`T|(gZQ@~{`XD1!uZgmg81AMqWDe|!ua4597~h<QZN83IM7e<AR^NEgfjpuGTQ(l'
    'g81AMqWDe|!ua456iLGP(4(>V)F6_wvg@M{9KW&n)G(W}Pw*fj7{8kUo3f(#N-zN<g7`@=y5<1C022Tp;FAOZfH(mF-;)FY00jUb00ICYpoReeKtc}y00aOa00sac$xGAt2qjPOAR|HYZ*<f6&=c5fQ5vB_YuS_d'
    'O+x@73r1T21Mwgu0Wq`qc4MRXbYll8^wCf7AS09bPZOi~f>Q@6oWB7vgZNJqllV_F2rEO;03#koA4UiD+;K?&0r4Oq0XMPv1P~5Hh(fHtPw@XS0U-!43q<bG04un^TS5gZD&46|Pw*ftTX_Q~!|THXv-|h+-1vxd'
    '-1v;c04}({2R45IyFyRu<^jO#<_5UGJ4S};=6)v~Uqi0z=6(tzW=3;ENWTX&+YrAHyF$3XJ4T*G0Q0wiPw*fnMD`$I*7(#jp+M6bv+EHb1JZ#UA@BnMBIlO)PBX^%)FW9O1NGE%TL8(j1Mwgu4=INDP7|Gg>)8gb'
    '03`+W)N@+^1MwguF-Eib1aK=xGqExG0?cPc1M&Yp!1COH4ygg_LjwUd5G^D4AbbY#0tV#Kz4<5*z4<0E3q%9!({ou603#ko2KCf+Z2$%FASD4dwfO{4Z5jYAxW8>e5H2f3@X-J(xW5lG9T89PAR_=KgZNHk)A)!p'
    '04o6SuYfB=1MAasTM$q1ASMYK#`uUcmiXMmTuWbhyzu}J5YX26;4_o^{PW8i04un^TS5ivR}5oC!oL6`#`xefhWOkwPw*ftocP=`-1y*Q0W;gO2P-i|jQHF$%=q9Fk^A%UfxiSJjQHF$ivY~{;4^{h;d8x0qwC>w'
    'Pw*fnaNM6lbK1uE*dtHyAR__$0rr#l+%sN786#dp1^Wf_w(A2QfA>|d0Yp#mAR`GHllVwr04dbJ0wn<@04{0Ju0m(f0W6%q0W^d7O+!!cAS8k6;d9jZj6<XA;d7%x+`k0tL<AcdPw*fl*uR?)#Q2Oel=x9I1M5Qr'
    '7b{QdqXw401|x*{QDcPoQ8Q2QAR_=IgZM~L8fL@z*dv4Z+(V=IPD8`^;6uas&?A%hQ8QUXNWTv;0P7(UvGw|IsJ~D2`e9G-AR{5_;c>(GgcHN~gb*X<A@~Bxb4C~ED@Ic1pF+m?*dvbH@#fa}*fY}_21=7cfA;IH'
    '03(L@P&0=3Of%%>01yBm+&BUVpoReePw*fn6tMw3hWJfG*7%Gw6YE0*NWTL!n-IqMj5AO0AS09bQ9}<boWBAzgZNQHllW0X5G;hh5F~^6QA3>PPw*fk0V0F=Oe0V5ASIRfL@-OUi%T1LOS%2`v-=AgmH0vsSwl#_'
    '4>17iArXa38+gmPgiDk7QZOUAPw*fkllV0-gRy~2llZ3~da+ONAR?0ZtO8K6eMpe_umAuD0@RZDt|Ah#Pw*fkD&=-cTX~ZBQUFizAR++p{{{dkK=8|e)ohaZG{Hz4fa>6Pr|aN%yzu}J4A4ySP&{Ns2-%-P2Hk@A'
    'MPLX<{r95#0Y;1E!|THWPw)c_vitn<x<VeZCfWcfNAfUJ)V~5E0V1424A@WbAS09bM*xsQ4$<3fNAfRFs_O#-gF*+`Pw*fk03w6<MIeLtM<CSaPw*fkgZM`v!}wgFs~jWn0|8s*Pw*fjlK4dcNU_rRhyYAXs_Os%'
    'phASd03d?+MF3CmARv(VMIZnwMA5+bh@emKARv(VMIclhQUC%(<g$SHML+-`qWE+W0Y;%hMbiKx5k>&(Q~;3s^zf8IM%YIihwA5itn24|yz52})V~EH10s|{z}rvoASOcc4}RA8h#;!#0s?YHw%MFTwA~c@1o8*_'
    '2lHY>T0;T*0rLtWOGBDMsM-DZ8~Xqw0Y--SMKA&72r9bK03ZTJQUC(+AR+-UviNpDqWE+`2PpK>Pw*fjg7`%Mspm=n0`VXsa54cgviSrc5Jax$R{#g`ASZA)0W!Dw1aLnZ057<|e?mD#spr!8ga8T}g6iURrR(B#'
    '10=)i!vnMX^z)rUPw*fkyuXtB^zsoHo#p_)022Tp00aOa+&BUV00jUb;FAOZ0Gj|S0PvrH04{&@EU8cMAR&?XG%)}xfAk@#k@!+G04qQA9I4UxoHK$->l%|nKlT-=k@%xC1}i`I5UJ7lkRt#qKlB2r11kvFk@%z&'
    'DY-;N1JMPU04YE8_o$@n0t~$I01vpo%<%vWyzwv(2i;HbAR&?Xq!SUj0xN&^<)}~aAR_=FgZM-fgZQHpgZM-dgZMrXgZL*C!}vH8Fd+dTPxOI)j75X^paX;WNCAWRKLdmKGy$Xd7~`Y(Bm;x^LJ<huqVW_1oI?Nh'
    'x~LQ~qC%*@B1TW}AS1*0FeAhGU?Bi6KlG=m{`XeD0GdLxllZVO1Mmm~GeZT@Pw*fklla0i04speN=uXYurL@03Df{CfApoOPw*fklla0i04sm=o~T1hllZVO1Mmm~GeZW^Pw*fklla0i04sm=>!?rgAS09bG%)}x'
    'fAm4Aj=2Dvd$GIm01tokI;k~FllZVO83zW`Pw*fklla0i04sm=E~x>V1eyRV48K|<G9#Ko|Mn%RPw*fk03rb)gZL*SqxcvjgZM}xgZM-tgZMrnyzv4LPw*fDgZMNNqxd8fgZM%r3E8CU2m=T!sOt^_fA{pL2r57K'
    '_o!e-11KoJ10enPfBOIT^tb>ofAkip6iXX<04qQA6R48-KywmG9xDg?12>qz5K9942lt4-Q$wFZsJ|aZ|Mvp89V|ZdWvU-6KJ>GwJS;x+u&Dj__`d)uJ@mk@{rB^~AE5^T00jUb+&BUVpoReez{V{APw*fk3`!Yj'
    'kwOr)0@2g>pb;6lz331?2um185Gg3X5Fr2{{r3X+0qcPS7(@yqSwpb<@$eA6P(emF)gb~1aJ5BCPw*fl)A$HgB4|TPnnD86)cBw=8@avca6mvy7)L-#l=w9OlK4^}0`UI^im?JH9KQe~g!nZuPw*fk03sb_gZMTe'
    'Pw*fkllV0-0V`M01>gcG3DE%~g!nZuWo1wBAS2jp0x*COaJ@*oe=A4XCT*@8w)OgNLenTA{P)cNC?Nz!JRtn{$NwZ604%t_WI`7#1KmURm?NG-Fxg}w03iJLx&Ke_AR_@H0x*COgZMQd03z6AgZMTeU1iSaV{Pji'
    'v-SFaywhc6WFas{{P&{&<7}Yog8%?1xW7O`FDuNy6eBPrgF+D6l=wC<0W;gO1uKO3HZY^vg!naJ5Fr2{{P&3e2rvK<tmlOIHei?M01yBmP(emF`2+$800aOa2(?e}AR`t^8EBD00@2g>pdnJZ6H2o9&@h{_1NDGo'
    'n*f`#qWI1*2)&c|H6Q^h2hrGU3rhg?fKY(4qxjAM^5+mC03iJLRsRAofDo|t`fsSePxSg=AnM?7>gNEzP(emF00sacE$Q)3zDvJIv-s3dllTB_Pw*fkt+F3zhe9ky_Od|mse@X13b}*$H6XW1k@!(C2rB^cpM&4{'
    '$fBC~#4rFW0PvWDa~=XK0P>WBPw*fm03((7tOBh{YjFT5K=6Wsn)t*p()b9K0xM7O08<pdPw@XZPw)W<0xrY&JOotHmH0O?0V^5NwfKlJwfTrah4?pNs`%6}olCX&iXj?-5Fz~c^Zp|NgF@B61S0|?Pw@XZPw)W<'
    'iulAZPw*fkllVIzvO)vV)A%4EqC!*903rb)gZMjO!}uUUgZR24gZQ~3numk<w-TfH+9JdF2$KUYPw*fm0PvrHxbXoGwfM|3K=7%604o6SrhtJ<m`8>9Jb)-603iJLKmPzIK=6owh4?%Gm*4>|#?iR(0S^(;{r9H%'
    'vG`yx0PzR}o3fljsJ|RWB<kdJqq3#=)-tO2)G)E<K=S7^rTEq|{Pz(504Tw~pz#O<qq3^_)G$x*|2U!NllZwZ04uoAPw*fs+xRFksp|s+F)LBo5FyL>D3Jgl{P%eN5FrOf86f=kbN<Kc1R6aW11<>r1@#E~3i?3s'
    'w}80u0S`d%wt(CC=rRB+K=Z|b+xQ40sp|p)V=5!vpexJx2$KNwhJf4n>;i{EK=XruI2z0N>~azTWFfNq@$m^7PxMG|vitDzkwVzNQ5;(uPw*fjBkJRG!uaSi2s0ZIqWH`*Pw*fl)cEK!petnEIZK#F#P}?c0kFO3'
    '@Q=9h0S^b!wfNF9BeAvk%pwZ8rTEM;Pw*fk03xIK(jrgrASF-qfOEC@%yOmpxH3Bd#rWtl5Fr2{{Pzm}srCAE#rO;}#rP;OBumBkBrzmQ#rW(3#rT|&#rQ0d#rO!5#rT*p055;^ZLbg^I7a;U@BP5*1P}=O0Prv<'
    'Klfs<0W1XEmH4zW04qQATdxvJm`6|WAR+)Gg7~^Jg7~;Hg7~*Gg7`czg7`ZyqV>>HH{r|p>~a7gedh{D3QL$rnCAe$00sacP(emF00aOa01yBm022TpEg=F3@!0?WpN0VdQ0)KzQ6>Tixbgo#6VU-I5!|}<pnneB'
    'Pw*fjlK4C@04qJw()gG$5IdhjDB2h=!s%vtE!|J>AR^NEBr*FM04un^TS7o9PTj)zByqy{ERj#}AS;{rJTL$&K=8nTxbXoG0nh;~Pu;rlAP+>`m`j*PPw*fk0V0F=JRnKu7%v9h()gS)sp|s+v-Ns^(b-S%AR_@H'
    'gZMlk!}ti3j7ykD0xnPRAR`OWv-r{i04P87dao!U{P*Df04RU-DX((pllZhE04jg<Zm$C_v-s2k2GFzk%rYk{jK3%$WFhJ2@FC~t()cVfN%lZOsp|s+lR~W7SLXmN1>G1U3hRmrYeSkvvfTkL9?%0W7|~DgAS09b'
    'y+TyEv-rwFgt4>v$TG+40~ZMU2lwAM2-{EaAS09bxH3bz1?xovqe2AQWJmz}2=GVXJ|s`@AR_@Hwd+I=gZQ{21o{H@4&8(Jx*}UkCPbJ=wd-aNzxL3sPw*fk03w6<x+2NullZzK04na$)A$S{sp|p)vi16Z71L!K'
    'v-#R0Pf5f043h=xMFj=x)pY{vWdgGG`fsSePxSg?ibA-*3Pz*&+9E9@1N#K<Pw*fk0P?Fqv-#RG7(@vB0PsLUKuav+JWH5I87)8em9Dz=pnneB0xo~_+OC`Uy)pnRKlIhEit6ffqwDH(P%D4;&aO}JAS09bJs<)q'
    'KlaD20WyR5Js<!gl0}2~JRrmPERnzVajq;%lK8|h!|?_K+p>cA#4u;(n)t*J()b8<0x3`M08$jcPw@XZPw)W<0xrV%JTxBBmH0Oy0V*2N7)B5w{P%qPwfTrawfKlJh4?pNs`%6}7)!PIiXj?-u<HaLtG@&z0wYiG'
    '|2R+Z0SJot#4u0rASIRfJ210C1JTv^ATgst9MAwG#pz0StA`6qh4?#Q#rPmW#rPyK0xo~_A+9&)Eg=F3Q0)Kz;QaspQ6>Ti00sac022Tp@!0?W)%Yke`x-GTfA$Qn5Fy3*C~*KF{P!~a5Fvs_86f=kE&R&s1Qe?4'
    '00{#w2>S{72>S%|LeZ7@H!%P!KG3!Kj4=Q!%IgCZ48Ig203rzc1oWgD)%chp5IT}YmH0d$xWC2eW~ZvT04xgKGrPL+pARG4)%ct-LGo~N`x=u%9NDi+m`6|WAR_@HgZMlk!}thuPw*fmwfN97bFsShpnnV6rc0Pd'
    'wfN8i#rQ07C?Wj!Yy1ExfAqAiPw*fj()c7Xs_O#-04un^TS7o9AKk+EB%#9iEOAfpASIRfJTN=E11<#7mH0O?04sm=nXMo!fA>VLx$yuGfA^BD7$XGhgaiZo3G<vnfA=`9h~?7wEHO#;KtlT(lS16thfA18Pw*fj'
    '03(9<J1~OyJTTGaf=if3x$zkfKlgI2pe*g(mH0g{0xRj*0W*C{h4?)%03*ftm?4GuJTS%hEO9&MPw*fk03wG%gZR24gZQ^1gZMlkgZMij4bgH+lK4>|2r3BJKDnwMvh~`31JZ6vlK8|RQn^p?AR_=GgZQ>0T5)Pi'
    '0kFO3@J|>=Pw)Uz!uUL7llZtILb;RpNgx0!Q_!>cN-(wSlMhbOPw*fkv-nC-tpHE(ASRahtTF&AO3`q604PV%3L*UWMf(aN1V$Mk{P#fnmiV?JD;tWrgX-gQqU+;wvh~Ps3f%xJ)V~5E0V0O@wjxbR()b7^#`pvy'
    'Pw*fjlK8eFBC`T26u%%E02=`7fB*=;V;cbVAaIyM6WT&cPw*fi)A$HA(f9-tTN*z}i$Vz4K1)IJurL8C2)`IcKISa}v*%CnAR_=GgZQ>0Pw*foH%yoKH!yg4BSe$<oG^#@FfcGn)A$Hw04QbA0V8{H$LR=WxN*H;'
    '6e0Zg=lc6<NAfUI^BR*vrRx9y2-uhSFff4X;Bunt;BvF;LJtGlPw*fkBTAZLPw*fkllU+oI<cE->ly$nxW8LMvg<<+1=>&WAR_=GonnLdF(Bf5WF=4VAR`j{1@aORT44hs04N%9VtdrTPw@XS0U-b=xW7O`5Hhgq'
    'LJz~~0}%w>03sT3BYR6jBH;l`H0J=nEg=F3pN0Vd00aOa00sac=@tSA01yBme>edEQ0)Kz+&BUV|NnmgyJ%Y*04un^TS5mbG2NH=Fd)5PI<dQI>ly$nxW8LMvg<<+2ii~YAR_=GonnLdF(6)InsHC?ASenU03iJL'
    'Y5JJ>1dzG$0uKj9rRx9%TG$F986f=kUHaJg3?NlQ04+4!txK3k10#s|1Te_>AYf1MASF)rU?Xp8_Zy!=b=js%m`6|WASb0u{$c<neQ^{agZRWyC`SDEJNgtM1V$(z{P#BcBpLuLxW8mV7c4*b1FSqDC`SDEEBXR3'
    'fDi&B_+*FpH8B78_q)0A0uRp7I2xgQV|!3TAnM?7NJA7Mu>0}w8T$hRKr@{}zuf>Mi1-9BBYSV~697{~SVM?Qm`AkdV|#__<#M9y<#G@+vg<<+8r`|^1P`dt04><~5HQrgPw@XT0V0}0$oLE(2GHYsWFZs#0rMLX'
    '$oLd6Pw*fk03jM-8FAC+x$y=MjnM-mi1-9BBYb2c6Z-=5rt8xK$oL>If#)lE1}i`IqpRQO6YvKBKLAqzeE`G&*8mg&3LyX>{P)873LynX86f=kz4=e@AR*D|0y0}00{a8}D;iTnpnGR~BkJRGLqilGv-|M#0w56k'
    '2Q!>SKlgg8qkdLR&S7J*0V4}>BYRRpT0?K}697;{D@FmZz3A{y7)RrM2ys(GZ}1ZUSVQyY>uI8XWFhk!68i!2v+EKc|MXa^0wd~ZD{<p}?qO3yZ}1ZUSVOVo5Fr2{{P%YG5FrIdC?Ndzarsa1AR*D|0x~EXTN_hD'
    'P(xyVAnM?7P(vbq0_&g>lR^gF%V|dPs1oxUlR|&?Evqg|m`6|WAR_}J8gU+C|Mw)jD{7|e0|+C0WFiy$0`s`*(+~gj8LJc_03iJLLHQIR1x6?!{P#ThEgAqV<9xWkZ9=o_g%1SWLGo{Nm_>i~1FI+@Pw*fm03iJL'
    'Dfz2tmH05gVtgAKgX-gPq3h#ultoYKK>-BWmH07G0xgKYVn&fddfZR&AR`7MyysJCdqYUSKQo&VQ(*x$o8aqdYH9NtlS2RY*Qx_cm`4R8D{(Gj|M$?kEg=F300sacQ6>TiD{3NqWFhk!68i!2v+L3i|MbAB6d?d0'
    '{P*bis%h(JA$@=vSVIRWt7sM6Vts3AQ$wPBPw->_NWVWb68ix1n-S6wlR~J!6Gl()AR%Kb*uMitOJQ>7n;HNsxW8LMOGDccn*o#i@be}sxW6VNQ!8p|sJ~Mq+UF~3^BS}DmT&*`hpJ>D03iJLulTEImH05gVtgAK'
    'gX-gPq3h#ultoYKK>-BWmH07G0xgKYVn&fdfA>+YO!81NmqI`GOs-GxAR&?XF(6_poWB7wf%q{XPw*fj04oz|)W1*g|1kj}nL^QE7trH-WF-^(1@q;88xd<mTM<)XlX(a$oWB7xlW|Y*AR+-JlK2L|C?{n_|Mpq0'
    '5n)g8AR`1K!|4VF8gZk2z2yMEPw*fk2}&7gkwOd6T6tQzllVL!Lb;RpJ0Joo1kkhiwlWL30!tW2a7O^YP(emFeHQ`<E$R3}qD#~G2t}exm`6|WAS0nl8EBD0K=25G)A-~N!}#PtVH!a8xG>ZBph1)PJ|KZY4@M}z'
    '2S$G^l)nHa0VTuu9C3sAK2QKE0PygDe=I=q?SP^3?jeCfjK2UQ0V7ZFASC_(g!n%&{P&vr040?8H824yK=9mv;A{o)Is*YU2`xnUBLJrB2L|xbl=wd|BeB%@2r<<7=pdUKPw*fjeM!Rj3^9@TQZN8J7{37{g7`Tw'
    'k@!+D1MvR=bGdg*llaB}P_dHuH~|1C0PwVcg7`QQgZRb}gZRu4a7vQ+@*q#}AR_}R)A$H+B+!%iI3SyC0xAITv4Fcmfbyq+0V)E}3^Thz1=>&WAR_@HgZMZgpJh+*AS09bI3NKkK=7l0nr#d^x<Uor0wRO>I3S;8'
    '{P$q^Pw*fkSxuAptRes^K=8DHllV6<R!A#EllW*5QcHmNdk}#5bP$91=MaPV;1B`vcm$L9v=Ec{wO~Q&1|hNQL?2J;L=p+o(XtW>gZQ)%gZQ-|gZQ=(gZQ@~0wcq8L`eW67)BBJ0V@GB0`UM+2P=a37XtRtPw*fk'
    'llZhU04re8I7^fG@-PD{LGoGwT+sXX+5ZScHA%y=!1D(nf%qgaf%qi={P#}!0QG`U8Zg7Mf%qmc!1D(nPw*fkf%qo?llV6<D@2p{kT3)5LjwmZJlzB{3?j4p^7B6{sJ}lW+p>Z9Dlh;ef%q#hz3BLZ03#OX@Cf_&'
    'ga07slK43h04YE8O|OFZIRP9ZgZRfFM&|)4KlEX*yF!2WUat&0yF!2WTCY#=AR_`IQs)9HfAnOpnr#d+x<bG9U#|foSLZ?US^%Zz2u7pl0VBuf01yBm2@(PbP(emF00aOa00sac0096X+&BUV00ICY@RtGz2k`<3'
    'PwJ=$xb@tBsJ~D2+;}MJ=y*Uz{P#NfNK3}D!1D(rgZRi`Kt_Z3$w2$}oBjYO0Puo<LkI))`a`q(@biExcidY-S{$gqPw@XU+p^#I?110+?2y~Ci1^Dex%glJfU>al+<&OQPxRby{Pzy|G)lv=i1^Sj!1D(n03(R_'
    '(Ex(@Brp&og7_scx%gl(o3aD-fMc5g*|Nv;2Pebx2P1;`CJ=)7CoqWk>TrViU0{OvUO<@m%P`xrg7{!CnfO*PletguAS09bHy{P;LISe*L@<*0L?DRxv>+P_i1@WIi1@Z3i1@cKPw*fj6ibr$vJhEtlK8VAns5g?'
    '4Jw<z5J^%P03wq3BOn@aPw*fjviPtNqWH29lK3|u6-1TzkRXHjDj)zNgZL{TAm?xJe*=l<|09U!0096X00aOa00ICY)RzJXE$R196-H0+AR+;fm_~j`6KI1%4@MHvGA$6%drOn}L=YV*3(=DJI1vCTK+pgog7`QQ'
    'FeOzY9d?8GMj%h{AR!BAgF-;?#DJ0btg>)SyYT=IK=9^({Pz<1ZA-KG)F71jQb3dV#E_BrH824yf<~6I<g#D-iTNhc$ZP^IgAf2LK=7}C0WKui11lojPw*fkllZhU04qT7rhr~cllby511k)_(jkH&BSswHlK446'
    '04&1Lg7`TR93q4GL?8hogZM=tx##@%Y4})1`}Z{d)8|%2!19TJ1Mv_7Qbnr2sv&|QQ$|nlAR@B(%mR}6yuzdF01LeF01qwDMoSua11c%eKuVJMHUJ<f1<;cCHXslx5z(7@d$~{WARw^$+#;*%0s~@3T0>ye0V9C;'
    'yD}gnG)jW_HZV`{AS1K+-olglyaKE13<5$!04mtO4C??3qxjykE=!a6@-PD{OVIoG3;qH|lSKpD(?wcFsJ~K10`-DYBTE`G(6Y(0!t)0r*mr~YARvSIF#v=3G9X!ZJh8d)0uM3Jsqq8?R6<liqyPXSoOgrxJs^Yl'
    'J|KhmKOlqnKp=zoK_G+pLLh_qLm*G^AR~kLv>+2q0hmKZDn>a*q(%d<z3A{yU`GNWf9KL6Ugv@#d*_h&yD|VPozV~@oab-wCjztQOh(Y>P(emF00ICY00aOa00sac0096X022Tp;UfYFl=xCG04qT7%7BshIgq*W'
    '00|hsPw)W=Pw*fkllV0t0V+W7zkt|mPw*fkllVy>O0l!}N<gFa&{MPc)G(W}v+I-(1kj92v-s3Nq_U&{x$yuG0PwJYh)a|BQZNJX{{jFj0Pw4TBpLuL0Q13sK=A&6B1QuH1O&A8`fsSePxSg^B<kdJeMtoMfK$Ws'
    '2P5RN%y)tKATR*+fK$Y>!}A9tf%q{%f%q~ob4#=MU@)7qn*b#{x$yuG48L#ieFOp|gF?)|03!h-B`D0l03ZP%00BVi!vI9;00Y~yOLw{P01s@?Pw*fk)A$TA2P<ma2Qy~d0V-zD0`LR^UrSH$ARwA|Z}5Kv03wk1'
    'KQIwS0WyQJ0`WQn0r5NxQ1~M-Q1~psqw5R<e=DfJe<PzpxW6Mt+p+=i08s}jf%rW#<Izq`Pw*fiPw-U?k@&PQ04qQADzE4qKqx=<Ca(qY09BFrwlIbG6f&{+x-gOWy5NQQ72+ETh4>aS!?GiGh4>l5k@&PA0XovM'
    'f%vo_03(`08QcX%*ym610SP(h`}gYp03iGKwfsBh03j>j03$QtN=5)ATjvx;S?5YdoaY20n&$!{nCD#_1@Ry*p7^$q1Mwg(TL1&`AR~_Wwve;<yx^nwy5K8D(dSA=Pw*fk)A$S#Q9}{&2oKuZ04dYkM=8_XPw*TJ'
    '!SP4~4EqD~Pw-?6v-|w>-}qp_ocI91yzv7M3q%^x-}qF(-1tP}zVQGL6VOlaATHeaNW<Rv9N`Z84E#^@`cAz2{`?H_0SseB1KnXo3r4uVV@6a%oI<F-97Y1?Pw@XTzUKhH00sac00aOa00ICY022Tp01yBmaI{bG'
    'AS4G(CTOlg1<{oFtU>@R6u$x^X(9tmq(*SOU`GJIP(emF;UfYFpz%5b0V{B|B-l^zAS5D7B50aI9?_KetTJo6A4=72#j!dlviM*i7113_5HirR!t)0r*l`+i0U`h+138gGA=m-&08s(;fKl4A!}A9t3UEtsaJ>^w'
    'nnH!Yl=wFQ0{Z|^03g6zh`+$Hm{kEYv-R|U@X_DrIw<SV2uqasK_D7&*yjTA08jw+fKUN40C)pL)8_!cP(emF+&BUV01yBm2@n7vP{RNKpoReeKn()`;FAOZa1j9jKn()`AfX2U3l$a@7$6}A1`G@m5()|w6doQj'
    'G6xn30T>t=U>X6#3dF9)0muOX1pp2J00RI3000000000000RR60000O000000000800000000000000001R3HN&(UU00000'
    )
PST_SYM=dict(tick=0x08023914,favg=0x080243D4,fpos=0x08024428,frep=0x0802454C,mstall=0x080247AC,mpid=0x08024D28,start=0x080245CC,near_=0x0802472C)
PST_CODE=(
    '__a^)AS0Jb8EBD04$ziK03bv71PhBo`_Yt3)A$G#Pw*fk!}x>{S!Wtxk4sPRAR*KE2qn?@ga8v76Du^?v-N*}DZc<C6e7!Kf%r5qD8EW)Pw*fiJioL1^78`w0|LSLgdl=Sf=MX90V4n;GWY@uib53nfb{v%Pw*fi'
    '0Xxz7fFJ_#L;wLYA@~qL$ZvlroWB7u$Y%jN0`PwV@zPK5AS1*0fFN^9lK4_E11nGPAR|H1Y)R4h2o;%TlK4_EZAb$v1bGC}p$7uhYfBq=Be_rTAR_=GgZMolVh4NGWJ<F5VlbPsSsp(roxcVlOG5+k08>x&+;f<}'
    'v-spPlK3(pn7^B{2`Y%c03r-BF!&M>!LbS*ogS(}3EEgqmH6^d11$v5QcackQBVjiQ`rC_6-Ei*Sa|>;0I}I+Pw*fkS#i1N3Pue^Pw*fo1n>a_hxj=lMoO~yU|_bgo<c{^o3a2cI?w?nhxj^BqWEAi04xl@1S0_>'
    'OG5+ofKxz9+_J;-2P1;`CP0GtCooU&AS09bIWUW{HA|EDQZQ?|I8C+q&_IhGq_Uhs2HR7A0xJT)DkFvX#V}KM19_VV8PzRI8+fy^Pw*fk03w6<Iw0C*_`MTG0V1jAqWEAiLGsXZLGttx04x~46Gq1804=@I^yg3T'
    'AS9IdIxqk$=+GNYmH1L10`UI>04m|pmH1I01uEUq;%_G^+S!!&IUt1iIxqk#)X)}4u=vmrwfJBliL#QikwVMawfJBllCq%q)F6cTHZbF50Pu$SwfJB#o3fh#qh-72P*YSfh#>$V01yBm+6Dk1?gjuL00aOa+&BUV'
    '022Tp0096X00ICY00sacPw*fjaJAEK0V^CvIKKfTp+YFXAx1<Pqe9a7fIv9ESQ;c603!h)Pw*fmA{qkle*#1@0WdZA5+H~|6GZjdTLA&<fdRAo@$n!_v-n~#03e&P1}1|-3fw@k0XqgFQ$qvs08_L0>H>hW00D5l'
    '2KxZ=0`UM;wD{~&t+KJ}g&!8$0Wjw00`UM+wD{^mviR%*v-s*VfU=~ro3f$nfDi!dfB;(nko)uS!0QAM-RA%(+t32>08<1rv-s))fU*E6;L)`B>H^N^00aOa__cgXPw*fjv-s3N03(9<HZXZh8F|hJq_Pmy19%-P'
    '4bcO6T?Y!$u=oKmqxFDOwCke}0>2Yv0V9I=HZV`{ARv(VIWUW{Y)Z2DU@)7q1UsWb3furAfcQ2rviM*?WJ{#70X(9zqxjSyO9w#llz>n0AR_=GgZMfillV3u04f0Ri+~(#T}smU2vw8#G#~*gK=6csT5M17AS2jq'
    '04M<Pgn*lFPWE3R>l%wfjK2UQ0V7dKk@!+zPw*fo11`C3e9?Y+04s9Q06rMM0VW42-}ofK2Hm{)U~s>(0Y9<phYu3locL03121XNR~i5>xW9iw7%yYo2P|RTy!c>nzp?>8wCjftTG|`20V4n|7{3Zep&9@yVbD+T'
    'ASQEdoI+gC04Z9~km>;sSJeP0xW7O`f$HINqwC>w0P8>iu<Jt)OWT(CJ1__<I@wR~ARv(VJTMe1JJ?U~AS2mjTxFeRllVL^KPv>-Swl#_KQRL9p%hQ>AR{40oMlh&AR_@H8DxX_HXx(*&{M(lj{&3j)DZZ+qyTg0'
    '6d?d0|M$fHf*g_%b>{;{f#(1&jnIB=v_j(09!7}g049d#03)a80W;gO0V{_1J21r1z2^h#g9F<TfcQKxz2{HxAR_=EgZMiDKp=zoJOH%k00sac+&BUV00aOa01yBmIJFx~v-s3NqxArDq_UIvQZNH6Pw*fk9KQe}'
    'T5*&3HXstS9BiZj6d?d0|M!0W0woVi4@!hWtiLQq1S9|<gZRWigZRZzgZRb}Rd<wkv-s8^lCq=t*dR~v08;}Z!}vTDgZNS;IK3nR+~)wl00sac00ICYE$Q$<Pw*fn1x9dr3`PJbQ_%q<#_0$Vb8)b7wO|w>|My7#'
    '^J+)(FjC_hlR~BI000QsmiRC*fa>6KqU+#tv+F_+1KLmUAS0+snqp7zAS09bFd#ayn`-MC04un^TSBtyLk|VoPw*fk03w}YgZMEZo=oC;WF=4VAR`j{1@aORT44hs04N%9VtUlSPw@XS0U-b=xW7O`5HhgqLJz~~'
    '0}%w>03sT3BYI0i?ck70m`4C0Mc}h&TN?l?xW8LM2P-b!miRCrwO~52vuf)a04un^TSBtyLk|bqPw*fk03w}YgZMEZTw<DWPw*fo3LyX>|M%Sem-qyLxbXrH21cdp00leP3LzOF|M$@S`e;={04)~WbxW8>10y?e'
    'JYrAqASF)rU?Xm7rW>9@SJ`h%m`6|WAR_=GT5;TB0U*8T@PWAT0uSoZXGt&`OL~raP(vW<;Bat56eh6y_V5_{0|P)aokH5(03$nb3wl#SZ}1ZUSVLY*m`Bj(T1r!Th3e&Tq3h*w5HqpsLk}6<xbXxJ!_WXNJ89Iv'
    'Pw@XS0U?<}`CtXm(|Tke6Z-)38xeb9Pw*fk03aD*7;zJNOGDM?xbX%LsnG)?J8=_xWFiy$0`sKn(*rwVpXV!i1}i`IWUt@o6YvKBJpfbyg#gb0+W;B?3LyX>|Myn?Pw*fn1x5-X86f}nPyN>E0x~s8TN?uV1N<u*'
    'Q$vV)PkJNj<8wnp6d<$v@bdy75c>x+oJBwPI<Jd;^kFPaOR)hXGjR)gQbJloZ}1ZUP(z?cE9c96FmY2uZ}1ZUSVQ*bAW7?KihX1t;~EnC0P?fz5+DEc8m|H)>S!x*%Y5u%Q$ug?698C47)zK(4d)Oc03iSO3H=Zu'
    '1x6?!|Mvv_Pw*fi(dhy*C>mQEQ$tWg3`$jf5`7@*;BaU|0_&g>lR^gF%V|dPs1oBElR|&??5+h%m`6|WAR_}JN8kXz|Nnmg+&BUVEg=F3Q6>TiD{6O7r0W9+J9}gz6Z-=5xa-po|MbzW6d?d0|M$%N6d?shC?Nm$'
    '$NViC04@7_xW8>ev+IQq1l&RLZ*!PMfA+hsC?QYqASD1G|M#@~t7w(@Fu;0y8ybV^<8h(u<8hQlPwGJd1lg7NF;D_6h`(Y+kwSRfPw*fk1|k}99AcX0Q)zocNWVWbn-NoC0XCT6>uG9f;~JAf|MrcpP)nFc1tTkQ'
    'EMkV{Oin9mGJ9kp;~EnC0rIo!(hvXie6AEB03iSOcl@ep>u522fErjs2Pms(7Tj`tYiUzMvU^YPWB^FNKQj{h0P>p=(h!qEsJ|0NPw*fiV=LId14c_>3r29~n;HNsxW8LMOGDccn*o#i@be}sxW6VNQ!8p|sJ~Mq'
    '+2<>2;~KN|mT&*`Lat;X03iSOJ^ZU^CrXw0FmO_P8ybV^<8h(u<8hZlPwGJd1lg7NF;D_6h`%~UkwSm>Xs%51P%@T6KlWp;Pw*fi8BLM+F(6_poWB7wf%q{XPw*fj04oz|)W1*g|1kj}nL^QE7trf^WF`~)2J`NH'
    '8xeCuTM<)XlX(a$oWB7xlW|Y*AR+-KlK2L|C?{q`|Mpz35n)g8AR`1K!|4VD8gZ+9>E!^w+&BUVEg=F3FtktbAS4k>B50aI0ny`c6S*+F4oetE5G&O9fB-1J5F-F30U<&f0`PwVL^1&}H24xAi$WDd_0j|Dg8&L5'
    'C`403Fubt)^YCy-P*YSf)gb~1MN4qCPw*fl)A$HgB4`8gic<siq7wu4RCAg_0ny`c8@avca6mmv7)L!yl=w6NlK4^}0`UI^im?JH9KQe~g!nWtPw*fk03uyygZMQdPw*fkllU|+0V`9{1>gcG3DE%~g!nWtrDsp@'
    'AR}080x*COaJ?wIe=9@TW^b+=w)OgNKGP^6|Mz(NC?Nz!JRtw~bNeJ304%t_WI`7#1KmURm?NG-EZJls03iSOW&2O?AR_`WfDi#9SY(=pooCYLqi^dPv-SFaz|*B?WFas{|Myb+V{D-7g8%?1xW7O`FDuNy6eBPr'
    'gF+D6l=w9;0W;gO1uKO3H87{yg!nXI5Fr2{|Mxii2rvK<u;+yMHDH_P01yBm`2+$800aOa2(=tb7<mxz0RRutPw*fk8A=&wkwO8{+HZ=v7fZAF&@h{_1NDGon*aph6HBxB&@cn_fKw4lo3f(#&M*kQllU|s0V)U4'
    'SZoYS0QG=SfU=|b&H(b~5F!8f{rUnhfDo|t`fsSePxSg=AnM?7>*oN!+&BUVP*YSf00sacIJHmkAR|vq03o#a)F6ZSJrI-lIWUs404qSyN=>!+U=WG21UZpHIo!1P&_K2LU=WG2q_PA#j6yKmLrDpFjRzjpLP-pG'
    '+_4OJ0xSX0Nqix*KTDWLPw*fj03%az(`7wLqV?cXg7{J}i+6(f#4;))OLv0!#WDdSg80TVIK44Rk@!+TOt~&hwD{0KvG`yRiL#`!0x^t2+TBm^AR#VH4QQo89nr~eCn*})B}tL^Q4k0z71$(633-eM0@Wi-BzSbW'
    'Ne36y0V)dJ9Z9kHU=XwVgY${9TM41-Lj#jS3ffQbAR_=GT5;NCqxIlZ0wRO>QXs+S|M%4T5K6N6)G(W}0V@&NviQ^x4NFh(AR@E)U@(&SIUut7g7TZPQVEH&qw7KgnL-5JPw*fk03up(+ULFKI6(jRwYvbn00sac'
    '00aOa+&BUV022TpEg=F300ICYP*YSf2(?e}AR`${8EBD0E72HAlK4^}11cubTX`e16-yg=n+F2b6iXX;>$wz4viQ_6o3a5b7umA-)DR6zPw*fjv-n^zlK43wvigGZo3c^~iL#^XLIasX1>FDlb^8DJb^8Gz2)zIx'
    '{O16_P*YSf00aOa+&BUV022Tp00sacw@WSQ_fJpoAR@E))Ibqv1M!Me1NEX41NBv7nL?zp1JO`<2)TmzGytwmDtS-`K=GG>nL<GDwSlWkllV~(2q^&akb#j0K=F-%r$_;K04V_Qh=HO>k@&=504@OVf`I^d0VopK'
    'Pw*fhkoY+O04M<Pc!9I{U@)7q1UsWb0P}Hyk@&<g0xLl9Y=KYkAR_=JU2&uJ&{LE6#4rLYPw)U!7{5>O|2Nb4ScC)hm{SP90Vk9A0FVJMU;2spe$lz{0uKq$qxEoOv-n_8t+D|<tU|QE03`t>?XrYR)A$IbPw)U!'
    '03yTqJS0!>AS09bJs>Kv+it4s0|PNDK=OisPw*fk0g@0Q!}x5V03iSOarqD-gGL!3|MzV90h+7p00ztJ1QC8i0s9B^Pw*fk04hq+0U(3;J|J3VgZMoFf$HINqwC>wK=x$<lR`S(G9t74^7C3NsJ~hxPw*fj6K2Br'
    'Ot8ZEaG=8YP@qrnAR`)Ws_Oy*04+w)K=!yZL-v><wDq8WsJ{zFnnEVoS4)^jPw*fk03w6<Js_j?&{Ko>#2{_6wDq8WD%t@r6u(j;Dk6jU#ULZ#0W8eF03`t>iRUXL$miN@tLp*+04lh@QbI5)$=$>06S`0EAS09b'
    'JrDvZ0P=`{g|T`ZAJGUbA>2Mom`6|WAR_}JgZMol1F*g5@Q*|Gm?ORCAS0YY@7(|{58b)(0uKc1gaioC04)r^5F->Lb3>d$;O7V<?dKRH_~*It0}m}q2G9rl2=G8c1F*g5@J|p&0Vz-LARr{s18xTEMh3R)Ll5rT'
    '0waL<JutxdaG+1{AR!BGqwyU8EhAV%OKt%6#1I%nLGrLOm_n$(7)G%5mT$PfPxO{xKt-s(Kt^~&(dPqis_O#-v-SFa-_rwbL2khKaG;wT1M5Qr1MAas0qbJ{vGw|I3rncKPxSg>nL@0;L1sf{$>#vS00sac+&BUV'
    '00aOa022Tp01yBmEg=F3Q6>TiQ2YP?mr9UF04}({c0w60KlgmEx$y!IPw*fkfAl=BgzDsSqU+>xP%3}-HLsKSJ|F@rKlU)M0WyR5J|F-rPw)W(!|4;cgZMolzxH0Qg-V7=lK8|h!|?_K+p>#yg80NRQs<dM9?^kI'
    'llW0E2rC)blLrFTeoGs8qqzYr65UVmASZfDm-sm#v-n^zvigGZo3c^~qw7Kgqe27QaZ8i<#4tm-Pw*fk03up(aZ3ZRz3A{y7)NkR6d?d0)A$Hw|MwdBPw)U!03yTqJS3O+HZTAyZqPeywCke}YSEkkVoQ_wGB61%'
    'h`#_MD@0H5AR?3aEHHxjFffyBqe33P03(9<I52|vH!x4|AR`#Rlw?|YqOlrz0xA*N1S${EllV7qXSpI8X?g%ExW7_DAThG*K@Y;e0V0F=Hy~eePw*fmYI!oT>ukds04un^TS71^Fx^k^AS1)+69yWw8hHXL0N7q)'
    'F-9Op|MzP704P87$*xcEASjslIB)_lJlH5903iPNxBn<11x7p|{`a!~EgAqVxW8>e4lOO+0XH#5AV!GzIB)~7z3A{y|My6_BmtA>D|rGd)YvO+M)If<^BR*v&e<hPm`5c_03&O0g80NRmH0U@04qQAldd95v-n^z'
    'o3aEuv+E=uKlh5RDkFmU#W02D8A<>ng80NRPw*fkllVC>Q?VCIv-n^zo3aEuv+E=u+`lR#g80QS6d?d0{`Y486d?pgC?Nj#VgDo=04%t_WI`7#Klfs;JRtxe{`Xe@Pw*fk0x*CO0wP#sgZMNcROSG`Eg=F300sac'
    '00ICY00aOa022Tp=@tSA01yBmPw*fk1xguckwOH~T6rS5llVO_3%LSI7)NkNP*YSfeHQ`<'
    )
# <<< native_af code
PST_CFG=56; PST_MAGIC=b'PST1'       # settings of stop_only.c: +4 flags (1 = unit 1:1, 2 = Drive / Scan handled, 4 = steadier AF), +6 closest distance cm, +8 stop control (NAF_STOP), +24 per lens: end of the travel for AF, +44 per lens: wider tolerance (1/32 unit, 0 = off)
PST_ON=0x20002005                  # its 'a Move is under way' (struct S, z.on)
OLD_OPTIONS=(('natspeed',True,'掃描依機身指定的速度'),('natnow',False,'相對移動從目前位置算起'),('soft',False,'版本 36 的精準停止'),('ea9',False,'位置回報比照 EA9'))
def drop_old_options(p):
    """options of versions 30, 34, 35 and 36 that the focus procedure of version 37 has replaced: back to the program of version 32.  Returns the names of those that made a difference"""
    r=[n for k,v,n in OLD_OPTIONS if p.get(k,v)!=v] if p.get('native') and not p.get('naf') else []
    for k,v,n in OLD_OPTIONS: p[k]=v
    return r
RETIRED=(('afsx',False,'AF-S 不套用 AF-C 的微動過濾','不勾'),('widen',False,'停止容許先嚴後寬','不勾，固定 ±%g mm'%STOP_TOL),('nafkeep',False,'拍完照後停住時間不重新算起','不勾'),('subtype',1,'轉接環 subtype','1，和 LA-EA3 相同'),
    ('stop',True,'省電睡眠','開'),('rechist',True,'記錄歷史修正','開'),('posfix',True,'位置回報修正','開'),('drivescan',True,'Drive 0x3C／掃描 0x1F','開'),('dsspeed',True,'Drive 推力依速度調整','開'),('dsabsorb',True,'同方向 Drive 接續不重新起步','開'))
def drop_retired(p):
    """options that the window does not have any more since version 66 / 67: each to its fixed value.  Returns the lines for those that the file had set otherwise (a stock file: none)"""
    r=['%s → %s'%(n,t) for k,v,n,t in RETIRED if p.get(k,v)!=v]
    if set(p['caps'])!=set(FIXED_CAPS): r.append('宣告的訊息 ID → 移除未實作的，其他照原廠')
    for k,v,_,_ in RETIRED: p[k]=v
    p['wide']=WIDE_DEF; p['caps']=list(FIXED_CAPS); return r if p.get('ver') else []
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
        if v>=59 and img[0x3714+37]&127: p['widen']=bool(img[0x3714+37]&128); p['wide']=round((img[0x3714+37]&127)*UNIT_MM,4)
        if v>=60 and img[0x3714+43]&127: p['pd']=bool(img[0x3714+43]&128); p['pdmm']=(img[0x3714+43]&127)/100.0; p['pdsec']=img[0x3714+49]&127; p['pdph']=bool(img[0x3714+49]&128)
        if v>=62: p['amode']=2 if img[0x3714+179]&0x30 else 0
        if v>=64: p['afsx']=bool(img[0x3714+179]&64)
        if v==62 and img[0x3714+179]>>4&3==2: p['amlook']=0.15          # fixed in that version
        if v>=63 and img[0x3714+55]: p['amlook']=img[0x3714+55]/100.0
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
    need(isinstance(p.get('wide'),(int,float)) and WIDE_MIN-1e-9<=p['wide']<=WIDE_MAX+1e-9,'放寬後的停止容許必須在 %g–%g mm 之間'%(WIDE_MIN,WIDE_MAX))
    need(isinstance(p.get('pdmm'),(int,float)) and PD_MIN-1e-9<=p['pdmm']<=PD_MAX+1e-9,'「相位／對比優先」的範圍必須在 %g–%g mm 之間'%(PD_MIN,PD_MAX))
    need(isinstance(p.get('pdsec'),int) and 1<=p['pdsec']<=PD_SMAX,'「相位／對比優先」的時間必須是 1–%d 秒的整數'%PD_SMAX)
    need(AM_MIN-1e-9<=p.get('amlook',AM_LOOK)<=AM_MAX+1e-9,'「移動超過多少才掃一次」超出範圍 %g–%g mm'%(AM_MIN,AM_MAX))
    need(p.get('amode') in (0,2),'「AF-C 停下後掃一次」只能是 0（不用）、2（使用）')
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
FIXED_CAPS=[i for i in STOCK_CAPS if i not in DROP_CAPS]          # what is declared since version 67, with those that the options add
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
    hdr=hdr[:37]+bytes([wide_steps(user['wide'])|(128 if user['widen'] else 0)])+hdr[38:43]+bytes([int(round(user['pdmm']*100))|(128 if user['pd'] else 0)])+hdr[44:49]+bytes([user['pdsec']|(128 if user['pdph'] else 0)])+hdr[50:55]+bytes([int(round(user.get('amlook',AM_LOOK)*100))])+hdr[56:]          # the unused bytes of the first three entries of the aperture table
    assert len(hdr)==128
    hdr+=struct.pack('<HHBBH',user['kick'],user['creep'],1 if user['fnauto'] else 0,(1 if user['fnsnap'] else 0)|(2 if user['fnstep'] else 0),user['kd'])+struct.pack('<10H',*[int(round(f*100)) for f in sel_values(user)])+struct.pack('<10H',*[int(round(av_of(f))) for f in sel_values(user)])+struct.pack('<HBB',ea_code(user.get('eamin',EA_MIN),EA_MIN,0xFFFF),(1 if user['rechist'] else 0)|(2 if user['posfix'] else 0)|(4 if user.get('native') else 0)|(0 if user.get('natspeed',True) else 8)|(16 if user.get('natnow') else 0)|(32 if user.get('ea9') else 0)|(64 if user.get('soft') else 0)|(128 if user.get('naf') else 0),(1 if user.get('exact') else 0)|(2 if user.get('optea9') else 0)|(4 if user.get('ffa') else 0)|(8 if user.get('steady') else 0)|user.get('amode',0)<<4|(64 if user.get('afsx') else 0))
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
             +struct.pack('<10H',*[naf_limit(f,user['nafnear']) for f in p['focal']])+struct.pack('<10H',*[av]*10)+bytes([user['tol'],int(round(user['naffirst']*10)),1 if user['nafkeep'] else 0,user.get('amode',0)]))
        wc=[min(a,fmx) for a in p['maxap']]
        cfg+=struct.pack('<IH6B',0,0,user['pl13'],1 if user['lib14'] else 0,user['pl15'],user['pl22'],0x44 if user['fl85'] else 4,0)+bytes(wc)+bytes(bcd_wide(a) for a in wc)+struct.pack('<10H',*user['atype'])+bytes(user['nafunit'])+(bytes([int(round(user['pdmm']*100)),user['pdsec']|(128 if user['pdph'] else 0)]) if user['pd'] else bytes(2))+wide_bytes(user)
        cfg=cfg[:166]+bytes([int(round(user.get('amlook',AM_LOOK)*100)),1 if user.get('afsx') else 0])
        assert len(cfg)==NAF_CFG and cur==NAF_AT; place(cfg+base64.b85decode(NAF_CODE))
    # (39) its stop control and steady position on their own, in the same place
    if exact:
        import base64
        cfg=PST_MAGIC+struct.pack('<BBH',(1 if p['unit'] else 0)|(2 if p['drivescan'] else 0)|(4 if steady else 0),0,user['nafnear'])+NAF_STOP+struct.pack('<10H',*[steady_limit(f,user['nafnear']) if steady else 0 for f in p['focal']])+wide_bytes(user)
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
