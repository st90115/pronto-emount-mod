"""The tab for testbin_core.py: stock BIN in, test BIN out.  MIT licence."""
import os,time,tkinter as tk
from tkinter import ttk,filedialog,messagebox
import testbin_core as t
c=t.c          # pronto_core
STEPS='''【先看】
• 這個 BIN 只用來量測，量完請刷回正式版。它是轉接環身分，不能用 Fn 選鏡頭。
• 刷入後，把轉接環從相機拔下再裝回去。
• 結果寫在照片的焦距裡。按播放看照片資訊就能看到，也可以把照片加進這個程式的分頁。
• 看的是「焦距」，不是「35mm 等效焦距」。
• 關機會清除記錄。量完、照片拍完再關機。

【A. 離焦比例（相機顯示 AF-S）】
1. 相機設 AF-S、相位對焦（A6300：AF System 選相位對焦），對焦點放在畫面正中央。關掉 Pre-AF。
2. 相機放腳架，主體放在上面建議的距離，要有清楚的線條。鏡頭對焦環轉到無限遠。
   鏡頭上的光圈環：開到最大（例如 f/4.5）。量到的值由它決定，收到 f/8 會量成約 1.8 倍。
   相機轉盤的光圈：轉到同一個數字。它不會改變鏡頭實際的光圈，只轉它沒有用。
3. 半按，等綠框，放開。等 2 秒，讓鏡頭自己移到模糊的位置。
4. 重複第 3 步。第一次只用來找清楚的位置，所以總共約 13 次。鏡頭會輪流移開近的和遠的距離。
5. 放開後畫面不再變模糊，就是做完了。
6. 連拍兩張。第一張焦距 2045 = 近的 4.5，第二張 2553 = 遠的 5.3（減掉 2500，再除以 10）。
7. 兩張一起加進「離焦比例」分頁，大字就是要填的值。
   • 遠的比近的大很多：畫面太模糊時，相機第一次本來就要求得比較少。以近的為準。
   • 兩個差不多：就是這個光圈真正的值。
8. 想看每一組的資料，就繼續拍 25 張左右（每組兩張），再到「離焦比例」分頁選「每一組的資料」，把照片全部讀入。

中途想看進度就拍一張：
• 1007 = 已經有 7 次可以用。
• 1207 = 7 次可以用，另外 2 次沒有算進去（沒對到焦、改用掃描、或位置和之前不同）。
• 可以用的次數突然變少：相機或主體動過，清楚的位置變了，所以從頭算起。

【B. 出瞳距離（短按 Fn，相機顯示 MF）】
1. 相機放腳架，對著 10 m 以外、整個畫面到角落都有細節的景物，例如對面的大樓。室內就正對 2 m 以外的書櫃。鏡頭上的光圈環 f/16，鏡頭對焦環轉到無限遠，之後都不要動。
2. 短按 Fn，鏡頭移到第一個位置，等 2 秒，完全停下來再拍一張。
3. 再短按一次，移到下一個位置，一樣等 2 秒再拍。一直到最後一個位置。
4. 照片焦距 3220 = 伸出 2.20 mm。最後一個位置再按一次，會回到第一個位置。
5. 照片全部加進「出瞳距離」分頁，伸出量會自動填好，按「比對照片並計算」。
6. 長按 Fn 2 秒回到 AF-S。

A 和 B 可以隨時切換，A 的記錄不會因為按 Fn 而消失。

【沒有反應，或數字不對時】
• 焦距顯示正常的 15 mm：BIN 沒有刷成功，或沒有拔下重裝。
• 一直停在 1000：主體不在畫面中央、對比太低，或不是相位對焦。
• 第二位數字（沒算進去的次數）一直增加：把「遠的移開」改小，或增加光線。
• 放開後鏡頭沒有移開：再等 2 秒；拍完照後要等久一點。
'''
def num(s,what):
    s=s.strip().replace('，',',')
    try: v=float(s)
    except ValueError: raise t.Bad('「%s」要填數字'%what)
    if v!=v or abs(v)>1e6: raise t.Bad('「%s」要填數字'%what)
    return int(v) if v==int(v) else v
class Maker(ttk.Frame):
    def __init__(s,box):
        super().__init__(box); s.raw=None; s.path=None; s.v={}
        f=ttk.Frame(s,padding=(10,8)); f.pack(fill='x'); ttk.Button(f,text='匯入 BIN…',command=s.load).pack(side='left'); s.lb=ttk.Label(f,text='請匯入原廠 V1.03 BIN，或韌體編輯器存的 BIN（會沿用馬達設定）'); s.lb.pack(side='left',padx=10)
        a=ttk.LabelFrame(s,text='鏡頭',padding=6); a.pack(fill='x',padx=10,pady=3); b=ttk.LabelFrame(s,text='離焦比例測試（AF-S）',padding=6); b.pack(fill='x',padx=10,pady=3); d=ttk.LabelFrame(s,text='出瞳距離測試（按 Fn，MF）',padding=6); d.pack(fill='x',padx=10,pady=3)
        def fld(box,r,col,key,text,dflt,after='',w=7):
            ttk.Label(box,text=text).grid(row=r,column=col,sticky='e',padx=(10,3),pady=2); v=s.v[key]=tk.StringVar(value=dflt); g=ttk.Frame(box); g.grid(row=r,column=col+1,sticky='w'); ttk.Entry(g,textvariable=v,width=w,justify='center').pack(side='left'); ttk.Label(g,text=after,foreground='#555').pack(side='left',padx=3); v.trace_add('write',lambda *_:s.hint())
        fld(a,0,0,'focal','焦距','15','mm'); fld(a,0,2,'maxf','鏡頭最大光圈 f/','4.5','（看鏡身）'); fld(a,0,4,'ratio','測試用的離焦比例','4','（f/4.5 填 4，f/2 填 2）'); fld(a,1,0,'xpd','出瞳距離','','mm（可以不填）')
        s.ff=tk.BooleanVar(value=True); ttk.Checkbutton(a,text='宣告成全片幅鏡頭（LA-EA3，A7 IV 和 A6300 都可以用）',variable=s.ff).grid(row=1,column=2,columnspan=4,sticky='w',padx=10)
        fld(b,0,0,'groups','次數','12','（6–20）'); fld(b,1,0,'near','近的移開','0.3','mm（自動變化 ±20%）'); fld(b,1,2,'lo','遠的移開','0.5','到'); fld(b,1,4,'hi','','0.9','mm'); fld(b,0,2,'cut','剔除偏差超過','25','%（0 = 不剔除）')
        s.hl=ttk.Label(b,foreground='#a04a00'); s.hl.grid(row=2,column=0,columnspan=8,sticky='w',padx=10,pady=(3,0))
        fld(d,0,0,'stops','每按一次 Fn 停在','0.6  1.4  2.2  3.0  3.8','mm（2–8 個，由小到大；0.5 以下、4 以上不準）',28)
        g=ttk.Frame(s,padding=(10,4)); g.pack(fill='x'); s.sv=ttk.Button(g,text='另存測試 BIN…',command=s.save,state='disabled'); s.sv.pack(side='left'); s.st=ttk.Label(g,text=''); s.st.pack(side='left',padx=10)
        m=ttk.LabelFrame(s,text='刷入後怎麼量',padding=4); m.pack(fill='both',expand=True,padx=10,pady=(3,10)); x=tk.Text(m,wrap='char',font='TkDefaultFont',relief='flat',padx=10,pady=6,spacing1=2,spacing3=2,background='#fbfbfb'); y=ttk.Scrollbar(m,command=x.yview); x.config(yscrollcommand=y.set); y.pack(side='right',fill='y'); x.pack(fill='both',expand=True)
        x.tag_configure('h',font=('TkDefaultFont',11,'bold'),spacing1=8); x.tag_configure('n',lmargin2=16)
        for l in STEPS.split('\n'): x.insert('end',l.strip('【】')+'\n','h' if l.startswith('【') else 'n')
        x.config(state='disabled'); s.hint()
    def hint(s):
        if not hasattr(s,'hl'): return
        try: f=float(s.v['focal'].get()); s.hl.config(text='建議主體距離：約 %.1f m。這樣鏡頭清楚的位置在行程中間，兩邊都能移開。'%t.best_distance(f) if f>0 else '')
        except ValueError: s.hl.config(text='')
    def opts(s):
        o={k:num(s.v[k].get(),n) for k,n in (('focal','焦距'),('maxf','最大光圈'),('ratio','測試用的離焦比例'),('groups','次數'),('near','近的移開'),('lo','遠的移開（小）'),('hi','遠的移開（大）'),('cut','剔除偏差'))}
        w=s.v['stops'].get().replace('、',' ').replace(',',' ').replace('，',' ').split(); o['stops']=[num(x,'停的位置') for x in w]; o['ff']=s.ff.get(); x=s.v['xpd'].get().strip(); o['xpd']=num(x,'出瞳距離') if x else None
        if o['xpd'] is not None and not 10<=o['xpd']<=273: raise t.Bad('出瞳距離要在 10–273 mm，或不填')
        t.check(o); return o
    def load(s):
        fn=filedialog.askopenfilename(title='匯入 BIN',filetypes=[('BIN','*.bin *.BIN'),('全部','*.*')])
        if fn: s.load_file(fn)
    def load_file(s,fn):
        with open(fn,'rb') as f: raw=f.read()
        if t.is_test(raw): raise t.Bad('這已經是測試 BIN。請匯入原廠 BIN，或韌體編輯器存的 BIN。')
        try: p,_=c.parse(raw)
        except Exception as e: raise t.Bad('不能用這個檔案：%s\n目前匯入的檔案沒有變。'%e)
        if p.get('foreign'): raise t.Bad('這個 BIN 的程式和原廠 V1.03 不同（檔案損壞，或被別的工具改過），不能用。\n目前匯入的檔案沒有變。')
        s.raw,s.path=raw,fn; s.lb.config(text='%s（%s）'%(os.path.basename(fn),'原廠 V1.03' if p['ver']==0 else '韌體編輯器版本 %d'%p['ver'])); s.sv.config(state='normal'); s.st.config(text='')
    def save(s):
        o=s.opts(); fn=filedialog.asksaveasfilename(title='另存測試 BIN',defaultextension='.bin',initialfile='PRONTO_TEST_%dmm_r%d.bin'%(o['focal'],o['ratio']),filetypes=[('BIN','*.bin')])
        if fn: s.save_to(fn,o)
    def save_to(s,fn,o):
        if os.path.normcase(os.path.abspath(fn))==os.path.normcase(os.path.abspath(s.path)): raise t.Bad('不能蓋掉匯入的檔案，請換一個檔名。')
        try: b=t.make(s.raw,o)
        except ImportError: raise t.Bad('做測試 BIN 需要 keystone-engine。請在命令列執行：\npip install keystone-engine\n其他分頁不受影響。')
        try:
            with open(fn,'wb') as f: f.write(b)
            for k in range(5):
                try:
                    with open(fn,'rb') as f: ok=f.read()==b
                    break
                except OSError: ok=False; time.sleep(.2)
        except OSError as e: raise t.Bad('存檔失敗：%s'%(e.strerror or e))
        if not ok: raise t.Bad('存檔後讀回的內容不同，請換一個位置再存一次。')
        s.st.config(text='已存 %s（%d bytes，讀回比對正確）'%(os.path.basename(fn),len(b)))
