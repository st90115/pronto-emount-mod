/* stop control for a motor with free play between drive and lens: travel, slow approach, stand still, single pulses.
   Positions in 1/16 unit; PP(a,n) = mean position of n readings (one per 0.2 ms), the newest a skipped; times in 10 us ticks. */
#ifndef C2_TYPES
#define C2_TYPES
typedef struct { unsigned char U,c0,c1,w0,g,tol,wmax,st,want,grow,up,u2,c2,cv2,rb,rev; } P2;
typedef struct { unsigned char ph,on,nr; int tgt,d,ld,wd,x0; unsigned t0,ts,tb; } Z2;
#endif
#ifdef OUT
#ifndef NRV
#define NRV 1
#define NRF 40
#endif
static int ab2(int x){return x<0?-x:x;}
static int c2step(Z2*z,const P2*p,int tgt,unsigned now){      /* tgt in 1/16 unit; a change below half a unit does not start again */
  int x,v,r;
  if(!z->on){ z->on=1; z->nr=0; z->tgt=tgt; z->tb=z->ts=now; r=tgt-PP(0,20); z->d=z->ld=r>0?1:-1; z->wd=p->w0*100/16; z->ph=3; if(ab2(r)>p->c0*2+32){ z->ph=0; OUT(z->d*p->U*20); } else BRK(); return 0; }
#ifndef NOTRACK
  if(ab2(z->tgt-tgt)>=8){                                                  /* a new target while under way: carry on, do not start again */
    z->tgt=tgt; z->tb=now; z->nr=0; x=PP(0,10); r=tgt-x;
    if(z->ph<3){ v=(x-PP(25,10))*z->d; if(v<0)v=0; if(r*z->d<=0){ BRK(); z->ph=3; z->ts=now; } else if(z->ph==2 && r*z->d>p->c0*2+p->c1*v/20+64){ z->ph=0; OUT(z->d*p->U*20); } }
    else if(ab2(r)>p->c0*2+32 && z->ph!=4){ z->d=r>0?1:-1; if(z->d!=z->ld) z->wd=p->w0*100/16; z->ld=z->d; z->ph=0; OUT(z->d*p->U*20); }
    else if(z->ph==6){ z->ph=3; z->ts=now-p->g*100/8; } }
#else
  if(ab2(z->tgt-tgt)>=8){ z->on=0; return 0; }
#endif
  if(now-z->tb>60000){ BRK(); z->on=0; return 1; }
  switch(z->ph){
  case 0: x=PP(0,10); v=(x-PP(25,10))*z->d; if(v<0)v=0;                   /* 1/16 unit per 5 ms */
    if((z->tgt-x)*z->d<=p->c0*2+p->c1*v/20){ z->t0=now; if(p->rb){ z->ph=1; OUT(-z->d*p->U*20);} else { z->ph=2; OUT(z->d*p->u2*20);} } break;
  case 1: if(now-z->t0>=p->rb*100u/16){ z->ph=2; z->t0=now; OUT(z->d*p->u2*20);} break;
  case 2: x=PP(0,16); v=(x-PP(40,16))*z->d; if(v<0)v=0;                    /* per 8 ms */
    if((z->tgt-x)*z->d<=p->c2+p->cv2*v/64||now-z->t0>25000){ BRK(); z->ph=3; z->ts=now; } break;
  case 3: if(now-z->ts<p->g*100u/8) break; if(ab2(PP(0,20)-PP(40,20))*4>=p->st && now-z->ts<6000) break;
    x=PP(0,40); r=z->tgt-x; if(ab2(r)*2<=p->tol){ z->ph=6; z->ts=now; break; }
  pulse: if(now-z->tb>50000){ BRK(); z->on=0; return 1; }
    z->d=r>0?1:-1; if(z->d!=z->ld){ z->wd=p->w0*100/16*p->rev/32; if(z->nr<9) z->nr++; for(v=NRV;v<z->nr;v++) z->wd=z->wd*NRF/64; z->ld=z->d; }       /* pulses that go back and forth get shorter */ z->x0=x; z->t0=now; z->ph=4; OUT(z->d*p->up*20); break;
  case 4: if((int)(now-z->t0)>=z->wd){ BRK(); z->ph=5; z->ts=now; } break;
  case 5: if(now-z->ts<p->g*100u/8) break;
    { int m=(PP(0,20)-z->x0)*z->d,a=ab2(z->tgt-z->x0)*p->want/128,k; if(m<8) z->wd=z->wd*p->grow/64; else { k=a*64/m; if(k>83)k=83; if(k<38)k=38; z->wd=z->wd*k/64; }
      if(z->wd>p->wmax*100/8) z->wd=p->wmax*100/8; if(z->wd<100) z->wd=100; }
    z->ph=3; z->ts=now; break;
  case 6: if(now-z->ts<1200) break;                                        /* in place: confirmed with a mean of 20 ms */
    x=PP(0,100); r=z->tgt-x; if(ab2(r)*2<=p->tol){ BRK(); z->on=0; return 1; } goto pulse; }
  return 0; }
#endif
/* C2_CODE */
