# -*- coding: utf-8 -*-
"""PRONTO V1.03 韌體編輯器 (Windows / tkinter).  匯入 BIN -> 修改欄位 -> 另存新檔。
空白欄位 = 維持匯入 BIN 裡的原值；任何欄位超出範圍會提醒並且不產生 BIN。"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os, sys, json
import pronto_core as c
SLOT_KEYS=('s05A','s05B','s28A','s28B')
SLOT_NAMES=('0x05 slot A','0x05 slot B','0x28 slot A','0x28 slot B')
SLOT_DEFAULTS={'s05A':c.DEF05A,'s05B':c.DEF05B,'s28A':c.DEF28A,'s28B':c.DEF28B}

class App(tk.Tk):
    def __init__(s):
        super().__init__(); s.title('PRONTO V1.03 韌體編輯器'); s.resizable(False,False)
        s.raw=None; s.p=None; s.orig={}
        s.ev=tk.IntVar(value=0)          # 0 = 1/3 檔, 1 = 1/2 檔
        s.stop=tk.BooleanVar(value=True); s.pins=tk.BooleanVar(value=True); s.optfile=tk.BooleanVar(value=False); s.drivescan=tk.BooleanVar(value=False); s.dsspeed=tk.BooleanVar(value=True); s.dsabsorb=tk.BooleanVar(value=True); s.scanpwm=tk.StringVar(value='2500')
        s.unit=tk.BooleanVar(value=False); s.pid=tk.BooleanVar(value=False)
        s.kick=tk.StringVar(); s.creep=tk.StringVar(); s.tol=tk.StringVar(); s.fnauto=tk.BooleanVar(value=True); s.fnsnap=tk.BooleanVar(value=True); s.fnmode=tk.IntVar(value=2); s.caps=tk.StringVar(); s.rechist=tk.BooleanVar(value=True); s.posfix=tk.BooleanVar(value=True); s.start=tk.StringVar(value='8'); s.fnmin=tk.StringVar()
        top=ttk.Frame(s,padding=6); top.grid(row=0,column=0,columnspan=2,sticky='w')
        ttk.Button(top,text='匯入 BIN…',command=s.load).grid(row=0,column=0,padx=3)
        s.lbl=ttk.Label(top,text='尚未匯入'); s.lbl.grid(row=0,column=1,padx=6)
        ttk.Label(top,text='光圈類欄位刻度（全部共用）:').grid(row=0,column=2,padx=(20,3))
        ttk.Radiobutton(top,text='1/3 檔',variable=s.ev,value=0).grid(row=0,column=3)
        ttk.Radiobutton(top,text='1/2 檔',variable=s.ev,value=1).grid(row=0,column=4)
        ttk.Checkbutton(top,text='關機 STOP + 關 ADC',variable=s.stop).grid(row=0,column=5,padx=(15,3))
        ttk.Checkbutton(top,text='睡眠時放開腳位（需 STOP）',variable=s.pins).grid(row=0,column=6,padx=(3,15))
        ttk.Button(top,text='另存新檔…',command=s.save).grid(row=0,column=7,padx=3)
        tb=ttk.Frame(top); tb.grid(row=1,column=0,columnspan=8,sticky='w',pady=(4,0))
        ttk.Button(tb,text='儲存設定…',command=s.save_settings).pack(side='left',padx=3)
        ttk.Button(tb,text='讀取設定…',command=s.load_settings).pack(side='left',padx=3)
        ttk.Button(tb,text='關閉',command=s.destroy).pack(side='left',padx=3)
        ttk.Label(tb,text='（設定檔 .json 存的是目前畫面上填的所有值；讀取前要先匯入 BIN）').pack(side='left',padx=6)
        g=ttk.Frame(s,padding=6); g.grid(row=1,column=0,sticky='nw')
        heads=['索引','鏡頭選擇光圈\n(f 1.0–22.6 任意值)','名稱\n(≤19 字元)','焦距 mm\n(1–255)','最大光圈\n(f 值 1.0–22.6)','最小光圈\n(f 值 1.0–22.6)','離焦比例\n(0–255)','出瞳距離 mm\n(10–273)']
        for j,h in enumerate(heads): ttk.Label(g,text=h,justify='center').grid(row=0,column=j,padx=3)
        s.v={k:[tk.StringVar() for _ in range(10)] for k in ('sel','name','focal','maxap','minap','defocus','xpd')}
        s.slots={k:[tk.StringVar() for _ in range(10)] for k in SLOT_KEYS}
        wid={'sel':9,'name':24,'focal':8,'maxap':11,'minap':11,'defocus':9,'xpd':10}
        for i in range(10):
            ttk.Label(g,text=str(i)).grid(row=i+1,column=0)
            for j,k in enumerate(('sel','name','focal','maxap','minap','defocus','xpd')):
                ttk.Entry(g,textvariable=s.v[k][i],width=wid[k],justify='left' if k=='name' else 'center').grid(row=i+1,column=j+1,padx=2,pady=1)
        sl=ttk.LabelFrame(s,text='每個鏡頭索引的 0x05 / 0x28 slot A、B（各 6 byte hex；空白 = 維持原值）',padding=6); sl.grid(row=1,column=1,sticky='nw',padx=6,pady=6)
        for j,h in enumerate(['索引']+list(SLOT_NAMES)): ttk.Label(sl,text=h,justify='center').grid(row=0,column=j,padx=3)
        for i in range(10):
            ttk.Label(sl,text=str(i)).grid(row=i+1,column=0)
            for j,key in enumerate(SLOT_KEYS): ttk.Entry(sl,textvariable=s.slots[key][i],width=19,justify='center').grid(row=i+1,column=j+1,padx=2,pady=1)
        bf=ttk.Frame(sl); bf.grid(row=11,column=0,columnspan=5,sticky='w',pady=3)
        ttk.Button(bf,text='全部索引填入預設值',command=s.slot_defaults).pack(side='left')
        ttk.Label(bf,text='　預設：0x05 A = 00×6；0x05 B = 26 E1 F6 F6 F6 F5；0x28 A = 00×6；0x28 B = D1 D0 D5 E8 E9 EF').pack(side='left')
        r=ttk.Frame(s,padding=6); r.grid(row=2,column=0,sticky='nw')
        nf=ttk.Frame(s,padding=6); nf.grid(row=2,column=1,sticky='nw')
        ttk.Checkbutton(r,text='Fn 選鏡頭時回報的光圈範圍，自動取自上表「鏡頭選擇光圈」的最寬～最窄',variable=s.fnauto).grid(row=2,column=0,columnspan=11,sticky='w')
        ttk.Label(r,text='Fn 選鏡頭時回報光圈的方式:').grid(row=7,column=0,sticky='w')
        ttk.Radiobutton(r,text='不處理（機身要求什麼就回報什麼）',variable=s.fnmode,value=0).grid(row=7,column=1,columnspan=10,sticky='w')
        ttk.Radiobutton(r,text='改成最接近的設定值',variable=s.fnmode,value=1).grid(row=8,column=1,columnspan=10,sticky='w')
        ttk.Radiobutton(r,text='每撥一格跳到相鄰的設定值（機身採用回報值時使用）',variable=s.fnmode,value=2).grid(row=9,column=1,columnspan=10,sticky='w')
        ttk.Label(r,text='連續刻度填入：起始光圈 f').grid(row=10,column=0,sticky='w')
        ttk.Entry(r,textvariable=s.start,width=6,justify='center').grid(row=10,column=1,columnspan=2)
        ttk.Button(r,text='依上方刻度（1/3 或 1/2 檔）填入 10 格連續光圈',command=s.fill_consecutive).grid(row=10,column=3,columnspan=8,sticky='w')
        ttk.Label(r,text='（取消勾選才可手動填）Fn 最大光圈 f 值:').grid(row=2,column=0,sticky='w') if False else None
        ttk.Label(r,text='手動：Fn 最大光圈 f 值').grid(row=3,column=0,sticky='w')
        s.fn=tk.StringVar(); ttk.Entry(r,textvariable=s.fn,width=8,justify='center').grid(row=3,column=1,columnspan=2)
        ttk.Label(r,text='最小光圈 f 值').grid(row=3,column=3,columnspan=3,sticky='e')
        ttk.Entry(r,textvariable=s.fnmin,width=8,justify='center').grid(row=3,column=6,columnspan=2)
        ttk.Checkbutton(r,text='機身位置單位 1:1（範圍 0–500，原廠 0–2000）',variable=s.unit).grid(row=4,column=0,sticky='w')
        pf=ttk.Frame(r); pf.grid(row=5,column=0,columnspan=11,sticky='w')
        ttk.Checkbutton(pf,text='PID：誤差 0 立刻煞車＋最小推力',variable=s.pid).pack(side='left')
        ttk.Label(pf,text='　起步推力（0–5040）:').pack(side='left')
        ttk.Entry(pf,textvariable=s.kick,width=7,justify='center').pack(side='left')
        ttk.Label(pf,text='　維持推力（0–5040）:').pack(side='left')
        ttk.Entry(pf,textvariable=s.creep,width=7,justify='center').pack(side='left')
        ttk.Label(r,text='宣告給機身的訊息 ID（訊息 0x01，hex 逗號分隔；只能刪除，不能新增）:').grid(row=13,column=0,columnspan=11,sticky='w')
        ttk.Entry(r,textvariable=s.caps,width=72).grid(row=14,column=0,columnspan=11,sticky='w')
        ttk.Button(r,text='移除未實作的 11, 13, 14, 15, 17, 1A, 1F, 29, 2A, 2B, 34',command=s.drop_caps).grid(row=15,column=0,columnspan=6,sticky='w')
        ttk.Checkbutton(r,text='記錄歷史修正：只記錄停止／移動指令的完成回覆（避免機身送來不認得的指令時，覆寫記憶體）',variable=s.rechist).grid(row=17,column=0,columnspan=11,sticky='w')
        ttk.Checkbutton(r,text='光學檔：宣告並回覆 0x3D／0x3A／0x3B（每個索引用上表的出瞳距離、最大／最小光圈、焦距；未實機驗證）',variable=s.optfile).grid(row=19,column=0,columnspan=11,sticky='w')
        df=ttk.Frame(r); df.grid(row=20,column=0,columnspan=11,sticky='w')
        ttk.Checkbutton(df,text='Drive 0x3C／掃描 0x1F：宣告並處理（需同時勾選「記錄歷史修正」）',variable=s.drivescan).pack(side='left')
        ttk.Label(df,text='　掃描推力上限（300–5040）:').pack(side='left')
        ttk.Entry(df,textvariable=s.scanpwm,width=7,justify='center').pack(side='left')
        df2=ttk.Frame(r); df2.grid(row=21,column=0,columnspan=11,sticky='w')
        ttk.Label(df2,text='　　').pack(side='left')
        ttk.Checkbutton(df2,text='Drive 推力依速度調整（取消 = 用一般移動推力）',variable=s.dsspeed).pack(side='left')
        ttk.Checkbutton(df2,text='　同方向 Drive 接續不重新起步（取消 = 每個 Drive 都重新起步）',variable=s.dsabsorb).pack(side='left')
        ttk.Checkbutton(r,text='位置回報修正：0x06 的「目前位置」pl[20..21] 同步實際位置，並把「位置有效」旗標 pl[6] 設為 0x10（與其他轉接環一致）',variable=s.posfix).grid(row=18,column=0,columnspan=11,sticky='w')
        ttk.Label(r,text='到位容許 ±（感測器單位 0–50，原廠 3；移動目標與目前位置差在此範圍內就不移動）:').grid(row=6,column=0,columnspan=8,sticky='w')
        ttk.Entry(r,textvariable=s.tol,width=5,justify='center').grid(row=6,column=8,columnspan=2)
        note=('說明：空白 = 維持匯入 BIN 的原值。最大／最小光圈等欄位輸入 f 值，會對齊到所選刻度（1/3 或 1/2 檔）。'
              '「鏡頭選擇光圈」可填 f/1.0–f/22.6 的任意值，不受刻度限制；機身送來的光圈會對應到數值最接近的索引，兩個索引不可填相同值。'
              '超出範圍時會提醒，且不會產生 BIN。')
        ttk.Label(nf,text=note.replace(' ','\u00a0'),wraplength=600,justify='left').pack(anchor='w',pady=(0,8))
        note2=('光學檔的固定值（每個索引只有出瞳距離、焦距、最大／最小光圈會變）：'
               '0x3D 回 pl[0] = 01（只宣告 0 號檔），其餘 0。0x3A 回狀態 00、大小 416（檔案 400 + 16）、1 頁；0x3A 要 0 號以外的檔不回覆。'
               '0x3B 檔案：LF 版本 0x0B、型號 0x9140、全片幅（LC[0] = 1）；LC = [1, 848, 1008, 最大光圈, 3195, 0]（848、1008、3195 沿用永諾 50 DF，意義未知）；'
               '對焦軸 8 點 = 轉接環伸出 0–5 mm 換算成拍攝距離（最後一點 0x700 = 無限遠）；光圈軸 3 列 = 全開、最小光圈、結束列 2645；'
               'type 0 = 出瞳 mm × 15（無限遠），(出瞳 + 5) × 15（最近）；type 1、2 第 0 欄 = 有效光圈（全開 = 最大光圈，最小光圈列 = 最小光圈），'
               '外圈依永諾 50 DF 的形狀，邊緣倍數 = 6 − 0.06 × 焦距（焦距限 30–70 mm）；最後 4 bytes = 全部 32 位元字的 XOR。'
               '光圈單位：GUI 光圈碼每檔 8，檔案每檔 256，檔案值 = 32 ×（光圈碼 − 8）。'
               'Drive／掃描：掃描兩端各外加 5 個感測器單位；Drive 推力 = 掃描推力上限 ÷ 2 + 速度 × 掃描推力上限 ÷ 128（300–5040）。')
        ttk.Label(nf,text=note2.replace(' ','\u00a0'),wraplength=600,justify='left').pack(anchor='w')
    # ---- helpers ----
    def fill(s,p):
        ev=p['ev']; s.ev.set(0 if ev==0.3 else 1); s.stop.set(p['stop']); s.pins.set(True if p['ver']<14 else p['stoppins'])
        s.unit.set(p['unit']); s.pid.set(p['pid']); s.rechist.set(True if p['ver']<8 else p['rechist']); s.posfix.set(True if p['ver']<10 else p['posfix']); s.caps.set(','.join('%02X'%i for i in p['caps'])); s.kick.set(str(p['kick'])); s.tol.set(str(p['tol'])); s.creep.set(str(p['creep']))
        s.orig={}
        for i in range(10):
            f=p['sel'][i]; t=('%g'%c.STOCK_SEL_F[i]) if f is None else ('%g'%round(f,2))
            s.v['sel'][i].set(t); s.orig[('sel',i)]=t
            s.v['name'][i].set(p['name'][i]); s.v['focal'][i].set(str(p['focal'][i])); s.v['defocus'][i].set(str(p['defocus'][i])); s.v['xpd'][i].set('%g'%p['xpd'][i])
            for k in ('maxap','minap'):
                t=c.fmt_f(c.code_to_f(p[k][i])); s.v[k][i].set(t); s.orig[(k,i)]=t
        for key in SLOT_KEYS:
            for i in range(10): s.slots[key][i].set(' '.join('%02X'%b for b in p[key][i]))
        t=c.fmt_f(c.code_to_f(p['fnmax'])); s.fn.set(t); s.orig[('fn',0)]=t
        t=c.fmt_f(c.code_to_f(p['fnmin'])); s.fnmin.set(t); s.orig[('fnmin',0)]=t
        s.optfile.set(p['optfile']); s.drivescan.set(p['drivescan']); s.dsspeed.set(p.get('dsspeed',True)); s.dsabsorb.set(p.get('dsabsorb',True)); s.scanpwm.set(str(p['scanpwm'])); s.fnauto.set(True if p['ver']<3 else p['fnauto']); s.fnmode.set(2 if p['ver']<4 else (2 if p['fnstep'] else (1 if p['fnsnap'] else 0)))
    def fill_consecutive(s):
        import unicodedata
        try: f=float(unicodedata.normalize('NFKC',s.start.get()).strip().lower().lstrip('f/').replace(',','.'))
        except Exception: messagebox.showwarning('欄位不合規定','起始光圈必須是 f 值數字'); return
        ev=0.3 if s.ev.get()==0 else 0.5; nom=c.nominal(ev); k0=c.snap_grid(max(1.0,min(22.0,f)),ev)
        if k0+10>len(nom): messagebox.showwarning('超出範圍','從 f/%g 起連續 10 格會超過 f/22，請把起始光圈調寬一點'%nom[k0]); return
        for i in range(10): s.v['sel'][i].set('%g'%nom[k0+i])
    def slot_defaults(s):
        for key in SLOT_KEYS:
            for i in range(10): s.slots[key][i].set(' '.join('%02X'%b for b in SLOT_DEFAULTS[key]))
    def drop_caps(s):
        try: cur=[int(x,16) for x in s.caps.get().replace(' ','').split(',') if x]
        except Exception: messagebox.showwarning('欄位不合規定','訊息 ID 必須是 hex，用逗號分隔'); return
        s.caps.set(','.join('%02X'%i for i in cur if i not in c.DROP_CAPS))
    def load(s):
        fn=filedialog.askopenfilename(title='選擇 BIN',filetypes=[('BIN','*.bin'),('All','*.*')])
        if not fn: return
        try:
            raw=open(fn,'rb').read(); p,_=c.parse(raw)
        except Exception as e:
            messagebox.showerror('匯入失敗',str(e)); return
        s.raw=raw; s.p=p; s.fill(p); s.lbl.config(text=os.path.basename(fn))
        if p.get('foreign'): messagebox.showwarning('有不認得的修改','這個檔案的原廠程式區，和原廠 V1.03 有本工具不認得的差異（不是本工具產生的修改）。\n\n存檔時這些差異會原樣保留；如果不確定來源，請改匯入原廠 BIN。')
        if p.get('legacy'): messagebox.showinfo('已移除的功能','這個檔案含有這些已移除的功能：\n'+'、'.join(p['legacy'])+'\n\n存檔時會一併移除，行為回到原廠。')
    def collect(s):
        """read all fields -> params; blank = keep original; raise ValueError on bad input"""
        if s.p is None: raise ValueError('請先匯入 BIN')
        p={k:(list(v) if isinstance(v,list) else v) for k,v in s.p.items()}
        ev=0.3 if s.ev.get()==0 else 0.5; p['ev']=ev; p['stop']=s.stop.get(); p['stoppins']=s.pins.get(); p['optfile']=s.optfile.get(); p['drivescan']=s.drivescan.get(); p['dsspeed']=s.dsspeed.get(); p['dsabsorb']=s.dsabsorb.get(); p['unit']=s.unit.get(); p['pid']=s.pid.get(); p['rechist']=s.rechist.get(); p['posfix']=s.posfix.get();
        try: p['caps']=sorted(set(int(x,16) for x in s.caps.get().replace(' ','').split(',') if x))
        except Exception: raise ValueError('宣告的訊息 ID 必須是 hex，用逗號分隔（例如 01,02,05）')
        def num(txt,lo,hi,what,base=10):
            try: v=int(txt.strip(),base)
            except Exception: raise ValueError('%s 必須是整數%s'%(what,'（hex）' if base==16 else ''))
            if not lo<=v<=hi: raise ValueError('%s 超出範圍 %s–%s'%(what,hex(lo) if base==16 else lo,hex(hi) if base==16 else hi))
            return v
        def fval(txt,what):
            import unicodedata,re
            t=unicodedata.normalize('NFKC',txt).strip().lower().replace(',','.').replace('。','.')
            t=re.sub(r'^(f/|f|f-|f\s*)','',t).strip()
            try: f=float(t)
            except Exception: raise ValueError('%s 必須是 f 值數字（例如 1.6、2.8 或 f/1.6），你輸入的是「%s」'%(what,txt))
            if not 1.0<=f<=22.7: raise ValueError('%s 超出範圍 f/1.0–f/22.6'%what)
            return f
        for k,v,w in (('kick',s.kick,'起步推力'),('creep',s.creep,'維持推力')):
            if v.get().strip(): p[k]=num(v.get(),0,5040,w)
        if s.tol.get().strip(): p['tol']=num(s.tol.get(),0,50,'到位容許')
        if s.scanpwm.get().strip(): p['scanpwm']=num(s.scanpwm.get(),300,5040,'掃描推力上限')
        for i in range(10):
            t=s.v['sel'][i].get()
            if t.strip() and t!=s.orig.get(('sel',i)): p['sel'][i]=round(fval(t,'索引%d 鏡頭選擇光圈'%i),2)
            elif t.strip()=='' : pass
            t=s.v['name'][i].get()
            if t!='' : p['name'][i]=t
            for k,lo,hi,w in (('focal',1,255,'焦距'),('defocus',0,255,'離焦比例')):
                t=s.v[k][i].get()
                if t.strip(): p[k][i]=num(t,lo,hi,'索引%d %s'%(i,w))
            t=s.v['xpd'][i].get().strip()
            if t:
                try: x=float(t.replace(',','.'))
                except Exception: raise ValueError('索引%d 出瞳距離必須是數字（mm）'%i)
                if not 10.0<=x<=273.0: raise ValueError('索引%d 出瞳距離超出範圍 10–273 mm'%i)
                p['xpd'][i]=round(x,1)
            for k,w in (('maxap','最大光圈'),('minap','最小光圈')):
                t=s.v[k][i].get()
                if t.strip() and t!=s.orig.get((k,i)):
                    p[k][i]=c.code_from_grid(c.snap_grid(fval(t,'索引%d %s'%(i,w)),ev),ev)
        import re as _re
        for key,nm in zip(SLOT_KEYS,SLOT_NAMES):
            for i in range(10):
                t=s.slots[key][i].get()
                if not t.strip(): continue
                parts=[x for x in _re.split(r'[\s,]+',t.strip()) if x]
                if len(parts)!=6: raise ValueError('索引%d %s 需要剛好 6 個 byte（hex，例如 26 E1 F6 F6 F6 F5），目前是 %d 個'%(i,nm,len(parts)))
                p[key][i]=[num(x,0,255,'索引%d %s 的 byte'%(i,nm),16) for x in parts]
        p['fnauto']=s.fnauto.get(); p['fnsnap']=(s.fnmode.get()==1); p['fnstep']=(s.fnmode.get()==2)
        t=s.fn.get()
        if t.strip() and t!=s.orig.get(('fn',0)): p['fnmax']=c.code_from_grid(c.snap_grid(fval(t,'Fn 最大光圈'),ev),ev)
        t=s.fnmin.get()
        if t.strip() and t!=s.orig.get(('fnmin',0)): p['fnmin']=c.code_from_grid(c.snap_grid(fval(t,'Fn 最小光圈'),ev),ev)
        return p
    def save(s):
        try:
            p=s.collect(); out=c.build(s.raw,p)
            if p.get('foreign') and not messagebox.askyesno('有不認得的修改','匯入的檔案在原廠程式區有本工具不認得的差異，新檔會原樣保留這些差異。\n\n仍要另存新檔嗎？'): return
        except ValueError as e:
            messagebox.showwarning('欄位不合規定，未修改 BIN 檔',str(e)); return
        except Exception as e:
            messagebox.showerror('錯誤',repr(e)); return
        fn=filedialog.asksaveasfilename(title='另存新檔',defaultextension='.bin',filetypes=[('BIN','*.bin')])
        if not fn: return
        open(fn,'wb').write(out)
        messagebox.showinfo('完成','已另存：%s（%d bytes）\n原檔沒有被修改。刷入前請先備份原廠韌體。'%(os.path.basename(fn),len(out)))
    SKIP_KEYS=('legacy','foreign')
    def save_settings(s):
        try: p=s.collect()
        except ValueError as e:
            messagebox.showwarning('欄位不合規定，未儲存設定',str(e)); return
        fn=filedialog.asksaveasfilename(title='儲存設定',defaultextension='.json',filetypes=[('設定檔','*.json')])
        if not fn: return
        d={k:v for k,v in p.items() if k not in s.SKIP_KEYS}; d['ver']=16; d['_tool']='PRONTO V1.03 editor settings'
        with open(fn,'w',encoding='utf-8') as f: json.dump(d,f,ensure_ascii=False,indent=1)
        messagebox.showinfo('完成','已儲存設定：%s'%os.path.basename(fn))
    def load_settings(s):
        if s.p is None:
            messagebox.showwarning('請先匯入 BIN','設定要套用在一個匯入的 BIN 上，請先匯入原廠 BIN（或本工具產生的檔案）。'); return
        fn=filedialog.askopenfilename(title='讀取設定',filetypes=[('設定檔','*.json'),('All','*.*')])
        if not fn: return
        try:
            with open(fn,encoding='utf-8') as f: d=json.load(f)
            if d.get('_tool')!='PRONTO V1.03 editor settings': raise ValueError('不是本工具的設定檔')
            p=dict(s.p); p.update({k:v for k,v in d.items() if k in p and k not in s.SKIP_KEYS}); p['ver']=16
            c.validate(dict(p))
        except Exception as e:
            messagebox.showerror('讀取失敗',str(e)); return
        s.p=p; s.fill(p)
        messagebox.showinfo('完成','已讀取設定：%s\n畫面上的值已換成設定檔的內容，按「另存新檔」才會產生 BIN。'%os.path.basename(fn))
if __name__=='__main__':
    App().mainloop()
