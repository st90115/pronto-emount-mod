/* PRONTO (Fotodiox LM-SONYE MkII, V1.03): test program.  Runs behind the patches of pronto_core.py (adapter declaration, precise stop, position unit 1:1).  MIT licence.
   AF: finds the defocus ratio.  After every one-shot AF the lens is moved out of focus by itself; the next half-press gives the distance that the body asks for first.
   What it should have asked for is the distance from there to the sharp place.  The AF stops as soon as it is good enough, a little before the sharp place, so where one run ends will not do (it makes the
   ratio look like the one that is set); the sharp place is the middle between where the runs from either side end.
   MF (Fn key): stops at the positions of the settings, one after the other, for the photos that give the exit pupil distance.
   The numbers go out as the focal length of message 0x28, which the body writes into the EXIF data of a photo.
   Units: position 1 = 10 um from the near stop; time in ticks of 10 us. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef signed int s32; typedef signed short s16;
#define R8(a)  (*(volatile u8*)(a))
#define R16(a) (*(volatile u16*)(a))
#define R32(a) (*(volatile u32*)(a))
#define ST 0x200006C4u                         /* motor state of the stock code: +0 direction (2 far, 4 near), +2 done, +0xC position, +0x10 target */
#define POS  ((s32)R16(ST+0xC))
#define MV R8(0x20000452)                      /* motor: 0 off */
#define STATE R8(0x20000451)                   /* 5 = normal loop */
#define TICK R32(0x20001508)
#define MAXP ((s32)R16(0x20000460))            /* end of travel */
#define AFMF R8(0x200001F2)                    /* 1 AF, 3 MF (Fn key) */
#define DSV R8(0x20001300)                     /* Drive / Scan of pronto_core.py under way */
#define T06 ((volatile u8*)0x20000217u)
#define T28 ((volatile u8*)0x20000257u)
#define RX  ((volatile u8*)0x200005A0u)        /* frame from the body */
#define MAGIC 0x31545354u
#define NG 20
#define SPLIT 45                               /* up to 0.45 mm counts as near */
struct CFG { u32 magic; u8 n,np,cut,near; u16 lo,hi,k,home; u16 pos[8]; u32 start; };        /* start = entry of stop_only.c that begins a Move */
extern const struct CFG cfg;
struct G { s16 req,act,p0; };          /* asked for; gone, at the end 1/16 units from the start to the sharp place; start */
struct S { u32 magic; u8 mf,pi,n,bad,cb,done,run,valid,moves,act,known,want,mark,c28,off,nu; s16 p0,req,sref,cand; u32 tq,tend,tph,t28,k10,f10; s32 idx; u16 val; struct G g[NG]; u8 use[NG]; };
#define s ((struct S*)0x20002800u)
static s32 iabs(s32 x){return x<0?-x:x;}
static void clear(void){ u32 i; for(i=0;i<sizeof(struct S)/4;i++) ((volatile u32*)s)[i]=0; s->magic=MAGIC; s->idx=-1; s->cand=-100; s->tend=s->tph=s->tq=TICK; }
/* the lens goes to p, as with a Move of the body, but nothing is reported */
static void go(s32 p){ static const u8 r[8]={0}; s32 m=MAXP; if(p>m) p=m; if(p<0) p=0; if(!MV&&iabs(p-POS)<=1) return;
  R16(ST+0x10)=p; R8(ST)=p>POS?2:4; R32(0x20000440)=10000; ((void(*)(const u8*))cfg.start)(r); }
/* where the lens waits for the next half-press: beside the sharp place, in turn on both sides, not always equally far; closer after a search that has failed */
/* near and far in turn, two of each: the body may ask for less than it takes when the picture is very blurred.  Never the same distance twice in a row: if the body counts in whole units, its rounding averages out */
static s32 beside(void){ s32 i=s->off,m=(i>>2)*2+(i&1),d=i&2?cfg.lo+(cfg.hi-cfg.lo)*((i>>2)*3%5)/4:cfg.near*(80+m*17%41)/100,a,b,j; if(!(i&2)&&d>SPLIT-3) d=SPLIT-3; for(j=0;j<s->cb&&j<4;j++) d=d*3/4; if(d<20) d=20;
  a=s->sref+d; b=s->sref-d; if(b<50) return a; if(a>MAXP-5) return b; return i&1?b:a; }
/* ratio x 10 of the near (far = 0) or the far ones; 0 = none */
static u32 part(s32 far){ s32 i,j,r[NG],w[NG],n=0,m=0,a=0,d=0; for(i=0;i<s->n;i++) if((iabs(s->g[i].act)>SPLIT*16)==far){ w[n]=i; r[n++]=(s32)s->g[i].act*60/s->g[i].req; }
  for(i=0;i<n;i++){ s32 lt=0,le=0; for(j=0;j<n;j++){ lt+=r[j]<r[i]; le+=r[j]<=r[i]; } if(lt<=n/2&&le>n/2){ m=r[i]; break; } }
  for(i=0;i<n;i++) if(!cfg.cut||n<4||iabs(r[i]-m)*100<=m*cfg.cut){ s->use[s->nu++]=w[i]; a+=iabs(s->g[w[i]].req); d+=iabs(s->g[w[i]].act); }
  a*=16; j=a?((u32)cfg.k*(u32)d*10u+(u32)a/2)/(u32)a:0; return j>499?499:j; }
static void result(void){ s32 i,e[2]={0,0},c[2]={0,0},m; for(i=0;i<s->n;i++){ m=s->g[i].act>0; e[m]+=s->g[i].p0+s->g[i].act; c[m]++; }
  m=c[0]&&c[1]?(e[0]*8/c[0]+e[1]*8/c[1]):(e[0]+e[1])*16/(c[0]+c[1]);                                    /* the sharp place, 1/16 units */
  for(i=0;i<s->n;i++) s->g[i].act=m-s->g[i].p0*16;
  s->nu=0; s->k10=part(0); s->f10=part(1); s->done=1; s->idx=-1; }
/* one half-press is over */
static void ended(void){ s32 pf=POS,act=pf-s->p0,q=s->req,ok; s->run=0; s->tend=TICK; s->off++;
  if(!s->moves){ if(s->valid&&!s->known){ s->known=1; s->sref=pf; } s->want=1; return; }                /* it was sharp already */
  if(!s->known){ s->known=s->want=1; s->sref=pf; return; }                                              /* the first one only finds the sharp place */
  s->want=1; ok=s->valid&&iabs(q)>=4&&iabs(act)>=12&&(q>0)==(act>0)&&iabs(act)<=5*iabs(q)&&iabs(q)<=5*iabs(act);
  if(iabs(pf-s->sref)>20){ if(iabs(pf-s->cand)<=12){ s->sref=pf; s->n=0; } else ok=0; s->cand=pf; } else if(ok) s->sref=(s->sref+pf)/2;          /* not where it was before: only believed the second time, and then what was measured before is worth nothing */
  if(!ok){ if(s->bad<9) s->bad++; if(s->cb<9) s->cb++; return; }
  s->cb=0; s->g[s->n].req=q; s->g[s->n].act=act; s->g[s->n].p0=s->p0; if(++s->n>=cfg.n) result(); }
static u32 rsz(u8 t){ switch(t){ case 0x1C: return 1; case 0x1D: return 5; case 0x1F: return 14; case 0x22: case 0x2E: case 0x2F: return 3; case 0x34: return 24; case 0x3C: return 8; case 0x4A: return 12; } return 0; }
static void rec(volatile u8*r){ s32 v,q; u8 m; if(AFMF==3||STATE!=5||s->done) return;
  if(!s->run){ s->run=s->valid=1; s->moves=0; s->want=0; }
  s->tq=TICK; if(r[0]==0x1C) return; if(r[0]!=0x1D){ s->valid=0; return; }                               /* it searches: no use for this */
  v=r[1]|r[2]<<8; m=r[4]&7; if(m==0) q=v-0x1000-POS; else if(m==4) q=(s16)v; else if(m==6) q=(s16)v*(s32)T06[19]; else return;
  if(s->moves){ if(s->moves<200) s->moves++; return; }
  if(iabs(q)<4) return;                                                                                  /* stay where you are */
  s->moves=1; s->p0=POS; s->req=q; if(MV||iabs(q)>2000||(m==0&&(v<=0x1000||v>=0x1000+MAXP))) s->valid=0; }          /* on its way already, or cut off at the end of the travel */
static u32 lim(s32 v){ v=iabs(v); return v>999?999:v; }
static void put(u32 v){ u32 x=v*10; s->val=v; T28[10]=T28[12]=x; T28[11]=T28[13]=x>>8; }
/* a photo: message 0x28 is asked for twice, both answers have to be the same */
static void photo(void){ u32 t=TICK,i; u8 fresh=s->mark||s->c28>=2||t-s->t28>50000; s->mark=0; s->t28=s->tph=t; if(fresh) s->c28=0; s->c28++;
  if(!fresh) return;
  if(AFMF==3){ put(3000+lim(MV?(s32)R16(ST+0x10):POS)); return; }          /* still on its way: where it is going, not where it is passing */
  if(!s->done){ put(1000+100*s->bad+s->n); return; }
  if(++s->idx>2*s->nu+1) s->idx=0;
  if(!s->idx) put(2000+s->k10); else if(s->idx==1) put(2500+s->f10); else { i=s->use[(s->idx-2)/2]; put(s->idx&1?5000+lim((iabs(s->g[i].act)+8)>>4):4000+lim(s->g[i].req)); } }
/* every message, before the stock code */
__attribute__((section(".text.msg"),used)) void msg(void){ u32 id=RX[5],i=19,n,end; if(s->magic!=MAGIC) return;
  if(id==4){ n=RX[1]|RX[2]<<8; if(n<21||n>120) return; s->act=RX[16]&0x40; end=n-3; while(i<end){ n=rsz(RX[i]); if(!n||i+n>end) return; if(RX[i]==0x1C||RX[i]==0x1D||RX[i]==0x1F||RX[i]==0x3C) rec(RX+i); i+=n; } }
  else if(id==0x28) photo();
  else if(id==0x0A||id==0x1B){ s->mark=1; if(STATE==5||STATE==7) s->tph=TICK; }
  else if(id==0x16) clear(); }
/* short press of the Fn key: the next stop.  Replaces 0x08022F8C (there: from one end to the other) */
__attribute__((section(".text.fnkey"),used)) void fnkey(void){ if(R8(0x20000424)){ R8(0x2000041C)=1; R32(0x20000420)=0; return; } R8(0x2000041C)=0; if(R32(0x20000420)>=100) return;
  if(s->magic!=MAGIC) clear(); if(DSV) return; s->pi=AFMF==3&&s->mf?(s->pi+1)%cfg.np:0; AFMF=3; s->mf=1; s->run=0; go(cfg.pos[s->pi]); }
/* every pass of the main loop */
__attribute__((section(".text.tick"),used)) void tick(void){ u32 t=TICK,q; if(s->magic!=MAGIC) clear(); if(STATE!=5) return;
  if(AFMF==3){ s->mf=1; return; }
  if(s->mf){ if(MV||DSV) return; s->mf=0; s->tend=t; s->run=0; if(s->known&&!s->done) s->want=1; else go(s->known?s->sref:cfg.home); return; }          /* AF again: back to the sharp place, or near infinity */
  if(MV||DSV) return;
  if(s->run){ q=t-s->tq; if(q>80000&&(!s->act||q>300000)) ended(); return; }
  if(s->want&&!s->done&&s->known&&t-s->tend>20000&&t-s->tph>150000){ s->want=0; go(beside()); } }
