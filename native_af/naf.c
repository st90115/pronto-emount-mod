/* PRONTO (Fotodiox LM-SONYE MkII, V1.03): focus procedure for the native E-mount declaration, header version 37 and later.
   Runs behind the patches of pronto_core.py, which writes the settings block and the hooks.  MIT licence, as the rest of the tool.
   Protocol: weiziqian/E-mount-protocol-RE.  Report timing, position trace, forecast, distance codes and the layout of the optical file follow
   unclemate/E-mount-impl-on-Techart-EA9 (MIT licence, Copyright (c) 2026 Aylwin Wei; the distance code is its src/focus_dist.c).
   Units: position 1 = 10 um (440 = whole travel); counts = 2.5 um, as the body sees it (+ 0x1000); time in ticks of 10 us. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef signed int s32; typedef signed short s16; typedef signed char s8;
#define R8(a)  (*(volatile u8*)(a))
#define R16(a) (*(volatile u16*)(a))
#define R32(a) (*(volatile u32*)(a))
#define ST 0x200006C4u                         /* motor state of the stock code: +0 direction (2 far, 4 near), +2 done, +3 history, +8 its length, +0xA reported position, +0xC position, +0x10 target */
#define POS  ((s32)R16(ST+0xC))
#define MV R8(0x20000452)                      /* motor running (3) */
#define STATE R8(0x20000451)                   /* 5 = normal loop, 9 / 10 parking */
#define TICK R32(0x20001508)
#define AFMF R8(0x200001F2)                    /* 1 AF, 3 MF (Fn key) */
#define FNSEL R8(0x20000456)                   /* choosing a lens with the aperture dial */
#define MAXP R16(0x20000460)                   /* end of travel */
#define T05 ((volatile u8*)0x200001AEu)        /* frames that go out */
#define T06 ((volatile u8*)0x20000217u)
#define T28 ((volatile u8*)0x20000257u)
#define RX  ((volatile u8*)0x200005A0u)        /* frame from the body */
#define BUF ((volatile u8*)0x20001000u)
#define TXLEN R16(0x2000059A)
#define RAW ((volatile u16*)0x200006DAu)       /* ten samples of the position sensor */
#define DSV ((volatile u8*)0x20001300u)        /* scan / drive state of pronto_core: 0 none, 1 drive, 2 way to the start, 3 sweep; +6 phases waiting, +7 frames until 1F 00, +8 end of the sweep */
#define out  ((void(*)(s32))0x08022651u)       /* thrust, + = toward the near end */
#define brake ((void(*)(void))0x0802212Du)
#define MAGIC 0x37464150u
#define NRING 128
#include "stop.h"
/* settings, written by pronto_core.py: longest time in seconds that a scan waits (0 = two looks, then none), AF-C tolerance (counts), thrust limits of the stock PID (scans, drives),
   closest distance (cm, for the GUI only), stop control, and per lens: focal length (0.1 mm), end of the travel for AF (units, 0 = all of it), reported aperture; arrival tolerance of the GUI (not used here);
   first wait in 0.1 s (0 = 7), 1 = a photo does not start the waiting anew;
   for older bodies the values of version 32: optical file (address, length; 0 = the one the BIN serves anyway), 0x08 pl[13], [14], [15], [22], [85], and per lens the widest aperture (code; BCD on the name plate) and LensType;
   per lens the defocus scale: counts (2.5 um) that one defocus unit of the body stands for (version 58; before, 16 for every lens and 12 from 35 to 75 mm);
   per lens the wider tolerance of the stop control after three pulses (version 59; 1/32 unit, 0 = off);
   pm, pt (version 60): while the contrast AF of AF-C has confirmed a place, Moves to a place within pm (units) of it are left out, until pt seconds after the body has last asked for a scan; pm 0 = off;
   bit 7 of pt (version 61): the other way round, the place of the last Move is kept against scans whose middle is within pm of it, until pt seconds after that Move;
   am (version 62): what AF-C does with small scans while phase detection works: 0 as before, 2 one after the subject has come to rest (1, none, of versions 62 and 63 is gone: the body showed no green frame);
   as (version 64, 65): 1 = one-shot AF without the filters of AF-C (ONEX);
   la (version 63), with am: how far (0.01 mm) the lens has to have been moved for that one scan */
struct CFG { u32 magic; u8 wait,band; u16 kick,creep,near; P2 motor; u16 focal[10],lim[10],ap[10]; u8 tol,fst,keep,am; u32 of; u16 ofl; u8 o13,o14,o15,o22,o85,op; u8 wc[10],np[10]; u16 lt[10]; u8 un[10],pm,pt; u8 rx[10],la,as; };
extern const struct CFG cfg;
struct S { u32 magic; Z2 z; u8 mf,h,bad,ix,rd,mvd,vs,bds,brk,btry,lok,trok,skip,seq,g,nt,trk,an,mi,pb,ld,tv; u16 raw; s32 hold; u32 tm,tc;
  s32 rx; u32 tp,tl,tq,tr[3]; s16 aq[8]; s32 flt; u32 at0,ttrk,mt[8]; u8 row[2],rown[2],qn,tin; u8 qt[4]; u16 qv[4]; u32 tins[8];
  u32 vd; s32 L[9]; s32 disp,fm,fb; u32 fr,per; s32 btg,bx; u32 bt,bmv,vt;
  u8 hold2,pend,pn,sm,qm,cs,idle,act,rel,mvs,dv,rowc,nre,same,dth,rtry,rm,tstop,home,mxo,Tn,wn,sus,idn,psp; u8 pr[14]; u16 pw; u16 bk; s32 Rp,C; u32 tw,T,tl0,tbk,tri,tmo,tsc,twn; s16 r1,r2,rb,cr[4]; s32 lx; u32 lt;
  u32 rn,ri,rt; u16 ring[NRING]; u8 nb,b3,one,np,ok,sk,aw,ws,pd,mvc,ff,fs,fx,go,hb,in; s8 xd; u8 sv,win,pk,li,sr,ct; s16 wl,wu,xs; u16 vc; u16 vo,vw,ve,va,vz,eu; s16 xp,ui,x0,lp,p0; s32 fc,v16,xl; u32 tpr,tsr,tsm,tac,tfr,tff,tvo,tu,thp,tsh; u8 Ti,fd,shot,kn; u32 tcf,tfl; u8 cf,kp,fl,ph; u32 ttm,tds; s32 Rc,bp,bo; u8 ap,bd,bl,cv,nl,bq,ac,dn,gc,sa; s32 Rq; u8 us,ul,un,ua,ur,ug,gv; s16 uq[16],uv[8]; s32 ut,uq_,sw,gp,lm,pA; u32 tgp; u8 gh,lk,pv,gn,sg,mp,dk,sx,dh; s16 c0; u32 tes,tld,tdk; s16 ux[8]; u8 nx; u32 tus,tu0,tuq,tcm; u8 uj; s32 uS; };
#define s ((struct S*)0x20002000u)
/* Bodies older than the A7 IV, such as the A6300 (nb = 0: message 0x01 offers no ID above 0x4C, the highest one of the A6300, and message 0x07 asks with 00, not 08).  Their one-shot AF searches by contrast: a scan, a stream of drives (one in every
   frame), small scans, and moves that may count from where a scan has ended.  The state byte of message 0x04 may not say that it is one-shot AF (b3 = its bit 3 has been seen, one = it is set now).
   So nothing waits as long as it may be one-shot AF (bit 3, or the first 2 s of a half-press), a stream of drives counts as one search, and the lens does not go back by itself after a scan.
   The A6300 (its log): one scan from below the travel to above it, then Stop, and if it has found nothing that was all.  With version 32 it does focus, and with the EA9 firmware it does not either.  So everything an
   older body gets to see is as with version 32: messages 0x01, 0x05, 0x06, 0x08, 0x28 and 0x3A / 0x3B, the time they go out, positions in steps of 10 um (conv() turns its instructions into our counts), the defocus
   scale of the table, all of the travel.  Only the motor control, the steady position at rest and the waiting in AF-C stay.
   With this the A6300 does focus (seen on the camera), but only sometimes.  What the records of some twenty half-presses (versions 43 to 48) and a test file with seven ways for the lens show:
   - It measures by phase first, also when it only offers contrast AF: a scan begins two frames before the place x' it expects (at the speed it asks for: code 4, 6 or 8 = defocus units a frame) and runs on in the direction the lens has to go, to the limit: flags 6 from x' - 2 v up,
     flags 2 from x' + 2 v down.  The defocus scale of the table (10 steps of 10 um) is too large, 4 steps (40 um) is right for the 15 mm lens; the EA9 firmware has 17 of its units of 3 um = 51 um below 35 mm, 30 um up to 75 mm.
   - A lens without the trace inside the frame gives it one position a frame, and it works on at most 16 of them (docs/msg_0x08.md, pl[9]).  It looks while the lens runs, and once more when the scan has come to the limit of the travel.  A scan from 1.0 or 1.5 mm to the lower limit, a little
     beyond infinity (12 to 16 frames), has worked 20 of 20 times; up over all of the travel takes this lens some 33 frames, and what was sharp is long gone at the end: 1 of 5.  A scan that ends before the limit (version 49) is not over for the body: it drives on the same way,
     away from the subject.  So the travel it is told is not longer than what a scan can do in 16 frames: from LOV beyond infinity to the closest distance of the settings + 0.6 mm.
   - It takes a peak only if the lens runs the way it has asked for.  From a sharp place that works as well (version 49).
   - A sweep has to look like one: phase 20 when the lens is in the window and at speed, every reported position a step farther than the last one.
   - Version 50 on the camera: most half-presses from a sharp place get there (those in the record are all scans up); some fail after the first scan, others after a small scan.  It may decide while the scan is still running, or after its end.  The places found
     differ by 0.15 mm: 17 steps between two pictures are too many for the peak of a wide open lens.
   - Version 51, slower around the expected place and with longer small scans: steadier in use, sharp pictures; scenes of low contrast fail more often (no comparison under the same conditions).  The state byte is 0x40 from the first instruction on (bit 3 is not set), and
     bit 6 goes off as soon as it gives up, also with the button still down.  Two failures in the record have begun at the same place: after a failure the lens had gone back to where the half-press had begun.  It has to be somewhere else when the button is pressed again.
   - AF-C has not been recorded on this body.  On the A7 IV it is one small scan after the other at the edge of the frame, with 0x41 in the state byte (one-shot AF: 0x48, on the A6300 0x40): so with bit 0 set at the first instruction (ct), after three small scans in a row, or if a scan was still running,
     a Stop is the button that has been let go, and not a search that has failed.  The lens then goes to the middle of the last small scan, where the picture is sharp.
   So: full thrust (18 to 20 steps a frame), but only 8 to 10 from the start to ZB steps behind the place it expects (xs), if the scan goes up or the lens has stood close to that place (vc; a scan stays below 17 pictures), the run-up of 28 steps with phase 10; upwards from infinity there is no room for it, so what is reported runs up instead (va, v16) while the lens gains speed.
   Infinity is reported as 0x1000 + VB, the lower limit is LOV steps below it: a scan may begin or end there, and the body gets samples on both sides of a peak close to infinity.  That part of the range is not there: the lens stands at the infinity stop and only what it reports goes on (vo).
   (The infinity of an M lens lies some 0.2 to 0.3 mm out from the stop of this adapter.)  With phase detection alone (three moves in a row) the limit is at infinity (pd).
   Phase 10 of a scan has to go out: without it the body does not take phase 30 as the end of the scan and waits for ever.
   A scan that has run to its end with nothing after it has failed, and so have drives to the near end: the lens goes back to infinity (ws: 1 = the last instruction was a scan between two ends, 2 = drives, 3 = the scan has been stopped on the way) */
#define OLD (!s->nb)
#define YOUNG (TICK-s->tpr<200000)
#define VB 90                                  /* older body: infinity is reported as 0x1000 + this (steps of 10 um), and the lower limit is 0x1000 */
#define OSC (lim((3*cfg.un[s->ix]+4)/12,1,63))          /* and its defocus scale, whole steps of 10 um per unit: up from two thirds of a step (too small only takes one more move, too large may go back and forth) */
#define OTUNED 4                                /* the speed of its small scans has been found with this scale and does not grow with a larger one */
#define RUNUP 28                               /* steps from rest to full speed */
#define PARK 90                                /* nothing found: the lens waits here, out of focus for all but the closest subjects */
#define VQ 240                                 /* the part of a scan beyond infinity: ticks a step (7 steps a frame) */
#define VC 40                                  /* slowest speed of the first part of a scan, 1/16 step per 5 ms: 0.08 mm a frame */
#define ZB 14
#define EXT 14                                 /* a small scan begins and ends so many steps outside its window: a lens with run-up and run-out does so, too, and the picture gets clearly less sharp at both ends */
#define SLV 30                                 /* small scans of an older body in AF-C: speed (as VC), what comes on at both ends, run-up (+ RUNUP * speed / 86), run-out */
#define SLE 9
#define SLU 4
#define SLB 10
#ifndef WAY
#define WAY 0                                  /* the test file has other ways */
#endif
#define VM 62                                  /* speed of a drive, 1/16 step per 5 ms: 0.13 mm a frame */
#define LONG 260                               /* more travel than this (steps) cannot be scanned in 16 frames: a window of SPAN then (win, wl .. wu).  Not tried on a camera yet */
#define SPAN 240
#define LOV 40                                 /* how far beyond infinity the travel goes that it is told */
static s32 iabs(s32 x){return x<0?-x:x;}
static s32 lim(s32 v,s32 a,s32 b){return v<a?a:v>b?b:v;}
static void put16(volatile u8*p,u32 v){ p[0]=v; p[1]=v>>8; }
static u32 lens(void){ u32 i=R8(0x20000432); return i>9?0:i; }
#define CMAX ((s32)MAXP*4)
#define SCALE (cfg.un[s->ix])                  /* defocus scale in counts, from the settings */
#define TUNED 16                               /* that of versions 54 to 57 (40 um per unit): what counts as a slow scan does not depend on a larger one */
#define BAND (cfg.band)                        /* AF-C: corrections of a standing lens up to this are left out (counts) */
#define BIG (BAND*7/3)
/* the infinity of an M lens lies some 0.3 to 0.4 mm out from the stop of this adapter (places that the A6300 has found with the 15 mm lens) */
#define INF 35
/* one-shot AF of a body like the A7 IV, option of version 65: none of the filters of AF-C, which would stay on for 10 s after it and leave small corrections out (version 64 had a tighter stop, 0.015 mm, with it: more white frames on the camera) */
#define ONEX (cfg.as&&s->nb&&(RX[16]&8||s->one))
/* ---- subject distance u units out from the stop, counted from that infinity (version 57; before, from the stop): code 384 + 64 log2(m), infinity 0x700; -32 x dioptres */
static s32 lg(u32 x){ s32 e=31-__builtin_clz(x),fr=0,i; u32 m=e<=14?x<<(14-e):x>>(e-14); for(i=0;i<7;i++){ m=(m*m)>>14; fr<<=1; if(m>=2u<<14){ m>>=1; fr|=1; } } return ((e<<7)+fr+1)>>1; }
static u32 dmm(s32 u){ u32 f=cfg.focal[lens()],x=u>INF?(u-INF)*10:0; return x?(f/10)*(f*100+x)/x:0; }
static u32 dcode(s32 u){ u32 d=dmm(u); return d?lim(384+lg(d)-638,0,0x700):0x700; }
static u32 dcoarse(s32 u){ u32 d=dmm(u); return d?(u8)lim(-(s32)((32000+d/2)/d),-128,-1):0xFF; }
/* ---- position: one reading of ten samples per 0.2 ms; results in 1/16 unit */
static s32 pos64(s32 a){ volatile u16*T=(volatile u16*)0x200002EAu; s32 n=R16(0x20000462),i; for(i=0;i<n;i++) if((s32)T[3*i+1]*64<=a) break; if(!i) return 0; if(i>=n) return T[3*(n-1)]*16; if(!T[3*i+2]) return T[3*i]*16;
  return T[3*i]*16-(a-T[3*i+1]*64)*5/(2*T[3*i+2]); }
static u32 rsum(u32 a,u32 n){ u32 q=0,i; for(i=1;i<=n;i++) q+=s->ring[(s->ri+2*NRING-a-i)%NRING]; return q; }
static int PP(u32 a,u32 n){ if(n>s->rn) n=s->rn?s->rn:1; if(a+n>s->rn) a=s->rn-n; return pos64(rsum(a,n)*32/(5*n)); }
/* position while moving: straight line through the last 104 readings (21 ms) in groups of 4; at(age in ticks) = position in counts */
#define NG 26
static s32 posx(s32 a){ volatile u16*T=(volatile u16*)0x200002EAu; s32 n=R16(0x20000462),i; for(i=1;i<n-1;i++) if((s32)T[3*i+1]*64<=a) break; if(!T[3*i+2]) return T[3*i]*16; return T[3*i]*16-(a-T[3*i+1]*64)*5/(2*T[3*i+2]); }
static void fit(void){ s32 k,y,a=0,b=0; s->fr=s->rt; if(s->rn<NG*4){ s->fm=PP(0,20)*256; s->fb=0; return; } for(k=0;k<NG;k++){ y=posx(rsum(k*4,4)*8/5); a+=y; b+=(2*k-(NG-1))*y; } s->fm=a*256/NG; s->fb=b*256/5850; }
static s32 at(s32 age){ return lim((s->fm+s->fb*(age-(s32)(TICK-s->fr)-12-30-40*(NG-1))/40+512)>>10,0,2000); }
static void sample(void){ u32 t=TICK,i,q,g; if(t-s->rt<20) return; g=(t-s->rt)/20; if(g>50){ s->rn=0; s->h=0; s->tm=t; g=1; s->rt=t; } else s->rt+=g*20;
  for(q=0,i=0;i<10;i++) q+=RAW[i]; while(g--){ s->ring[s->ri]=q; s->ri=(s->ri+1)%NRING; if(s->rn<NRING) s->rn++; } }
/* the stock position routine (every 1 ms and at frame sync) in three pieces.  At rest the position stands still: h = 1, hold in counts */
__attribute__((section(".text.favg"),used)) u32 favg(void){ u32 q;
  if(s->magic!=MAGIC||!s->rn) return ((u32(*)(void))0x080221D5u)();
  q=s->rn<16?s->rn:16; return (rsum(0,q)+q*5)/(q*10); }
__attribute__((section(".text.fpos"),used)) u32 fpos(u32 adc){ u32 t=TICK; s32 x;
  if(s->magic!=MAGIC||!s->rn) return ((u32(*)(u32))0x080204F9u)(adc);
  if(MV){ if(s->h!=2) s->h=0; s->tm=t; s->bad=0; }
  else if(s->h==2){ s->h=1; s->tc=t; }
  else if(!s->h){ if(s->rn>=NRING && t-s->tm>=2000 && (iabs(PP(0,40)-PP(60,40))<24||t-s->tm>15000)){ x=PP(0,100); s->hold=(x+2)>>2; s->h=1; s->bad=0; s->tc=t; } }
  else if(t-s->tc>=500){ s->tc=t; x=PP(0,100); if(iabs(x-s->hold*4)>(s->hold<48?48:20)){ if(++s->bad>=6) s->h=0; } else s->bad=0; }
  if(s->h==1) return (s->hold+2)>>2;
  return (PP(0,16)+8)>>4; }
__attribute__((section(".text.frep"),used)) void frep(void){ if(s->magic!=MAGIC||!s->rn){ R16(ST+0xA)=0x1000+POS*4; return; } R16(ST+0xA)=0x1000+(s->h==1?s->hold:lim((PP(0,16)+2)>>2,0,2000)); }
/* ---- motor */
#define UTURN 3
#define UTH 25
#define UFA 16
#define USW 10
#define UMAX 2
#define OUT(u) out(-(u))
#define BRK() brake()
#include "stop.h"
#define VDHIGH (R16(0x40020410)&0x40)
/* A7 IV: where the travel for AF ends, 0 = all of it.  The closest distance counts from the infinity of the lens */
static s32 la(void){ s32 l=cfg.lim[s->ix]; return l?l+INF:0; }
/* older body: closest distance of the settings + 0.5 mm, at least 1.5 mm (0 in the settings = all of the travel) */
static s32 xa(void){ s32 l=cfg.lim[s->ix]; return l?lim(l+50,150,MAXP):MAXP; }
/* the end of the travel an older body is told: where a scan ends; all of it (a little less, so that the lens gets there for certain) in MF and if the settings do not give a distance */
static s32 xu(void){ return AFMF==3?MAXP-8:s->win?s->wu:lim(xa()+8,0,MAXP-8); }
static s32 xd(void){ return s->win?s->wl:-LOV; }
/* the part beyond infinity: what is reported goes on while the lens stands at the stop, 1 step per q ticks (40 = 42 steps a frame); 0 = there */
static int vrun(s32 to,s32 q){ s32 v=s->vo,n=(TICK-s->tvo)/q; if(n>20){ n=1; s->tvo=TICK; } else s->tvo+=n*q; s->vo=v<to?lim(v+n,0,to):lim(v-n,to,v); return s->vo!=to; }
/* scan (2 the way to the start, 3 the sweep) and a drive to a limit (1): run, brake early enough to stand near the target, done when slow */
static void leg(u8 ds,s32 tg){ s32 dir=R8(ST)==2?1:-1,x,v,rem; u32 t=TICK; R32(0x2000043C)=0;
  if(ds==2&&s->sm==1){ s32 p=PP(0,16); s->sm=2; tg=s->r1; R16(ST+0x10)=tg; R16(0x20001308)=s->r2; dir=tg*16>p?1:-1; R8(ST)=dir>0?2:4; }          /* a small scan has its own ends */
  if(s->bds!=ds||s->btg!=tg){ s->bds=ds; s->btg=tg; s->brk=s->btry=0; s->bt=s->bmv=t; s->bx=-9999; if(ds==2) OUT(dir*5040); return; }
  if(t-s->bt<50) return; s->bt=t; x=PP(0,16); v=(x-PP(25,16))*dir; rem=(tg*16-x)*dir;        /* v in 1/16 unit per 5 ms */
  if(ds==3&&s->sm){ rem=(s->rb*16-x)*dir-(s->rb?0:20); if(x<s->lx-16){ s->lx=x; s->lt=t; } if(!s->brk&&(rem<=0||(!s->rb&&x<160&&t-s->lt>6000))){ BRK(); s->brk=1; s->tvo=t; }           /* small scan: at speed to the end of the window, brake there; or at the infinity stop, when it stands 60 ms */
    if(s->brk&&s->ve&&x<320){ BRK(); s->bmv=t; if(vrun(s->ve,40)) return; } }
  if(iabs(x-s->bx)>64){ s->bx=x; s->bmv=t; } else if(t-s->bmv>40000) goto end;                    /* blocked */
  if(!s->brk){ if(ds==3&&s->sm) return; if(rem<=32||(v>0&&rem*5<=v*24)){ BRK(); s->brk=1; } return; }
  BRK(); if(v>25) return; if(rem>160&&s->btry<3){ s->lx=99999; s->btry++; s->brk=0; s->bmv=t; if(ds==2) OUT(dir*5040); return; }
  end: BRK(); s->bds=0; s->brk=0; R8(ST)=0; }
/* the same for scans between two ends and drives of an older body, by thrust alone: a set point makes a slow lens stop and go.  Scans at full thrust, drives with some 4000 (ui trims it).
   va: how far beyond infinity a scan begins, vz: how far a scan or a drive goes there */
static void oleg(u8 ds,s32 tg){ s32 dir=R8(ST)==2?1:-1,x,v,rem,q; u32 t=TICK; R32(0x2000043C)=0;
  if(ds==2&&s->sm==1){ s->sm=2; R16(ST+0x10)=tg=s->r1; R16(0x20001308)=s->r2; dir=tg*16>PP(0,16)?1:-1; R8(ST)=dir>0?2:4; }          /* a small scan has its own ends */
  if(ds==1&&dir>0) R16(ST+0x10)=tg=s->eu=lim(xu()+8,0,MAXP);          /* a drive up: to the limit it has been told */
  if(ds==1&&dir<0){ s->eu=999; if(xd()>0) R16(ST+0x10)=tg=xd()-8; }
  if(s->bds!=ds||s->btg!=tg){ s->bds=ds; s->btg=tg; s->brk=s->btry=s->go=s->hb=0; s->fs=1; s->ui=0; s->tvo=t; }
  if(!s->go){ if(ds==3&&dir>0&&s->va&&!s->vo) s->vo=s->va; if(ds==3) s->va=0; if(ds!=3&&dir>0&&s->vo){ BRK(); s->brk=1; if(vrun(0,40)) return; s->brk=0; }           /* back from beyond infinity first */
    s->go=1; s->fx=0; s->v16=s->vo*16; s->xl=PP(0,16); s->tvo=s->bmv=s->lt=t; s->bt=s->tu=t-500; s->bx=-9999; s->lx=99999; if(!s->vo&&(tg*16-PP(0,16))*dir<=48&&(tg>1||s->pd)) goto end; }
  if(t-s->bt<50) return; s->bt=t; x=PP(0,16); v=(x-PP(25,16))*dir; rem=(tg*16-x)*dir;
  if(ds==3&&dir>0&&s->v16>0){ q=t-s->tvo; if(q>=100){ s->tvo=t; rem=0; if(s->v16<=160){ if(x>s->xl){ rem=x-s->xl; s->xl=x; } } else s->xl=x; q=q*16/100; rem=q-rem; s->v16-=rem>q/8?rem:q/8+1; if(s->v16<0) s->v16=0; s->vo=(s->v16+8)>>4; }          /* what is reported runs at 17 steps a frame all the time; the lens starts when 10 of them are left */
    if(s->v16>160) BRK(); else OUT(5040); s->bmv=t; return; }
  if(dir<0&&tg<=1&&rem<=320){ if(!s->brk){ if(x<s->lx-16){ s->lx=x; s->lt=t; } if(x<=24||t-s->lt>1000){ s->brk=1; s->tvo=t; } }          /* the infinity stop, then the part beyond it */
    if(s->brk){ BRK(); if(ds==2?s->va&&vrun(s->va,40):!s->pd&&vrun(s->vz,ds==3?VQ:s->vo<40?100:40)) return; goto end; } }
  if(iabs(x-s->bx)>64){ s->bx=x; s->bmv=t; } else if(t-s->bmv>40000) goto end;                    /* blocked */
  if(!s->brk){ if((dir>0||tg>1)&&(rem<=32||(v>0&&rem*5<=v*24))){ BRK(); s->brk=1; return; }
    q=ds==1?VM:ds==3?s->sv:0; if(ds==3&&!q&&s->vc&&(s->xs*16-x)*dir>-ZB*16) q=s->vc;          /* slower up to the place it expects */
    if(!q||(ds==3&&!s->fx&&v*3<q)){ OUT(dir*5040); return; }          /* scans at full thrust; small ones too until they are at speed (fx) */
    s->fx=1; if(v>q*2) s->hb=1; if(s->hb){ BRK(); if(v<q*3/2) s->hb=0; return; }          /* too fast from the part before */
    if(t-s->tu>=500){ s->tu=t; s->ui=lim(s->ui+(q-v)*3/2,-800,2000); } OUT(dir*(2500+(q-29)*45+s->ui)); return; }
  BRK(); if(v>25) return; if((rem>320||(ds==2&&s->sv&&iabs(rem)>80))&&s->btry<3){ s->btry++; s->brk=0; s->bmv=t; if(rem<0) R8(ST)=6-R8(ST); return; }          /* the start of a small scan within 5 steps */
  end: BRK(); s->bds=s->brk=s->fs=s->fx=s->hb=0; R8(ST)=0; }
__attribute__((section(".text.mstall"),used)) void mstall(void){
  s32 tg=R16(ST+0x10),t16; u8 ds=DSV[0];
  if(s->magic==MAGIC && !s->z.on) s->h=0;
  if(s->magic==MAGIC && STATE<9 && R8(ST) && ds>=1 && ds<=3){ s->z.on=0; if(OLD) oleg(ds,tg); else leg(ds,tg); return; }
  s->bds=s->brk=s->fs=s->hb=0;
  if(s->magic!=MAGIC || STATE>=9 || ds || tg<2 || tg>437 || !R8(ST)){ s->z.on=s->ff=0; ((void(*)(void))0x080216E9u)(); return; }
  R32(0x2000043C)=0; t16=s->fx||(s->tv&&(s->raw>>2)==tg)?s->raw*4:tg*16;
  if(OLD&&!s->z.on){ s32 x=PP(0,10),v=x-PP(25,10),d=t16-x; if(!s->ff&&iabs(d)>1600){ s->ff=d>0?1:2; s->tff=TICK; }          /* older body, more than 100 units (back from the end of a scan): full thrust to 40 units before the braking distance */
    if(s->ff){ if(s->ff==2){ d=-d; v=-v; } if(d>640+v*5&&TICK-s->tff<80000){ OUT(s->ff==1?5040:-5040); return; } s->ff=0; } }
  s->z.w=cfg.rx[s->ix];
  if(c2step(&s->z,&cfg.motor,t16,TICK)){ R8(ST)=0; if(iabs(PP(0,20)-PP(40,20))<24){ s->hold=(PP(0,60)+2)>>2; s->h=2; } }      /* report where it is, not where it should be */ }
__attribute__((section(".text.mpid"),used)) void mpid(void){ if(s->magic==MAGIC && (s->z.on||s->brk||s->bds==2||s->ff||s->fs)) return; ((void(*)(void))0x0802177Du)(); }
/* AF-C: the lens has turned round.  Three times within 2 s = it swings: do only 3/4 of what is asked from now on (again and again, down to 5/16; back to all of it after 3 s without a request) */
/* Version 69: steady() below takes over after the third time within 3 s */
static void turned(void){ u32 t=TICK; if(!s->trk||DSV[0]||!s->mvs) return; if(t-s->tus>300000) s->ur=0; if(!s->ur) s->tus=t; if(s->ur<9) s->ur++; if(s->ur>=UTURN&&!s->us&&s->dn&&!ONEX){ s->us=1; s->ul=s->un=s->ua=0; s->uq_=s->sw=0; s->ug=16; s->tcm=t; s->ut=-1; } if(s->nt<3) s->nt++; s->tr[0]=s->tr[1]; s->tr[1]=s->tr[2]; s->tr[2]=t; if(s->nt==3&&t-s->tr[0]<200000){ s->nt=0; s->g=s->g*3/4; if(s->g<5) s->g=5; } }
/* ---- frame sync: positions at the eighths of the last frame; fields of message 0x05 */
__attribute__((section(".text.vdpos"),used)) void vdpos(void){
  u32 t=TICK,per,k,b; s32 u,x; ((void(*)(void))0x08021209u)(); if(s->magic!=MAGIC) return;
  per=t-s->vd; s->vd=t; k=per>=750&&per<=3750; if(per>3000) per=3000;
  { u8 ok=s->lok; s->per=per; s->lok=s->rn>=NRING; s->trok=ok&&s->lok&&k; fit();
    for(b=0;b<=8;b++) s->L[b]=s->h==1?s->hold:at(per*(8-b)/8);
    s->disp=s->trok?s->L[8]-s->L[0]:0; }
  s->mvd=MV!=0;
  if(!MV&&R8(ST+2)){ if(s->qm){ s->qm=0; R8(ST+2)=0; R8(ST+8)=0; } else if(s->cs){ s->cs=0; R8(ST+3)=0x1C; } }        /* a move of our own is not reported; one that stands for a Stop is answered as a Stop */
  x=s->L[8]; if(AFMF!=3){ if(s->rd!=2 && x>s->rx) { if(s->rd==1||x>s->rx+12){ s->rd=1; s->rx=x; } } else if(s->rd!=1 && x<s->rx){ if(s->rd==2||x<s->rx-12){ s->rd=2; s->rx=x; } }
    if(s->rd==1 && x<s->rx-12){ s->rd=2; s->rx=x; turned(); } else if(s->rd==2 && x>s->rx+12){ s->rd=1; s->rx=x; turned(); } }
  if(OLD){ u32 w=cfg.wc[s->ix],a=4096-256+32*w; static const u8 Z[7]={11,21,22,23,24,32,33};           /* the values of version 32.  Aperture: the one the body has asked for, not wider than the widest */
    T05[50]=T05[57]=T28[29]=T28[36]=w; if((u32)(T05[6]|T05[7]<<8)<a){ put16(T05+6,a); put16(T05+8,a); } T05[101]=2; for(k=0;k<7;k++) T06[Z[k]]=0; put16(T06+13,0x1000+VB+(s->pd||AFMF==3?0:xd())); put16(T06+15,0x1000+VB+xu()); T06[19]=OSC; T06[20]=0; return; }
  u=lim((x+2)>>2,0,440);
  put16(T05+26,b=dcode(u)); T05[29]=dcoarse(u); put16(T05+34,dcode(lim(MAXP,0,440))); put16(T06+13,0x1000); put16(T06+15,0x1000+CMAX); T05[60]=x>>8; put16(T28+6,b); T28[9]=T05[29];
  if(!FNSEL) { put16(T05+6,cfg.ap[s->ix]); put16(T05+8,cfg.ap[s->ix]); }         /* aperture: always the same, there is nothing to close */
  T05[83]=s->rown[0]; T05[84]=s->rown[1]; { static const u8 R[14]={6,6,12,12,18,18,10,10,20,20,30,30,50,50}; k=s->rown[1]-7u; T05[86]=k<14?R[k]:0; } s->rown[0]=s->row[0]; s->rown[1]=s->row[1];
  T06[19]=SCALE; T06[20]=0; }
/* ---- message 0x06, just before it is queued: motion state, position now, forecast one frame ahead, trace, answers to queries */
__attribute__((section(".text.q06"),used)) void q06(u32 id,u32 b,u32 len,u32 dly){
  if(s->magic==MAGIC&&len==50&&T06[45]==0x1D){ if(s->qm){ s->qm=0; len=48; T06[1]=48; T06[47]=0x55; } else if(s->cs){ s->cs=0; T06[45]=0x1C; T06[46]=1; } }        /* the move has ended between frame sync and here */
  if(s->magic==MAGIC&&OLD){ s32 x,p,top=xu(); u32 k,g=R16(ST+0x10); u8 m=MV!=0,d=R8(ST); if(s->h==1) x=s->hold; else { fit(); x=at(0); } x=(x+2)>>2; k=0x82; if(m) k=0x02;
    else if(g<=1&&x<=3){ x=0; if(s->pd||AFMF==3) k=0xD2; } else if((s32)g>=top&&x+16>=top){ k=0xAA; x=top; }          /* flags as version 32: end of the travel only when it has been sent there */
    p=x-s->vo; if(s->xd&&DSV[0]==3){ if(T06[31]==0x20||(T06[31]==0x10&&!DSV[6])){ if((p-s->x0)*s->xd>=0) s->in=1; T06[31]=s->in?0x20:0x10; } if((p-s->lp)*s->xd<=0) p=s->lp+s->xd; s->lp=p; }
    p=lim(p,AFMF==3?-LOV:xd(),top); put16(T06+8,0x1000+VB+p); put16(T06+26,0x1000+VB+p); T06[6]=k; T06[7]=m&&(d==2||d==4)?d:0; for(k=0;k<7;k++) T06[38+k]=0; s->qn=0; }
  else if(s->magic==MAGIC){ u8 run=MV!=0||s->mvd; s32 now,tg,left,dir,d=0,k; if(s->h==1) now=s->hold; else { fit(); now=at(0); } 
    tg=s->tv&&(s->raw>>2)==R16(ST+0x10)?s->raw:R16(ST+0x10)*4; left=run&&MV?tg-now:0; dir=left>0?1:left<0?-1:0;
    if(run&&dir&&s->disp*dir>=-8){ s32 v=s->disp*dir,c; if(v<0) v=0; d=v+(v<72?(72-v)*28/100:0); if(DSV[0]==3&&R32(0x20001344)){ c=R32(0x20001348)*s->per/32000+1; if(d>c) d=v>c?v:c; } if(d>left*dir) d=left*dir; }
    put16(T06+8,0x1000+lim(now+dir*d,0,2000)); put16(T06+26,0x1000+now);
    T06[6]=(run?0x02:0x82)|(now<=37?0x10:0)|(now>=CMAX-37?0x08:0);
    T06[7]=!run?0:s->disp>=8?2:s->disp<=-8?4:dir>0?2:dir<0?4:0;
    for(k=0;k<7;k++) T06[38+k]=s->trok?lim(s->L[k+1]-s->L[k+2],-128,127):0;
    while(s->qn && len+3<=64){ T06[len-3]=s->qt[0]; put16(T06+len-2,s->qv[0]); len+=3; T06[1]=len; T06[len-1]=0x55; s->qn--; for(k=0;k<s->qn;k++){ s->qt[k]=s->qt[k+1]; s->qv[k]=s->qv[k+1]; } } }
  ((void(*)(u32,u32,u32,u32))0x080223E1u)(id,b,len,dly); }
/* message 0x05: right after the frame sync; to an older body always the short one, at the time of the stock code */
__attribute__((section(".text.q05"),used)) void q05(u32 id,u32 b,u32 len,u32 dly){ if(s->magic==MAGIC){ if(s->nb) dly=2; else len=105; } ((void(*)(u32,u32,u32,u32))0x080223E1u)(id,b,len,dly); }
/* message 0x3B: sequence number of the request + 1, as the EA9 (called after the frame has been built); an older body gets the file of version 32 */
__attribute__((section(".text.fix3b"),used)) void fix3b(u32 id,u32 len){ u32 q=0,i; if((id!=0x3B&&id!=0x3A)||s->magic!=MAGIC) return;
  if(OLD){ if(!cfg.of) return; if(id==0x3A) put16(BUF+7,cfg.ofl+16); else for(i=0;i<488;i++) BUF[9+i]=i<cfg.ofl?R8(cfg.of+s->ix*cfg.ofl+i):0; } else { if(id==0x3A) return; BUF[4]=s->seq; }
  for(i=1;i<len-3;i++) q+=BUF[i]; put16(BUF+len-3,q); }
/* ---- messages from the body */
static u32 rsz(u8 t){ switch(t){ case 0x1C: return 1; case 0x1D: return 5; case 0x1F: return 14; case 0x22: case 0x2E: case 0x2F: return 3; case 0x34: return 24; case 0x3C: return 8; case 0x4A: return 12; } return 0; }
static s32 here(void){ return s->h==1?s->hold:s->L[8]; }
#define U16(i) ((s32)(r[i]|r[(i)+1]<<8))
/* an instruction of an older body, in steps of 10 um, turned into ours: positions, relative moves (also those in defocus units), the ends and the speed of a scan.  Positions are counts from infinity, < 0 = beyond it */
static s32 pp(s32 v){ return lim(v-0x1000-VB,-LOV,MAXP)*4; }
static void conv(volatile u8*r){ u8 m=r[4]&7; s32 f=4*(m==6?T06[19]:1),p,n=here()-s->vo*4;
  if(r[0]==0x1D){ if(m&&m!=4&&m!=6) return; if(++s->mvc>=3) s->pd=1;          /* moves only: phase detection has taken over */
    s->ve=s->vw=0; if(m){ p=lim((s16)U16(1)*f,-32000,32000); if(!s->vo&&(n+p>=0||s->pd)){ put16(r+1,p); r[4]=(r[4]&0xF8)|4; return; } p+=n; } else p=pp(U16(1));
    if(s->win&&(p<s->wl*4-16||p>s->wu*4+16)) s->win=0; s->vo=0; if(p<0&&!s->pd) s->vw=(2-p)>>2; put16(r+1,0x1000+lim(p,0,CMAX)); r[4]&=0xF8; }
  else if(r[0]==0x1F){ s->pd=s->mvc=s->vw=0; if(r[1]&1){ put16(r+5,lim(U16(5)*4,0,0x7FFF)); put16(r+7,lim(U16(7)*4,0,0x7FFF)); s->fc=pp(U16(12)); put16(r+12,0x1000+lim(s->fc,0,CMAX)); }
    else { p=2*(r[4]&0x7f)*T06[19]; s->xp=r[1]&8||!(r[4]&0x80)?-999:((r[1]&7)==6?U16(7)+p:U16(5)-p)-0x1000-VB; put16(r+5,0x1000+pp(U16(5))); put16(r+7,0x1000+pp(U16(7))); } r[4]=lim((r[4]&0x7f)*(r[4]&0x80?lim(T06[19],1,OTUNED):1)*4,1,127); }
  else if(r[0]==0x3C){ s->pd=s->mvc=s->vw=0; s->vz=LOV; } }
static void rec(void){ s->tv=0; s->bds=s->brk=s->qm=s->cs=s->sm=s->mxo=s->ff=s->fx=s->fs=s->ve=s->hb=s->xd=0; }                /* another record takes over */
/* a correction that goes back on the last one is made 5/8 as large: a gain that is too high would keep the lens swinging.  One that goes the same way again: the gain may grow */
static s32 turn(s32 to){ s32 d=to-s->hold; u8 k=d>0?1:2; if(s->ld&&TICK-s->tl<150000&&iabs(d)<=100){ if(s->ld!=k) to=s->hold+d*5/8; else if(s->g<16) s->g++; } s->ld=k; s->tl=TICK; s->flt=to; return to; }
/* State byte of message 0x04 (RX[16]), as recorded from the A6300 and the A7 IV in native and in adapter mode (version 68): 48 and then 49 while the body focuses for the first time, 09 after that, whether the frame is green or white, 08 when the
   button has been let go; 0B / 0A instead of 09 / 08 while a movie is recorded.  It is the same in AF-C and AF-S.  (41 has been read from the A7 IV in AF-C before, 40 from the A6300 in AF-S.)  What is different: after 09 AF-S asks for nothing
   any more, AF-C goes on.  So RUN: the button is down; dn: 09 has been seen; ac: an instruction has come after that, or there have been small scans for more than 10 s: AF-C */
#define RUN (RX[16]&0x41)
#define AFC (s->ac||(!(RX[16]&8)&&(s->nb||s->ct)))
#define ONCE (cfg.am&&AFC)
#define HELD (OLD&&RUN&&s->dn>=3)                /* version 72: an older body, content once (09) since the button has been pressed, and still down */
/* Version 74, an older body where it only has contrast: while its scan waits it says nothing, so a new subject is seen only with the next look, and then it takes some six scans that find nothing until the body searches.  With 5 and 10 s between the looks and two
   scans more (versions 71 to 73) three of four new subjects were not followed within 15 s (simulation).  Now 2, 3 s and then half of cfg.wait, and up to six scans in a row as long as the middle stays the same */
static u32 grest(void){ u32 N=cfg.wait*50000u,T=s->lk?2*N:s->gc==0?200000:s->gc==1?300000:N; if(s->gc<9) s->gc++; return T<N||s->lk?T:N; }
/* everything about the scans from the start again; press: also a new half-press */
#define PF (cfg.pm&&cfg.pt&0x80)              /* phase first */
#define PT ((cfg.pt&0x7f)*100000u)
static void fresh(void){ s->ap=s->bd=s->bl=s->cv=0; s->bo=0; s->ph=s->cf=s->kp=s->fl=s->gh=0; s->hold2=s->pend=s->mvs=s->dv=s->rowc=s->same=s->tstop=0; s->bk=0; }
static void press(void){ fresh(); s->wn=s->sus=s->shot=0; s->np=1; s->mp=s->dk=s->sx=s->dh=s->bq=s->ac=s->dn=s->gn=s->gv=s->pv=s->lk=0; }
/* A photo: the body sends 0x0A 0x0B 0x1B 0x28 0x19 0x19 0x28 0x0B 0x0A (seen from an a9 II; the first 0x0A is all zero with the A7 IV, and the stock code is in state 7 up to the last one).  0x0A is part of the
   handshake, too, so the waiting starts anew after every photo.  With cfg.keep it goes on: from 0x0A or 0x1B until 0.3 s after the last of these messages nothing is taken for the button let go and no scan
   that has been waiting begins, and the first instruction after that belongs to what was before the photo.  It is not known yet whether the body switches AF off for the photo (state byte), so while the lens
   waits the button counts as let go only after OFFN frames, not 3 */
#define SHOT (s->shot&&TICK-s->tsh<30000)
#define OFFN 15
/* small scans: up to 10 units per frame; faster over less than 40 units to each side: with 10 */
static int slow(volatile u8*r){ s32 v=r[4]&0x7f,b=r[4]&0x80; if(v*(b?lim(T06[19],1,TUNED):1)>40&&(U16(5)>160||U16(7)>160)) return 0; if(v*(b?T06[19]:1)>40) r[4]=40; return 1; }
static void ends(volatile u8*r){ s32 c=U16(12)-0x1000,n=MAXP; s->sg=0;
  if(OLD){ s32 h=(s->fc+U16(5))/4,l=(s->fc-U16(7))/4,v=r[4]&0x7f; s->vo=0; s->sm=1;          /* older body: from C + A down to C - B, a little slower than it asks for (it needs more than three pictures of it), as a sweep of oleg(): phase 20 from just before C + A on */
    u8 sl=(s->ac||(s->mp&&s->rowc>=1))&&WAY!=3; s->sv=lim(v*9/10,24,86); v=RUNUP*s->sv/86+8; if(sl){ if(s->sv>SLV) s->sv=SLV; v=RUNUP*s->sv/86+SLU; }          /* version 71, AF-C: at half the speed, 0.06 mm a picture and not 0.12: the peak is between two pictures, and the run-up and run-out are shorter, too */ if(s->xs!=-999&&iabs(s->fc/4-s->xs)<=30){ if(h<s->xs+6) h=s->xs+6; if(l>s->xs-6) l=s->xs-6; }          /* the place it has expected is always inside */
    h=lim(h+(sl&&!s->ap?SLE:EXT),8,MAXP-RUNUP); l-=sl&&!s->ap?SLE:EXT; s->x0=h; s->lp=999; s->xd=-1; s->in=0; s->va=0; s->vz=l<0?lim(8-l,0,LOV):0; s->r1=h+v; s->r2=l>(sl?SLB:18)?l-(sl?SLB:18):0; l=s->r2<h?s->r2:h;
    put16(r+5,0x1000+h*4); put16(r+7,0x1000+l*4); r[1]=(r[1]&0xF0)|2; r[4]=64; return; }
  s->r1=lim(((c+U16(5)+2)>>2)+7,0,n); s->rb=lim(((c-U16(7)+2)>>2)-1,0,n); s->r2=lim(s->rb-9,0,n); s->lx=99999; s->sm=1; }
static s32 cmean(u32 n){ s32 q=0; u32 i; for(i=0;i<n;i++) q+=s->cr[i]; return q/(s32)n; }                    /* mean of the last n centres */
/* the lens goes to counts x (or stands there already: nothing to do) */
static u32 go(volatile u8*r,s32 x){ if(!MV&&!DSV[0]&&s->h&&iabs(x-s->hold)<=6) return 0; r[0]=0x1D; put16(r+1,0x1000+x); r[3]=r[4]=0; s->raw=x; s->tv=1; return 5; }
/* The body gives up a scan that waits, or asks again.  After a time of its own that is always the same: no news.  Otherwise it has a reason */
static int news(u32 d){ if(s->tmo&&iabs((s32)(d-s->tmo))<(s32)(s->tmo/8)) return 0; s->tmo=d; return 1; }
/* How long the next scan waits: 0.7, 2, 5 s, then cfg.wait, and never longer than that; cfg.wait 0: two looks, then none.  The first ones let the body say whether it really is in focus.
   A longer first wait (cfg.fst): only when three results in a row are the same place, or a look has confirmed it; the shorter ones of the row are left out then (3 s: 3, 5, 10, 10 ...) */
#define LNG (cfg.fst>7&&!ONCE)
static u32 rest(void){ static const u32 P[3]={70000,200000,500000}; u32 N=cfg.wait*100000u,F=cfg.fst*10000u,n=s->Tn,i=s->Ti,T; if(!N&&n>1) return 0;
  if(LNG&&!s->fd&&(s->same||n)){ s->fd=1; T=F; while(i<3&&P[i]<=F) i++; } else T=i<3?P[i++]:N?N:F;
  s->Ti=i; if(n<3) s->Tn++; return N&&T>N?N:T; }
/* scans between two ends of an older body, the way it wants them, always to the limit.  The record for the stock code: flags 6 from B up to A, flags 2 from A down to B, and it adds 28 units (RUNUP) at both ends */
static void path(volatile u8*r){ s32 a=(U16(5)-0x1000)/4,b=(U16(7)-0x1000)/4,h=a>b?a:b,l=a>b?b:a,n=(here()>>2)-s->vo,e=xu(),d; u8 f=r[1],up=(f&7)==6?a>=b:a<b;
  if(!s->win&&e>LONG){ if(f&8){ up=n*2<e; l=h=n; } if(up) d=lim(l<n-10?l:n-10,-LOV,e-SPAN); else d=lim(h>n+10?h:n+10,SPAN-LOV,e)-SPAN; if(d<30) d=-LOV; s->wl=d; s->wu=e=d+SPAN; s->win=1; }
  d=xd(); if(f&8){ up=n*2<e+(s->win?d:0); l=d+RUNUP; h=n>e?n-RUNUP:e-RUNUP; } s->sv=0; s->vc=0; if(s->xp!=-999) s->xs=s->xp;
  if(up){ l=lim(l<n-10?l:n-10,d+23,s->win?d+106:e/3); h=lim(e+8,0,MAXP)-RUNUP; s->va=l<RUNUP?RUNUP-l:0; if(s->va&&POS<=3&&!s->vo) s->vo=s->va; s->x0=l; s->lp=-999; if(s->xs>l&&s->xs<e-ZB) s->vc=lim((s->xs+ZB-l)*84/lim(240-(e-s->xs-ZB),20,240),VC,200); if(l<0) l=0; }
  else { h=lim(h>n+10||f&8?h:n+10,d+140,MAXP-RUNUP); s->va=0; if(!(f&8)&&s->xs!=-999&&iabs(n-s->xs)<=12) s->vc=lim((h-s->xs+ZB)*84/lim(140-(s->xs-ZB),20,140),VC,200);          /* down from a blurred place: as in version 50, that has always worked */ s->vz=d<0?LOV:0; s->x0=h; s->lp=999; l=d<0?RUNUP:d-8+RUNUP; }
  s->xd=up?1:-1; s->in=0; put16(r+5,0x1000+h*4); put16(r+7,0x1000+l*4); r[1]=(f&0xF0)|(up?6:2); r[4]=64; }
/* Version 60, option: phase and contrast AF of AF-C do not always find the same place (edge of the frame, very slanted light), and the lens would go from one to the other again and again.  Once small scans have confirmed a place (hold2, cf), a Move
   to somewhere near it is answered as done, with the lens standing there (or going back there).  One that is farther off has to come twice, to the same side within 0.5 s, and is then followed.  The scan that waits is over for the body with such a
   Move: when it asks for the next one at the same place, the waiting goes on where it was (kp).  Not in one-shot AF.  Returns 1 if the Move is left out */
static int near2(volatile u8*r){ u32 t=TICK; u8 k=r[4]&7,a; s32 x;
  if(!cfg.pm||PF||!s->hold2||!s->cf||s->rm||!AFC||(k&&k!=4&&k!=6)||t-s->tcf>PT) return 0;
  x=(k?here()+(s16)U16(1)*(k==6?T06[19]:1):s->raw)-s->Rp;
  if(iabs(x)>cfg.pm*4){ a=x>0?1:2; if(s->fl==a&&t-s->tfl<50000) return 0; s->fl=a; s->tfl=t; } else s->fl=0;
  if(s->pend){ s->pend=0; s->kp=1; }
  x=!MV&&!DSV[0]&&s->h&&iabs(s->hold-s->Rp)<=12?((s->hold+2)>>2)*4:s->Rp; s->raw=x; s->tv=1; put16(r+1,0x1000+x); r[4]&=0xf8; return 1; }
/* Phase first (version 61): with the lens kept at the place of the scans the focus frame has turned white on the camera, so the body does not take it for in focus there.  Here the Move is done, and the lens then stays where it has taken it: scans of
   nearly the same place wait there as if they had found it, and a Move to nearly the same place does not start the waiting anew.  off(): how far the scan is from the place of the lens, 0 = near enough */
static s32 off(void){ s32 d=s->C-s->Rp; return PF&&s->ph&&iabs(d)<=cfg.pm*4&&TICK-s->tcf<=PT?0:d; }
static void moved(volatile u8*r){ u8 k=r[4]&7,w=s->pend||s->kp; s32 x; s->kp=0; if(!PF||!s->hold2||!s->cf||!AFC||(k&&k!=4&&k!=6)) return;
  x=(k?here()+(s16)U16(1)*(k==6?T06[19]:1):s->raw)-s->Rp; s->kp=w&&iabs(x)<=cfg.pm*4; s->ph=1; s->tcf=TICK; }
/* Version 62, option (cfg.am), AF-C only.  Where phase detection works the body sends Moves, and between them it asks for small scans all the same; each one that is done is seen in the picture, because the whole lens moves.
   ap: phase detection has taken the lens to where it is.  A Move counts for that if no scan has been done within the last second (after a scan the body sends the lens to the peak: that is contrast AF) or as the third one in a row.
   From then on small scans wait, until the body searches (a scan between two ends, drives), the button is pressed again or, if there has been no such Move for 10 s, contrast AF finds another place.  One look every 30 s all the same (cfg.wait 0: none).
   One look at a time when the lens has stood for 0.4 s (1 s in version 62), if it stands more than cfg.la (0.15 mm in 62) from the place of the last look.  What this look finds is kept as an offset (bo) for the Moves that follow, up to 0.15 mm; else the next Move would take the lens back.
   The options of 60 and 61 have no effect as long as ap is set (cf = 0); where the body sends scans only, everything is as before.
   Version 63, the first focus of a half-press (the body begins with scans): the lens stands as soon as two scans one after the other have found the same place, a Move to the peak in between does not start the count anew,
   and the next look comes after 5 s and not after 1 and 2 s, or 0.3 s where the body repeats itself */
#define PHW 1000000u
#define AHW 3000000u
#define BLW 40000u
#define FAR_ (OLD?100:60)                      /* the largest offset (counts); beyond it the lens stays with phase detection */
#define WIN_ (OLD?100:44)                      /* and the farthest place that a look can have seen */
#define LOOK (cfg.la*4)
/* a Move, before anything else looks at it */
static void phmove(volatile u8*r){ u32 t=TICK; u8 k=r[4]&7; s32 x,d; if(!cfg.am||!AFC||(k&&k!=4&&k!=6)) return;
  if(s->mvs>=2||t-s->tds>100000){ s->ap=1; s->ttm=t; s->cf=s->ph=s->kp=0; } if(!s->ap) return;
  if(s->vo||s->vw) return;
  x=k?here()+(s16)U16(1)*(k==6?T06[19]:1):s->raw;
  if(s->bl){ s->bl=0; d=x-s->bp+s->bo; s->Rc=iabs(d)>FAR_?s->bp-s->bo:x; s->bo=iabs(d)<=FAR_?d:0; s->cv=1; return; }          /* the first one after a look: where the body wants the lens */
  if(s->bo){ x=lim(x+s->bo,0,2000); s->raw=x; s->tv=1; put16(r+1,0x1000+x); r[4]&=0xf8; } }
/* Scans and drives, Stop, and moves seen from their side.  Returns 255 if the record is not taken here.
   AF-C at the edge of the frame: the body gets no phase detection there and asks for one small scan after the other.  After three of them that find the same place the lens stands there and the
   next one waits (rest()) until the button is let go or the body asks for a place.  Scans that do not agree: the same after six of them, but the next ones wait only 0.3 s until two agree.
   A scan between two ends or a drive means that the body is not in focus (white frame) and searches: that is done at once and everything starts again.  Only when it has searched about five times
   without an end the next searches wait 3 s each.
   One-shot AF: nothing waits (AFC: see RUN above) */
static u32 scans(volatile u8*r,u32 an){ u32 t=TICK,i,busy=DSV[0]||s->pend,q=t-s->tl0; u8 tm0=!s->tmo,k,id=r[0],c=id==0x1F&&(r[1]&1)&&(s->nb||(U16(5)<=400&&U16(7)<=400)),look=0,odd,odd0,em,nil; s32 d,e,pw0;
  if(id==0x1C){ if(OLD&&s->ws==1){ if(DSV[0]>=2) s->ws=3; else s->vo=0; } s->tstop=s->pend||s->kp?2:1; s->tl0=t; d=s->Rp;
    if(!s->hold2){ if(!OLD||s->li!=1||s->pend) return 255;          /* older body, a Stop after a scan or a drive */
      k=!s->ws&&s->rowc;                                               /* the last one was a small scan */
      if(!k||(!AFC&&s->rowc<=2)){ if(!AFC&&s->sr&&(k?!DSV[0]&&t-s->thp<350000:t-s->thp<500000)&&t-s->tsm<40000) s->li=3; else if(k) s->li=4; return 255; }          /* 3: one-shot AF, the search has ended and it has given up; 4: let go while a small scan was running */
      d=s->C; s->vo=s->vw=0; s->li=0; }                                /* AF-C */
    s->pend=0; if(!MV&&!DSV[0]&&iabs(here()-d)<=24) return 255; i=go(r,d); if(!i) return 255; s->cs=1; s->sm=3; return i; }      /* Stop while our own waiting goes on, or in AF-C: come to rest where the picture is sharp */
  if(s->shot&&id!=0x1C){ if(s->tstop==2&&c) s->pend=1; s->shot=s->tstop=0; q=0; s->tri=t; }                 /* the first one after a photo: the waiting goes on where it was */
  if(s->tstop==2&&(s->rel||q<=30000)){ if(c&&(look=news(t-s->tri))==0) s->pend=1; }                  /* a Stop while a scan waits and the button still down, then a new scan: look at once */
  else if(!HELD&&(s->tstop?q>30000:!busy&&q>120000)){ press(); s->nre=0; }                        /* a Stop and 0.3 s, or 1.2 s without an instruction: the button has been let go */
  else if(s->pend&&c&&t-s->tri>=70000&&news(t-s->tri)){ if(s->ap&&tm0); else if(s->rel) look=1; else if(s->nre<4&&!HELD){ s->nre++; press(); } }      /* asked again: look at once; if the state byte has not shown the button yet, it may be a new half-press */
  s->tl0=t; s->tstop=0; if(s->np){ s->np=0; s->tpr=t; }
  if(OLD){ i=t-s->tac; s->tac=t; if(i>35000){ s->p0=here(); s->xs=-999; s->sr=0; s->thp=t; s->ct=(RX[16]&9)==1; } s->li=id==0x1D?2:1; if(id==0x3C||(id==0x1F&&!c)) s->sr=1;                     /* i: how long it has been quiet (Stops do not count); p0: where the half-press has begun */
    if(id==0x3C) s->ws=2; else s->ws=id==0x1F&&!c&&!(r[1]&1); }
  if(id==0x1D){ if(OLD&&s->sa){ s->sa=0; if(!(r[4]&7)&&iabs(s->raw-s->gp)>48) s->wn=0; } s->mp=1; if(s->dh){ s->dh=s->hold2=s->gh=s->rowc=0; } phmove(r); if(near2(r)) return an; s->fl=0; moved(r); s->pend=s->pk=0; if(s->mvs<200) s->mvs++; s->rm=1; if(!s->hold2){ if(!(ONCE&&s->mvs==1&&t-s->tds<=100000)) s->rowc=0; } else if(s->mvs>=6&&t-s->tsc>300000){ s->hold2=s->rowc=0; s->bk=0; } return 255; }      /* scans with moves in between are not the case of the frame edge: more of them are needed until the lens stands */
  if(id!=0x1F&&id!=0x3C) return 255;
  s->tri=s->tsc=t; if(!PF) s->tcf=t; s->mvs=s->an=s->nt=s->ld=0; s->g=16; if(!ONCE) s->us=s->ur=0;
  if(!c){                                                                 /* the body searches */
    if(s->sus){ s->sus=0; s->idn=0; }
    /* Version 72, a body like the A6300, recorded at the edge of the frame: it has sent the lens to a place by phase detection and is content (09, 0.42 mm); every 2 s or so it loses it for 0.1 to 0.3 s and drives at once, the lens is 1 to 1.5 mm off when the next
       Move (0.42 mm again) takes it back.  So the lens stays where the body has been content, and a search begins only if it is still asked for after 0.5 s; after searches that have come back to the same place 1, 2, 3 s */
    if(OLD&&ONCE&&s->gv&&!s->sx){ static const u32 W[4]={50000,100000,200000,300000}; if(!s->dh||t-s->tld>50000){ s->tes=t; if(t-s->tdk>1000000) s->dk=0; } s->tld=t;          /* version 73, 74: 10 s after the last useless search it is 0.5 s again (movies and a button held for long have no new half-press) */
      if(t-s->tes>=W[s->dk&3]){ s->sx=s->ok=1; s->dh=s->wn=0; } else { s->hold2=s->gh=s->dh=1; s->cf=s->ph=s->kp=s->rm=s->dv=0; s->bo=0; s->Rp=s->gp; s->tw=s->tes; s->T=W[s->dk&3]; goto wait; } }
    i=(t-s->twn)/500000; s->twn+=i*500000; s->wn=s->wn>i?s->wn-i:0;
    if(s->nb){ if(id==0x1F||t-s->tsr>50000) if(s->wn<9) s->wn++; s->tsr=t; k=s->wn<=5||!AFC; }
    else { k=id==0x1F?3:(s16)U16(2)>0?1:2; if(t-s->tsr>50000||k==3||(s->sk!=3&&s->sk!=k)){ if(s->wn<14) s->wn++; s->ok=s->wn<=(ONCE?6:10); } s->tsr=t; s->sk=k; if(s->pend&&!s->dh&&s->hold2&&s->pr[0]!=0x1F&&t-s->tw>=s->T&&s->T) s->sa=1; if(s->ok) s->sa=1; k=s->sa||!AFC||YOUNG||s->sx; }      /* a drive that goes on is no new search */
    if(k){ fresh(); if(OLD&&id==0x1F&&!(r[1]&1)) path(r); return an; }
    if(!s->hold2){ s->hold2=1; s->cf=s->ph=0; s->dth=32; s->Rp=s->rowc?s->cr[0]:here(); } if(ONCE&&s->gv&&t-s->tgp<2000000) s->Rp=s->gp; if(!s->pend) s->tw=t; s->T=300000; s->rm=s->dv=0; goto wait; }
  if(s->dh) s->dh=s->hold2=s->gh=s->pend=s->rowc=s->rm=0;          /* version 73: from drives to small scans, the body has changed to contrast: as after a Move */
  d=lim(U16(12)-0x1000,0,2000); e=U16(5)+U16(7); odd=s->rowc&&(LNG?d==s->C&&d==s->cr[1]:(d==s->C&&(s->nb||d==s->cr[1]))||e!=s->pw||r[4]!=s->psp||(s->gh&&!s->sg&&d==s->C)); odd0=s->rowc&&e!=s->pw; pw0=s->pw; s->pw=e; s->psp=r[4];
  nil=s->nb?s->rowc&&(d==s->C||(!MV&&!DSV[0]&&iabs(d-here())<=10)):s->rowc&&d==s->C&&d==s->c0&&e==pw0;          /* the scan may have shown the body nothing: the same centre again, or just where the lens stands; an older body: the first centre all the time */
  if(!s->rowc) s->c0=d;
  for(i=3;i;i--) s->cr[i]=s->cr[i-1]; s->cr[0]=s->C=d; if(s->rowc<200) s->rowc++;
  s->same=s->rowc>=3&&iabs(s->cr[0]-s->cr[1])<=40&&iabs(s->cr[1]-s->cr[2])<=40&&iabs(s->cr[0]-s->cr[2])<=40;                    /* the last three centres within 0.1 mm */
  i=(t-s->tbk)/25000; s->tbk+=i*25000; s->bk=s->bk>i?s->bk-i:0; s->bk+=16;           /* 16 for a small scan, one off every 0.25 s */
  if(WAY>=2&&WAY<=4&&!s->nb&&AFC&&!s->ap){ s->hold2=s->pend=0; if(WAY==4&&s->sg&&s->gv&&!MV&&!DSV[0]){ DSV[20]=0x10; DSV[21]=0x20; DSV[22]=0x30; DSV[23]=0xFF; DSV[6]=4; DSV[7]=0; T06[31]=0; R8(ST+2)=R8(ST+8)=0; return 0; } ends(r); return an; }
  if(s->ap&&AFC&&cfg.am){ if(t-s->ttm>PHW&&(!s->hold2||(!s->pend&&!s->rm&&iabs(d-s->Rp)>s->dth))){ s->ap=s->bl=s->bd=0; s->bo=0; s->cf=s->hold2; }          /* phase detection has been quiet for long, and the look has found another place: contrast AF as usual */
    else {
      if(!s->hold2){ s->hold2=s->rm=1; s->dth=32; } s->cf=s->ph=s->kp=s->dv=0;
      if(s->rm){ s->pend=0; s->Rp=MV&&R8(ST)&&!DSV[0]?(s32)R16(ST+0x10)*4:here(); }
      if(look){ s->pend=s->rm=s->bd=0; if(OLD||slow(r)) ends(r); s->bl=1; s->bp=s->Rp; return an; }
      em=0; if(s->bl){ s->bl=0; e=d-s->Rp;
        if(odd&&s->nb&&s->idn<2&&s->sus<4&&(s->sus||!s->bq||iabs(s->Rp-s->Rq)>120)){ em=1; if(!s->sus){ s->bq=1; s->Rq=s->Rp; } if(++s->sus==4) s->idn++; }          /* perhaps nothing found: up to four looks one after the other, once for a place and half-press */
        else { if(!odd) s->sus=0; if(iabs(e)<=WIN_&&iabs(s->bo+e)<=FAR_&&iabs(e)>8){ s->bo+=e; s->Rp=d; } s->Rc=s->Rp; s->cv=1; } }
      if(!s->pend){ s->bd=em||!s->cv||iabs(s->Rp-s->Rc)>LOOK; s->tw=t; if(s->bd) s->nl=0; s->T=em?30000u:s->bd?BLW:cfg.wait?(u32)lim(cfg.wait*100000*(s->nl+1),0,cfg.wait>30?cfg.wait*100000:AHW):0; }          /* nothing has moved: after cfg.wait, twice, three times that, up to 30 s */
      s->rm=0; goto wait; } }
  if(!AFC) s->hold2=s->pend=s->bk=0;
  /* Version 71, a body like the A6300, AF-C with contrast only.  Recorded: after its search it sends the lens to a place (Move) and is content (09); 0.7 s later it asks for a small scan where the lens stands (49), and then for one after the other with middles that
     scatter by 0.2 to 0.4 mm (0.54 0.51 0.70 0.37 0.27; 0.06 -0.07 -0.14).  Up to version 69 three or four of them were done and the lens then stood at the mean of the last two, 0.16 to 0.22 mm from the place the body had chosen itself: white frame.  Version 70 stayed
     at that place and let the first scan wait: sharp pictures, but always a white frame.  As with the A7 IV the body has to see a scan that has been done.  So the first one is done (slowly, ends()); if what it has found (the middle of the next one) is near that place,
     the lens stands there and the next scan waits.  If not, up to three; nothing found (the same middle again): up to four, the body may have to search */
  else if(ONCE&&!s->nb&&!s->hold2&&s->gv&&t-s->tgp<500000&&s->gn<=6){ i=iabs(d-s->gp);
    if(s->gn&&(WAY==1?s->sg||s->gn>=6:!(s->gn<4&&!s->sg&&d==s->cr[1]&&!odd0)&&(i<=48||s->sg||s->gn>=3))){ s->hold2=s->cf=s->cv=s->Tn=s->fd=s->gh=1; s->gc=0; s->Ti=2; s->kp=s->ph=s->dv=s->rm=s->gn=0; s->bo=0; s->dth=48; s->Rp=s->Rc=i<=48?lim(d,s->gp-20,s->gp+20):s->gp; } else s->gn++; }
  else if(ONCE&&!s->hold2&&s->rowc>=3&&iabs(s->cr[0]-s->cr[1])<=40&&!nil){ s->hold2=s->cf=s->cv=s->Tn=s->fd=1; s->Ti=!s->nb&&s->cr[0]==s->cr[1]&&s->cr[1]==s->cr[2]?0:2; s->kp=s->ph=0; s->dv=s->rm=0; s->bo=0; s->dth=32; s->Rp=s->Rc=cmean(2); if(OLD){ s->gh=1; s->gc=0; s->Ti=2; s->dth=48; s->gp=s->Rp; } }          /* the centre of the first request is only where the lens stood; the next two are what two scans have found */
  else if(ONCE&&!s->nb&&!s->hold2&&s->rowc>=6){ s32 a=s->cr[0],b=s->cr[1],c_=s->cr[2]; s->hold2=s->cf=s->cv=s->Tn=s->fd=1; s->Ti=2; s->kp=s->ph=0; s->dv=s->rm=0; s->bo=0; s->dth=60; s->Rp=s->Rc=s->gp=a>b?(b>c_?b:a>c_?c_:a):(a>c_?a:b>c_?c_:b); s->gh=1; s->gc=0; }          /* version 69: five small scans and no two alike, or nothing found: more of them do not find it either; the middle one of the last three */
  else if(!s->hold2&&!(OLD&&ONCE)&&s->bk>=(s->same?50:90)){ s->hold2=s->cf=1; s->kp=s->ph=0; s->dv=s->rm=s->Tn=s->Ti=s->fd=0; s->dth=32; d=s->cr[0]-s->cr[1]; e=s->cr[1]-s->cr[2]; s->Rp=s->rowc>=3&&(d>8&&e>8||d<-8&&e<-8)?(2*s->cr[0]+s->cr[1])/3:cmean(s->rowc<3?s->rowc:3); }      /* perhaps still on its way: nearer to the newest, else the mean */
  else if(look) s->pend=s->Tn=s->Ti=s->fd=0;
  else if(s->pend&&iabs(off())>s->dth) s->pend=0;                                       /* asked again for another place */
  if(!s->hold2||look){ if(OLD||slow(r)) ends(r); return an; }
  if(s->rm){ s->rm=s->dv=0; s->Rp=MV&&R8(ST)&&!DSV[0]?(s32)R16(ST+0x10)*4:here(); }                    /* moves have come in between: the place is where they have taken the lens */
  if(s->kp&&!s->pend&&iabs(off())<=s->dth) goto wait;          /* asked again after a Move that has been left out: the waiting goes on */
  if(!s->pend){ s->tw=t; d=off(); k=d>0?1:2;                               /* the place to stand: a centre that is off is looked at again after 0.3 s; off to the same side again: go there.  If not, it was scatter, and more is allowed from then on */
    if(iabs(d)>s->dth){ s->T=30000; s->gc=0; s->Tn=s->Ti=s->fd=0; if(s->gh){ s->Ti=2; s->Tn=s->fd=1; if(s->dv!=k) s->dv=k; else { s->dv=0; if(iabs(s->cr[0]-s->cr[1])<=40&&!s->lk){ i=cmean(2); if(s->pv&&iabs((s32)i-s->pA)<=48){ i=s->pA; s->lk=1; } s->pA=s->Rp; s->pv=1; s->Rp=s->gp=i; } else s->T=grest(); } } else if(s->dv==k){ s->Rp=cmean(2); s->dv=s->ph=0; } else s->dv=k; }
    /* exactly the same centre again (an older body, which counts in 10 um, or with a longer first wait: for the third time; or another window): perhaps the scan has shown the body nothing at all and it is about to search.  Up to four looks one after the other let it get there.
       A body that repeats itself although it is in focus: after the second time without a search this is left out */
    else if(odd&&s->idn<2&&s->sus<(s->gh?6:4)&&(!ONCE||s->Tn>=2||s->gh)){ s->T=30000; if(++s->sus==(s->gh?6:4)) s->idn++; if(s->gh){ ends(r); return an; }          /* nothing found: the next one at once, until the body searches */ }
    else { if(!odd) s->sus=0; s->T=rest(); if(s->gh) s->T=grest(); else s->Rp+=d/4; if(s->dv){ s->dv=0; if(s->dth<90) s->dth+=20; } } }
  wait: s->kp=0; if(!s->pend) s->aw=0; else if(s->aw<9) s->aw++; for(i=0;i<an;i++) s->pr[i]=r[i]; s->pn=an; s->pend=1; s->rtry=0; i=go(r,s->Rp); if(i) s->qm=1; else { DSV[6]=DSV[7]=0; T06[31]=0; R8(ST+2)=R8(ST+8)=0; } return i; }      /* a report of the last scan that has not gone out yet is dropped, as with every new instruction */
/* Version 69, AF-C.  At the edge of the frame (ZM 18 mm) the places that phase detection asks for jump about by 0.5 to 1.3 mm from one frame to the next, on the A7 IV without a single scan, and the lens has turned round 11 to 15 times and more in 6 s (recorded
   with version 68; 67 does the same).  The rules of gate() are made for scatter of a few counts.  So once the lens has turned round three times within 3 s: it stands, and goes on only to the middle value of what is asked for while it stands (what is measured
   under way is part of the problem), and only if that stands out of the scatter.  Each time it has to go back the time to look is doubled (0.2 to 1.6 s), and the step is smaller.  A subject that moves shows as an unbroken run of requests to one side that agree
   among themselves.  Over when the requests have been calm for 1 s.  Not before the first focusing of a half-press is over (dn) */
static s32 mid(s32 n){ s16 b[16]; s32 i,j,v; for(i=0;i<n;i++){ v=s->uq[i]; for(j=i;j&&b[j-1]>v;j--) b[j]=b[j-1]; b[j]=v; } return n&1?b[n/2]:(b[n/2-1]+b[n/2])/2; }
static s32 steady(s32 raw){ u32 t=TICK,W=20000u<<s->ul; s32 i,m,d,q=0,k,stand;
  stand=((s->hold+2)>>2)*4; if(t-s->tu0<6000) return stand;          /* measured while it was still moving */
  /* a subject that has moved: the mean of the last eight, seven of them to the same side */
  for(i=0;i<7;i++) s->uv[i]=s->uv[i+1]; s->uv[7]=raw; if(s->ua<8) s->ua++;
  if(s->ua==8){ for(m=0,k=0,i=0;i<8;i++){ m+=s->uv[i]; k+=s->uv[i]>s->hold?1:-1; } m/=8; d=iabs(m-s->hold); i=s->uq_*UFA/8; if(i<BIG) i=BIG; i=i*(4+s->ul)/4; if(i<s->sw*USW/8) i=s->sw*USW/8; if(iabs(k)>=6&&d>i) goto go_; }
  if(t-s->tuq<W/16) return stand; s->tuq=t; s->uq[s->un++]=raw; if(s->un<16) return stand;
  m=mid(16); for(i=0;i<16;i++) q+=iabs(s->uq[i]-m); q/=16; s->un=0; s->uq_=s->uq_?(s->uq_+q)/2:q; if(s->uj&&iabs(m-s->hold-s->uS/s->uj)>q+BAND/2) s->uj=s->uS=0; s->uj++; s->uS+=m-s->hold; d=s->uS/s->uj;          /* the mean of the middle values of all looks since the lens stands: the more there are, the smaller the step that stands out of the scatter (twice its error) */
  if(s->uj>=8){ s->uj=4; s->uS=d*4; }
  if(q>BAND||iabs(d)>BAND) s->tcm=t; else if(t-s->tcm>100000){ s->us=s->ur=0; return stand; }
  if(iabs(d)<=BAND||d*d*s->uj*UTH<=q*q*16) return stand; m=s->hold+d;
  go_: d=m-s->hold; k=d>0?1:2; i=iabs(d); if(s->ld&&s->ld!=k){ if(s->ul<UMAX) s->ul++; s->sw=s->sw<i?i:(s->sw*3+i)/4; s->ug=s->ug*3/4; if(s->ug<6) s->ug=6; } else { if(s->ul) s->ul--; s->sw=s->sw*3/4; if(s->ug<16) s->ug+=2; if(s->ug>16) s->ug=16; } s->ld=k; s->tl=t; s->tcm=t; s->un=s->ua=s->uj=0; s->uS=0; s->tu0=t;
  s->ut=lim(s->hold+d*s->ug/16,0,2000); s->flt=s->ut; return s->ut; }
/* AF-C: small corrections of a standing lens are done only when three to five requests over 0.1 s or more agree, and then to their mean; under way the target is smoothed.  Returns what is left for the stock code */
static u32 gate(volatile u8*r,u32 an){ u32 t=TICK,c=0,i,quiet; s32 raw,d,m; u8 k;
  if(AFMF==3) return an;
  i=scans(r,an); if(i!=255) return i;
  k=r[4]&7; if(r[0]!=0x1D||(k&&k!=4&&k!=6)){ s->an=0; return an; }
  quiet=t-s->tq; s->tq=t; if(quiet>300000){ s->g=16; s->nt=s->ld=0; } if(quiet>80000) for(i=0;i<8;i++) s->mt[i]=0;
  s->mt[s->mi++&7]=t; for(i=0;i<8;i++) if(s->mt[i]&&t-s->mt[i]<300000) c++;                /* AF-C: four moves within 3 s without a pause of 0.8 s; from then on until 10 s after the last such stream */
  if(c>=4||s->hold2){ s->ttrk=t; s->trk=1; } else if(t-s->ttrk>1000000) s->trk=0;
  raw=k?lim(here()+(s16)U16(1)*(k==6?T06[19]:1),0,2000):s->raw; 
  if(s->mvs==1&&t-s->tds<=100000){ s->an=0; s->flt=raw; return an; }          /* the first Move after a scan: to what the scan has found, never left out */
  if(quiet>30000||DSV[0]) s->nx=0; if(s->nx==8){ for(i=0;i<7;i++) s->ux[i]=s->ux[i+1]; s->nx--; } s->ux[s->nx++]=raw;          /* the last eight requests */
  if(s->us&&!DSV[0]&&(MV||s->h)){ if(s->dn&&!(RX[16]&0x40)){ s->an=0; if(s->us==1){ s->us=2; if(MV){ for(m=0,i=0;i<s->nx;i++) m+=s->ux[i]; raw=s->ut=m/s->nx; goto put; }          /* version 73: not to the last request alone, which may be far out */  s->tu0=t; s->un=s->ua=s->uj=0; s->uS=0; } if(MV&&s->ut>=0){ s->un=s->ua=s->uj=0; s->uS=0; s->tu0=t; s->raw=(s->ut>>2)==R16(ST+0x10)?s->ut:R16(ST+0x10)*4; s->tv=1; return 0; }          /* the body repeats its request in every frame, and each one would start the stop control anew: let it get there */ raw=steady(raw); goto put; } s->us=1; }
  if(s->trk&&!DSV[0]) raw=here()+(raw-here())*s->g/16;
  if(!s->trk||DSV[0]||(!MV&&!s->h)||ONEX){ s->an=0; s->flt=raw; return an; }
  if(!MV){ d=raw-s->hold; if(s->hold2&&quiet>50000&&iabs(d)>BAND){ s->an=0; raw=turn(raw); goto put; }                    /* the move that follows a scan */
    if(iabs(d)>BIG){ k=d>0?1:2; if(quiet>30000||(s->pb==k&&t-s->tp<30000)){ s->pb=s->an=0; raw=turn(raw); goto put; } s->pb=k; s->tp=t; raw=((s->hold+2)>>2)*4; goto put; }      /* a large one after a pause at once, in a stream it needs two in a row */
    if(s->an&&t-s->at0>300000) s->an=0; if(!s->an) s->at0=t; if(s->an==8){ for(i=0;i<7;i++) s->aq[i]=s->aq[i+1]; s->an--; } s->aq[s->an++]=raw;
    for(m=0,i=0;i<s->an;i++) m+=s->aq[i]; m=(m+s->an/2)/s->an;
    for(c=i=0;i<s->an;i++) c+=iabs(s->aq[i]-m); d=m-s->hold;            /* and it has to stand out of the scatter of the requests */
    if(s->an>=(iabs(d)>2*BAND?3:5)&&t-s->at0>=10000&&iabs(d)>BAND&&(u32)(d*d)*s->an*s->an*s->an>10*c*c){ raw=turn(m); s->an=0; } else raw=((s->hold+2)>>2)*4; }
  else { d=raw-s->flt; if(iabs(d)<BIG) s->flt+=d/3; else s->flt=raw; raw=s->flt; }
  put: s->raw=raw; s->tv=1; put16(r+1,0x1000+raw); r[4]&=0xf8; return an; }
/* the place that is told as a distance, in counts (infinity: the stop) */
static s32 dpos(u32 v){ s32 a=0,b=440,u; if(v>=0x700) return 0; while(a<b){ u=(a+b)/2; if(dcode(u)>v) a=u+1; else b=u; } return s->nb||a<MAXP?a*4:CMAX; }
static void ask(u8 t,u32 v){ if(s->qn>=4) return; s->qt[s->qn]=t; s->qv[s->qn++]=t==0x22?dcode(lim(((s32)v-0x1000+2)>>2,0,440)):0x1000+(u32)dpos(v); }
static u32 quietly(s32 x){ u32 n=go(RX+19,x); if(n){ s->bds=s->brk=s->cs=0; s->qm=1; } return n; }
/* 0x04: answer the queries, note the row numbers and leave only the last motion record for the stock code (it reads one record; a newer one replaces an older one) */
static void m04(void){ u32 len=RX[1]|RX[2]<<8,end,i=19,n,at_=0,an=0,mo=0,k; if(len<22||len>120) return; end=len-3;
  while(i<end){ u8 t=RX[i]; n=rsz(t); if(!n||i+n>end) return;                /* unknown record: leave the frame alone */
    if(t==0x22||t==0x2E) ask(t,RX[i+1]|RX[i+2]<<8); else if(t==0x2F){ s->row[0]=RX[i+1]; s->row[1]=RX[i+2]; } else if(t==0x1C||t==0x1D||t==0x1F||t==0x3C){ at_=i; an=n; mo++; }
    i+=n; }
  if(AFMF!=3){ s->one=RX[16]&8; if(s->one) s->b3=1; if(RUN){ if(!(RX[16]&0x40)){ if(s->dn<9) s->dn++; } else if(s->dn<3) s->dn=0; if(s->idle>=20) s->tfr=TICK; s->idle=0; s->act=1; } else if(!SHOT&&s->idle<200){ s->idle++; if(cfg.keep&&s->hold2?s->idle==OFFN:s->idle==3||(cfg.keep&&s->idle==OFFN)){ s->rel=s->act; press(); } } }                    /* state byte, bit 6: AF is on */
  if((RX[16]&0x41)==1&&!DSV[0]&&!DSV[6]&&!DSV[7]) s->sg=1;          /* version 71: content (09) after the last small scan */
  if(s->dn>=3&&!(RX[16]&0x40)&&AFMF!=3&&!MV&&!DSV[0]&&s->h==1&&s->mvs&&!s->pend&&TICK-s->tsm>20000){ s->gv=1; s->gn=0; i=s->gp; s->gp=iabs(s->hold-s->lm)<=60?s->lm:s->hold; if(s->sx){ s->sx=0; if(iabs((s32)i-s->gp)>60) s->dk=0; else { if(s->dk<3) s->dk++; s->tdk=TICK; } } s->tgp=TICK; }          /* version 69: the body is content here (09) and phase detection has brought the lens */
  if(mo&&RUN&&RX[at_]!=0x1C&&(s->dn>=3||(OLD&&s->mp&&s->rowc>=2)||(s->rowc>=4&&TICK-s->tpr>1000000))) s->ac=1;
  if(mo){ for(k=0;k<an;k++) RX[19+k]=RX[at_+k]; if(OLD) conv(RX+19); else if(RX[19]==0x1D&&(RX[23]&7)==3&&(k=RX[20]|RX[21]<<8)<0x700){ put16(RX+20,0x1000+lim(dpos(k),0,CMAX)); RX[23]&=0xF8; }          /* a Move to a distance */
    s->home=0; { u8 q=OLD&&RX[19]==0x3C&&DSV[0]==1?s->bds:0,p=s->brk; rec(); if(q){ s->bds=q; s->brk=p; s->fs=1; } }          /* one drive after the other, every frame: it goes on */
    if(RX[19]==0x1D){ s->tv=(RX[23]&7)==0; s->raw=lim((s32)(RX[20]|RX[21]<<8)-0x1000,0,2000); } an=gate(RX+19,an); if(an==5&&RX[19]==0x1D&&s->tv) s->lm=s->raw;
    if(OLD&&an==5&&RX[19]==0x1D&&!(RX[23]&7)&&MV){ s32 x=(RX[20]|RX[21]<<8)-0x1000; if(iabs((x>>2)-POS)<=4){ s->raw=x; s->fx=s->tv=1; put16(RX+20,0x1000+(x>40?x-28:x+28)); } }          /* a move to where the running lens is just now: it has to be started, for the stop control to bring it back there */
    if(RX[19]==0x3C && RX[22]<0x80 && MAXP==la() && POS>MAXP-4){ MAXP=POS; s->mxo=1; } }      /* a drive to the limit when it is already there (or a little past it): nothing to do */
  else if(AFMF!=3&&!MV&&!DSV[0]){
    if(s->home){ s->home=0; an=quietly(MAXP*4); }                                                                           /* back from MF beyond the limit */
    else if(s->pend){
      if(s->h==1&&s->rtry<3&&iabs(s->hold-s->Rp)>12){ s->rtry++; an=quietly(s->Rp); }                                      /* waiting, but not where it should (it was under way when it was sent there) */
      else if(s->T&&TICK-s->tw>=s->T&&!(cfg.keep&&(SHOT||s->idle))){ s->pend=0; if(OLD&&s->pr[0]==0x3C&&s->aw>3&&TICK-s->tri>20000) goto end;      /* not asked for any more */
        if(s->ap&&s->pr[0]==0x1F){ s->bl=1; s->bp=s->Rp; if(!s->bd&&s->nl<9) s->nl++; } s->bd=0;
        s->ok=1; s->tsr=TICK; an=s->pn; for(k=0;k<an;k++) RX[19+k]=s->pr[k]; s->tl0=TICK; rec(); if(RX[19]!=0x1F||!(RX[20]&1)){ if(s->dh) s->sx=1; s->dh=0; s->sa=1; fresh(); if(OLD&&RX[19]==0x1F) path(RX+19); } else if(OLD||slow(RX+19)) ends(RX+19); } }      /* now the scan that has been waiting */
    else if(OLD&&!(RX[16]&0x40)&&s->li==4&&!DSV[6]&&!DSV[7]&&!R8(ST+2)&&TICK-s->tl0>10000){ s->li=s->sm=0; s->vo=s->vw=0; an=quietly(s->C); }
    else if(OLD&&!(RX[16]&0x40)&&((s->li==3&&!DSV[6]&&!DSV[7]&&!R8(ST+2)&&TICK-s->tl0>30000)||((s->ws==1||s->ws==2)&&TICK-s->tac>70000))){          /* AF is off and there was no green frame: a search has ended with a Stop, no move, and 0.3 s; or a scan has run to its end, or drives to the near end, and nothing for 0.7 s.
         The lens waits where the next half-press works best, and not where this one has begun */
      static const u16 P[4]={PARK,330,210,0}; u8 n=s->li==3?1:s->ws; s->ws=0; s->li=0; if(n==1||POS<=4||POS+8>=s->eu){ s32 q=iabs(s->p0-PARK*4)<=80?0:PARK; if(xu()>LONG){ q=P[s->pk++&3]; if(iabs(s->p0-q*4)<=80) q=P[s->pk++&3]; } s->sm=0; an=quietly(q*4); } }
    else if(s->sm&&!DSV[6]&&!DSV[7]&&!s->cs&&!R8(ST+2)&&(s->nb||s->hold2||AFC||TICK-s->tsm>=50000)){ s->sm=0; an=quietly(s->hold2?s->Rp:s->C); if(OLD&&!s->hold2&&s->fc<0) s->vw=-s->fc/4; } }      /* a small scan has been reported and nothing has followed: back to the middle of its window.  Not at once in one-shot AF of an older body: its move may count from where the scan has ended */
  end: RX[1]=22+an; RX[2]=0; }
static void m03(void){ u32 len=RX[1]; if(len<21||OLD) return; if(RX[17]==0 && (RX[16]>=2||(s->skip^=1)==0)) T06[29]^=0x40;
  if(len>=32 && RX[26]==0x2F){ s->row[0]=RX[27]; s->row[1]=RX[28]; } }
/* every pass of the main loop */
void tick(void){ u32 i=lens(),n=R16(0x20000462),f=n&&n<65?*(volatile u16*)(0x200002EAu+6*(n-1)):440,m;
  if(s->magic!=MAGIC){ for(i=0;i<sizeof(struct S)/4;i++) ((volatile u32*)s)[i]=0; s->tm=s->rt=TICK; s->g=16; s->magic=MAGIC; i=lens(); }
  s->ix=i; sample(); if(MV||DSV[0]||DSV[6]||DSV[7]) s->tsm=s->tac=TICK; if(s->pend) s->tcf=TICK; if(DSV[0]||DSV[6]||DSV[7]) s->tds=TICK;
  if(OLD){ if(AFMF==3||TICK-s->tac>60000) s->win=0; if(AFMF==3) s->vo=s->vw=s->pd=s->mvc=0; else if(TICK-s->tac>100000) s->pd=s->mvc=0;          /* limits as they were after 1 s of quiet; what is reported comes back from beyond infinity after 0.4 s */
    if(!MV&&!DSV[0]){ if(s->vw&&POS<=20){ s->vo=s->vw+POS; s->vw=0; } else if(s->vo&&!DSV[6]&&!DSV[7]&&TICK-s->tac>40000) s->vo=0; } }
  /* end of the travel offered to the body; the Fn key (MF) has all of it, f = what the calibration has found */
  if(AFMF==3&&!s->mf&&MV==2&&R8(ST)==2&&R16(ST+0x10)==MAXP) R16(ST+0x10)=f;                             /* Fn has just sent the lens to the end */
  m=la(); if(!m||m>=(u32)f||AFMF==3||STATE!=5||!s->nb) m=f; if(MAXP!=m&&!s->mxo) MAXP=m;
  /* frame sync.  The stock code takes the falling edge of the sync pulse and sends 0x05 1.53 ms later; the LM-EA9 (Techart's firmware too) takes the rising edge and sends at once.
     Here: as the EA9, but never later than the stock code, and for an older body as the stock code.  One transmit slot: a reply that is waiting or on its way goes first (a page of the optical file would get lost) */
  if(STATE!=5||OLD) s->vs=0;
  else { if(!s->vs && R8(0x20000453)){ R8(0x20000453)=0; s->vs=1; s->vt=TICK; }
    if(s->vs==1 && (VDHIGH||TICK-s->vt>=148)) s->vs=2;
    if(s->vs==2 && !TXLEN){ s->vs=0; R8(0x20000453)=1; } }
  if(MV!=3) s->z.on=0;
  if(AFMF==3){ s->mf=1; s->li=0; s->mxo=0; } else if(s->mf){ s->mf=0; press(); s->home=POS>m; } }
/* every message received, before the stock code */
void photo(void){ u32 id=RX[5]; if(s->magic!=MAGIC) return;
  if(cfg.keep&&s->hold2&&(STATE==5||STATE==7)&&(id==10||id==0x1B||(s->shot&&(id==11||id==0x19||id==0x28||id==0x35)))){ s->shot=1; s->tsh=TICK; }
  else if(id==1||id==7||id==10||(cfg.keep&&id==0x16)){ u8 a=id==10&&s->ap,b=s->cv,c=id==10&&s->ac,n=s->dn,v=id==10&&!s->nb&&s->gv&&(s->gh||TICK-s->tgp<300000); s32 o=s->bo; press(); if(v){ s->gv=1; s->gn=0; s->tgp=TICK; } if(v||a||c) s->tl0=TICK; s->ap=a; if(a){ s->cv=b; s->bo=o; } if(c){ s->ac=1; s->dn=n; } }          /* a photo does not end what phase detection has found (after 10 s without a Move it does not count any more) */
  if(id==1){ volatile u8*d=(volatile u8*)0x2000002Eu; s->kn=1; s->nb=RX[1]>=41&&(RX[15]&0xF0||RX[16]||RX[17]); s->b3=s->one=s->ws=s->pd=s->mvc=s->li=0; s->vo=s->vw=0; if(OLD&&RX[10]&0x80){ d[4]&=~2; d[5]&=~0x60; d[6]&=~0x10; } else { d[4]|=2; d[5]|=0x60; d[6]|=0x10; } }          /* 0x22, 0x2E, 0x2F and 0x35 are not offered to an older body (the short list of an A7 IV goes only up to 0x15) */
  else if(id==7&&RX[6]&8) s->nb=1;
  else if(id==10&&!s->kn&&RX[6]==0xFF&&RX[7]&0x80) s->nb=1;          /* no message 0x01 since the MCU has started (kn = 0): without the sleep (GUI) it may start anew at power-off, and the body then only does the short handshake, without 0x01, 0x07 and 0x08.
                                                                It wants all 117 bytes of 0x05 here, so it has read the 0x08 of the EA9, which an older body is never given.  With 0x01 that alone decides, as before */
  if(id==8&&OLD){ static const u8 V[18]={7,0x16,9,1,24,0x18,25,0x60,26,1,195,0x0A,196,0xAE,198,1,200,1}; volatile u8*d=(volatile u8*)0x20000097u; u32 i,w=cfg.wc[s->ix];
    put16(d,4096-256+32*w); for(i=4;i<201;i++) if(i<16||i>19) d[i]=0; for(i=0;i<18;i+=2) d[V[i]]=V[i+1]; d[13]=cfg.o13; d[14]=cfg.o14; d[15]=cfg.o15; d[20]=cfg.np[s->ix]; d[22]=cfg.o22; put16(d+34,cfg.lt[s->ix]); d[85]=cfg.o85; }
  if(id==0x1B && !FNSEL && s->nb){ put16(RX+6,cfg.ap[s->ix]); put16(RX+8,cfg.ap[s->ix]); }                   /* aperture command (one per photo): the answer is the aperture of 0x05 */
  if(id==4) m04(); else if(id==3) m03(); else if(id==0x3B) s->seq=RX[4]+1; }
