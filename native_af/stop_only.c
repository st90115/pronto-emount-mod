/* PRONTO (Fotodiox LM-SONYE MkII, V1.03): the stop control and the steady position of naf.c on their own, header version 40 and later.
   For the adapter declaration and for the native one without naf.c.  Runs behind the patches of pronto_core.py.  MIT licence, as the rest of the tool.
   Only Moves (0x1D) to a place between the ends are driven here.  Scans, drives, the ends of the travel, parking and the Fn key stay with the stock motor code.
   Option "steadier AF" (flag 4, version 56, adapter declarations).  With it off nothing changes.
     1. The travel for AF ends at cfg.lim, a little behind the closest distance of the settings: the lens cannot get lost where everything is blurred, and a search is shorter.  The Fn key (MF) has all of it.
     2. Moves that turn round again and again (a wrong defocus ratio, an unsteady measurement) get shorter from the second turn in a row on.
     3. The sweep of a Scan goes slower and evenly: more pictures while the subject is sharp.  Its way to the start is driven here as well.
   Units: position 1 = 10 um (440 = whole travel); counts = 2.5 um, as the body sees it (+ 0x1000); time in ticks of 10 us. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef signed int s32; typedef signed short s16;
#define R8(a)  (*(volatile u8*)(a))
#define R16(a) (*(volatile u16*)(a))
#define R32(a) (*(volatile u32*)(a))
#define ST 0x200006C4u                         /* motor state of the stock code: +0 direction (2 far, 4 near), +1 state for 0x06, +2 done, +0xA reported position, +0xC position, +0x10 target, +0x12 / +0x14 sensor now / at the last stall test */
#define POS  ((s32)R16(ST+0xC))
#define MV R8(0x20000452)                      /* motor: 0 off, 2 start with 10 ms of full thrust, 3 running */
#define STATE R8(0x20000451)                   /* 5 = normal loop, 9 / 10 parking */
#define TICK R32(0x20001508)
#define MAXP ((s32)R16(0x20000460))            /* end of travel */
#define AFMF R8(0x200001F2)                    /* 1 AF, 3 MF (Fn key) */
#define T06 ((volatile u8*)0x20000217u)
#define RAW ((volatile u16*)0x200006DAu)       /* ten samples of the position sensor */
#define out  ((void(*)(s32))0x08022651u)       /* thrust, + = toward the near end */
#define brake ((void(*)(void))0x0802212Du)
#define MAGIC 0x31545350u
#define NRING 128
#include "stop.h"
/* settings, written by pronto_core.py: flags 1 = body unit 1:1 (one count = 10 um), 2 = scans and drives are handled (their state is at 0x20001300), 4 = steadier AF; closest distance (cm, for the GUI only), the stop control,
   and per lens the end of the travel for AF (units, 0 = all of it) and the wider tolerance of the stop control after three pulses (version 59; 1/32 unit, 0 = off) */
struct CFG { u32 magic; u8 flags,pad; u16 near; P2 motor; u16 lim[10]; u8 rx[10],pad2[2]; };
extern const struct CFG cfg;
struct S { u32 magic; Z2 z; u8 h,bad,tv,again,more; u8 soft,home,nt,g,sw,redo; s32 raw,hold,goal,px; u32 pt; s32 lv,lt,ld,q,ui; u32 tl,bt,tu; u32 tm,tc,rn,ri,rt; u16 ring[NRING]; };             /* pronto_core.py reads z.on (+5) */
#define s ((struct S*)0x20002000u)
_Static_assert(__builtin_offsetof(struct S,z.on)==5,"PST_ON in pronto_core.py");
static s32 iabs(s32 x){return x<0?-x:x;}
static s32 lim(s32 v,s32 a,s32 b){return v<a?a:v>b?b:v;}
#define DSV R8(0x20001300)                     /* scan / drive state of pronto_core.py: 0 none, 1 drive, 2 way to the start of a scan, 3 its sweep */
#define DSUP R8(0x20001311)                    /* the drive goes up */
#define BUSY ((cfg.flags&2)&&DSV)              /* a scan or a drive */
#define STEADY (cfg.flags&4)
#define FREE(tg) ((tg)>=2&&(tg)<=MAXP-(s->soft?0:2))         /* not one of the two ends; an end that is only a setting (soft) is a place like any other */
#define OVER 4                                 /* soft end: the lens goes so many units farther than the end that the body is told, so that it certainly gets there */
#define ATEND(tg) (s->soft&&(tg)>=MAXP-OVER)
#define END(v) ((v)<=7||(v)>=(MAXP-1)*4)       /* the same for both ends, in counts */
/* ---- position: one reading of ten samples per 0.2 ms; results in 1/16 unit */
static s32 pos64(s32 a){ volatile u16*T=(volatile u16*)0x200002EAu; s32 n=R16(0x20000462),i; for(i=0;i<n;i++) if((s32)T[3*i+1]*64<=a) break; if(!i) return 0; if(i>=n) return T[3*(n-1)]*16; if(!T[3*i+2]) return T[3*i]*16;
  return T[3*i]*16-(a-T[3*i+1]*64)*5/(2*T[3*i+2]); }
static u32 rsum(u32 a,u32 n){ u32 q=0,i; for(i=1;i<=n;i++) q+=s->ring[(s->ri+2*NRING-a-i)%NRING]; return q; }
static int PP(u32 a,u32 n){ if(n>s->rn) n=s->rn?s->rn:1; if(a+n>s->rn) a=s->rn-n; return pos64(rsum(a,n)*32/(5*n)); }
static void sample(void){ u32 t=TICK,i,q,g; if(t-s->rt<20) return; g=(t-s->rt)/20; if(g>50){ s->rn=0; s->h=0; s->tm=t; g=1; s->rt=t; } else s->rt+=g*20;
  for(q=0,i=0;i<10;i++) q+=RAW[i]; while(g--){ s->ring[s->ri]=q; s->ri=(s->ri+1)%NRING; if(s->rn<NRING) s->rn++; } }
/* the stock position routine (every 1 ms and at frame sync) in three pieces.  At rest the position stands still: h = 1, hold in quarters of a unit */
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
__attribute__((section(".text.frep"),used)) void frep(void){ s32 k=cfg.flags&1; if(k||s->magic!=MAGIC||!s->rn){ R16(ST+0xA)=0x1000+(k?POS:POS*4); return; } R16(ST+0xA)=0x1000+(s->h==1?s->hold:lim((PP(0,16)+2)>>2,0,2000)); }
/* ---- motor */
#define OUT(u) out(-(u))
#define BRK() brake()
#include "stop.h"
/* steadier AF.  v = where the body wants the lens (counts); returns where it goes.  A Move the other way than the last one, not much longer than it (1.5 times) and within 0.6 s, is a turn; from the second turn in a row on each Move gets
   5/8 of the share the last one had.  Any other Move is done in full: the same way again, a longer one, one after a pause, a Stop, a scan or a drive, and the same place once more although the last Move is over.  While that is still on its way the same
   place means the same Move.  A search (from one end to the other, or an end that has been left on the way there) is no swing */
static s32 turn(s32 v){ u32 t=TICK; s32 p=s->h==1?s->hold:(PP(0,20)+2)>>2,d; u8 k=s->ld&&t-s->tl<60000,m=MV==3&&s->z.on;
  if(k&&m&&v==s->lv) return s->lt;
  if(END(s->lt)&&(MV==3||iabs(p-s->lt)>24||END(v))) k=0;
  if(k&&m) p=s->lt; d=v-p;
  if(k&&v!=s->lv&&d&&(d^s->ld)<0&&iabs(d)*2<=iabs(s->ld)*3){ if(s->nt<9) s->nt++; if(s->nt>1&&s->g>20) s->g=s->g*5/8; } else { s->nt=0; s->g=64; }
  s->ld=d; s->lv=v; s->tl=t; if(s->g<64) v=p+d*s->g/64; return s->lt=v; }
/* the target of a Move (r = the record): to the count and not only to the unit if the body has sent it so */
static void aim(const u8*r){ s32 tg=R16(ST+0x10),v;
  s->tv=0; if(!(cfg.flags&1)&&r[0]==0x1D&&!(r[4]&7)){ v=(r[1]|r[2]<<8)-0x1000; if((v>>2)==tg){ s->raw=v; s->tv=1; } }
  if(ATEND(tg)){ s->tv=0; R16(ST+0x10)=tg=MAXP-1; }
  if(STEADY){ s->home=0; s->raw=turn(s->tv?s->raw:tg*4); s->tv=1; R16(ST+0x10)=s->raw>>2; } }
/* a Move is due.  Between the ends: no 10 ms of full thrust, mstall() below does it all */
static void go(void){ s32 tg=R16(ST+0x10),d; u8 dir;
  if(MV!=3) s->z.on=0;
  d=(s->tv?s->raw*4:tg*16)-PP(0,20); dir=d<0?4:2; R8(ST)=dir; R8(ST+1)=2; R8(ST+2)=0; T06[6]=2; T06[7]=dir; R16(ST+0x14)=R16(ST+0x12); R32(0x2000043C)=0; MV=3; }
/* called where the stock code sets motor state 2 */
__attribute__((section(".text.start"),used)) void start(const u8*r){ s32 tg=R16(ST+0x10); s->sw=0;
  if(ATEND(tg)&&POS>=MAXP-OVER&&(BUSY?DSV==2||DSUP:!MV&&POS<=MAXP+2)){ BRK(); s->z.on=0; s->ld=0; MV=0; R8(ST)=T06[7]=0; R8(ST+1)=T06[6]=0x2A; R8(ST+2)=1; return; }          /* to the soft end (a drive up, the way to the start of a scan, a Move), and there already */
  if(s->magic!=MAGIC||s->rn<40||STATE>=9||BUSY||!(STEADY||FREE(tg))){ s->z.on=0; s->ld=0; MV=2; return; }
  aim(r); if(!FREE(R16(ST+0x10))){ s->z.on=0; MV=2; return; } go(); }
/* a new target within the arrival tolerance while a Move of ours is on its way: carry on to it.  0 = the stock code ends the move */
__attribute__((section(".text.near"),used)) u32 near_(const u8*r){ if(s->magic!=MAGIC||MV!=3||!s->z.on||BUSY||!FREE(R16(ST+0x10))) return 0; aim(r); go(); return 1; }
/* steadier AF: a Scan and its way to the start by thrust alone (a set point makes a slow lens stop and go, and the stock PID can swing around the start for ever).  Speeds in 1/16 unit per 5 ms.  The sweep: SLOW = 9 units per frame of 16.7 ms,
   faster if the window would take more than some 15 frames, because the A6300 works on 16 positions at most.  The way to the start: full thrust, brake, and again if it is more than 5 units off (three times at most).  A drive up to the soft end as well,
   with the thrust it has asked for.  sw: 1 getting to speed, 2 at speed, 3 braking.  Never more thrust than the limit of the moment (0x20000458).  After the brake it coasts some v * 24 / 5 (the window has 5 units more at each side); an end of the travel
   has to be reached, because a scan that ends before it is not over for the A6300 */
#define SLOW 43
static void leg(s32 tg){ s32 dir=R8(ST)==2?1:-1,x,v,rem,u,cl=R32(0x20000458); u8 ds=DSV,e=dir>0?ds!=2&&tg>=MAXP-1:tg<=1; u32 t=TICK; R32(0x2000043C)=0;
  if(s->sw&&t-s->bt<50) return; s->bt=t; x=PP(0,16); v=(x-PP(25,16))*dir; rem=(tg*16-x)*dir;
  if(!s->sw){ s->sw=1; s->ui=s->redo=0; s->q=lim(iabs(tg*16-x)/50,SLOW,90); s->px=x; s->pt=s->tu=t; }
  if(iabs(x-s->px)>48){ s->px=x; s->pt=t; } else if(t-s->pt>(e&&rem<320?3000:15000)) goto end;                  /* at the stop, or blocked */
  if(s->sw<3){ if(e&&dir<0?rem<=8:(rem<=(e?8:32)||(v>0&&rem*5<=v*(ds==2?24:e?20:16)))){ BRK(); s->sw=3; return; }
    if(ds!=3){ OUT(dir*cl); return; }
    if(s->sw==1){ if(v*3<s->q*2){ OUT(dir*cl); return; } s->sw=2; s->tu=t; }
    if(t-s->tu>=500){ s->tu=t; s->ui=lim(s->ui+(s->q-v)*3/2,-1200,2000); } u=lim(2500+(s->q-29)*45+s->ui,1200,5040); OUT(dir*(u>cl?cl:u)); return; }
  BRK(); if(iabs(v)>25) return;
  if(ds==2&&iabs(rem)>80&&s->redo<3){ s->redo++; s->sw=1; s->px=x; s->pt=t; if(rem<0) R8(ST)=T06[7]=6-R8(ST); return; }
  end: BRK(); s->sw=0; R8(ST)=0; if(e&&rem<320) R8(ST+1)=dir>0?0x2A:0x52; }
__attribute__((section(".text.mstall"),used)) void mstall(void){ s32 tg=R16(ST+0x10);
  if(s->magic==MAGIC && !s->z.on) s->h=0;
  if(STEADY && s->magic==MAGIC && STATE<9 && BUSY && R8(ST) && (DSV>=2||(ATEND(tg)&&R8(ST)==2))){ s->z.on=0; leg(tg); return; }
  if(s->magic!=MAGIC || STATE>=9 || BUSY || !FREE(tg) || !R8(ST)){ s->z.on=0; ((void(*)(void))0x080216E9u)(); return; }
  u32 t=TICK; s32 x=PP(0,20); R32(0x2000043C)=0; tg=s->tv&&(s->raw>>2)==tg?s->raw*4:tg*16;
  { u32 i=R8(0x20000432); s->z.w=cfg.rx[i>9?0:i]; }
  if(tg!=s->goal){ s->goal=tg; s->again=s->more=0; }
  if(s->z.on&&s->z.ph>=3&&s->z.ph!=4&&!s->again&&iabs(tg-x)>cfg.motor.c0*2+64){ s->again=1; s->z.on=0; }          /* turned round, or a far target came during the last pulses: too far for pulses, travel again (once per target) */
  if(!s->z.on||iabs(x-s->px)>48){ s->px=x; s->pt=t; if(s->z.on&&s->z.ph<3) s->z.tb=t; }                             /* the time limit of the stop control starts when the lens has arrived: the whole travel takes longer than that */
  if(s->z.on&&s->z.ph<3&&t-s->pt>25000){ BRK(); s->z.on=0; R8(ST)=0; if(ATEND(tg>>4)) R8(ST+1)=0x2A; return; }                                       /* blocked */
  if(c2step(&s->z,&cfg.motor,tg,t)){
    if(s->more<3&&iabs(PP(0,40)-PP(60,40))>14){ s->more++; c2step(&s->z,&cfg.motor,tg,t); return; }                                                 /* in place, but still coasting: wait for it to stand and look again */
    R8(ST)=0; if(ATEND(tg>>4)) R8(ST+1)=0x2A;                                                                       /* at the far end, as the stock code reports it there */
    if(iabs(PP(0,20)-PP(40,20))<24){ s->hold=(PP(0,60)+2)>>2; s->h=2; } } }      /* report where it is, not where it should be */
__attribute__((section(".text.mpid"),used)) void mpid(void){ if(s->magic==MAGIC && (s->z.on||s->sw)) return; ((void(*)(void))0x0802177Du)(); }
/* every pass of the main loop */
__attribute__((section(".text.tick"),used)) void tick(void){ u32 i;
  if(s->magic!=MAGIC){ for(i=0;i<sizeof(struct S)/4;i++) ((volatile u32*)s)[i]=0; s->tm=s->rt=TICK; s->magic=MAGIC; }
  sample(); if(MV==3) s->tl=TICK; else { if(s->z.on) s->ld=0; s->z.on=0; }                       /* still on: ended by a Stop */
  if(MV!=3||!BUSY) s->sw=0;
  if(STEADY){ s32 f,m; i=R16(0x20000462); f=i&&i<65?R16(0x200002EAu+6*(i-1)):440; i=R8(0x20000432); m=cfg.lim[i>9?0:i];          /* f = the end that the calibration has found */
    s->soft=m&&m+OVER<f-2&&AFMF!=3&&STATE<9; f=s->soft?m+OVER:f; if(MAXP!=f){ if(s->soft) s->home=1; R16(0x20000460)=f; }
    i=0x1000+(s->soft?m*(cfg.flags&1?1:4):cfg.flags&1?500:2000); T06[15]=i; T06[16]=i>>8;                               /* the upper limit that the body gets; without a limit the one of the stock code (or of the patch for the unit 1:1) */
    if(s->soft&&!MV&&POS>=m-2&&T06[6]==2) T06[6]=R8(ST+1)=0x2A;                                                       /* at rest at the far end, however it has come there */
    if(BUSY) s->ld=s->home=0;
    if(s->home&&!MV&&STATE==5&&s->rn>=40){ s->home=0; if(s->soft&&POS>MAXP){ R16(ST+0x10)=MAXP; s->tv=0; s->ld=0; go(); s->lt=MAXP*4; } } } }        /* AF again after MF beyond the limit: back to it */
