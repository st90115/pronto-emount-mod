"""Window for measure_core.py: exit pupil distance from photos, defocus ratio from focus moves.  MIT licence."""
import json,math,os,queue,threading,tkinter as tk
from tkinter import ttk,filedialog,messagebox
import measure_core as c, testbin_core
from measure_steps import KINDS,ADAPT,PRE,steps
from testbin_tab import Maker
VER='3.1.2'
HELP='''■ 這個程式做什麼
• 出瞳距離：比較鏡頭「伸出不同長度」時拍的照片，看畫面放大多少，算出出瞳到感光元件的距離。
• 離焦比例：比較相機「第一次要求的距離」和「到清楚位置的距離」，算出該填多少。
• 製作測試 BIN：匯入原廠 BIN，另外存成只用來量測的測試 BIN（最右邊的分頁）。
• 不連接相機或轉接環，也不會改到你匯入的 BIN 和照片。算出來的數字請自己填到韌體編輯器。

■ 怎麼量
每一種量測、每一種轉接環的步驟，都在「量測步驟」分頁。
什麼數值都還沒有時，看「量測步驟」的「從零開始」：先準備哪些值、照什麼順序量。

■ 出瞳距離：怎麼算
1. 按「加入照片」。EXIF 焦距裡有伸出量時會自動填；沒有時欄位是空的，在「伸出量」上按兩下自己填，或用「平均分配」。
   平均分配是照表格由上往下、從小填到大。先拍最遠端的，要勾「順序相反」。用 Fn 拍的最近端是 0，不是 0.35。
2. 按「比對照片並計算」。每張約 5–10 秒。伸出最少的那張當基準。伸出量和放大率的順序相反時，會指出哪一張可能填錯。
3. 之後改伸出量、主體距離等數值，結果會立刻更新，不用重新比對。
• 沒有照片檔、或想自己量：按「新增手動列」，填「伸出量」和同樣兩個點在每張照片的「量測長度」（px）。也可以直接填「放大率」。手動列算出來的是那兩個點所在位置的出瞳距離，沒有中央到邊緣的結果。兩個點選左右各一個、離中心約 10 mm 的（全片幅在半寬的 56% 處，APS-C 在 85% 處），結果就接近整體平均。
• 照片的放大率也可以改成自己量的值，那一張就不再用於中央到邊緣的計算。清空就恢復自動。

■ 出瞳距離：各欄位
• 主體距離：填錯時，出瞳會差「出瞳 ×（1 ÷ 填的距離 − 1 ÷ 真正的距離）」。出瞳 38 mm、真正 10 m 時，填 20 m 或 0 都差不到 0.5%；真正 2 m 填成 3 m 差 0.7%。填 0 = 很遠，不修正。
  畫面裡有近有遠時，近的和遠的放大不一樣，所以要選差不多遠的景物，越遠越好。
• 感光元件寬度：決定「離中心幾 mm」，填錯時中央到邊緣的位置和整體平均都會錯。A6300 和 A7 IV 會自動填。A7 IV 用 APS-C 裁切拍的，要改成 23.5。
• 伸出量修正：轉接環說走 1 mm、實際走多少，以 % 表示。不知道就填 100。填 103 表示實際多走 3%。
• 無限遠位置：鏡頭縮到底之後，再伸出多少才對焦到無限遠。PRONTO 約 0.3–0.4 mm。結果會加上這個值，變成對焦在無限遠時的出瞳距離；填 0 = 不加，差別不到 1%。
• 用所有照片推算基準的位置：放大的程度和伸出量成正比，所以每張照片都應該在同一條直線上。每個伸出量的讀數都有誤差，基準那張也一樣；4 張以上、伸出量相差夠大時，用整條直線決定基準的位置，比只相信基準那一個讀數準。離直線超過 0.12 mm 的照片會標出來，不算進去。
  基準的讀數在 0.5 mm 以下時不採用，因為 PRONTO 的位置感測器在縮到底附近幾乎沒有變化，會讀成 0–0.2 mm，實際可能再少 0.2–0.3 mm。
• 整體平均：離中心 14.2 mm 以內、依面積的平均。不管用幾張照片、全片幅還是 APS-C，都是同一個定義，可以直接比較。單張出瞳也是。
• 伸出量誤差：只用來估計結果的 ± 範圍。
• EXIF 換算：焦距數字 = 起始值 + 伸出量 × 每 mm 的數字。預設 3000 和 100，所以 3220 mm = 伸出 2.20 mm。

■ 出瞳距離：APS-C 和全片幅最多可以算幾個 byte
• APS-C：6 bytes（5 個位置，到離中心 14.2 mm）。照片量得到 11.36 mm；14.2 mm 剛好在角落，是推估。
• 全片幅：9 bytes（8 個位置，到離中心 21.3 mm）。照片量得到 17.04 mm；19.88 和 21.3 mm 是推估，約差 5%。
• 所以全片幅的前 6 個 byte 全部是照片量到的，APS-C 的前 2 個 byte 用的是推估值。有全片幅相機就用全片幅拍。
• 實際量得到哪裡會隨照片的細節改變，結果裡沒有標 * 的才是量到的。用 A7 IV 的 APS-C 裁切拍，和 APS-C 相同。

■ 出瞳距離：結果
• 中央到邊緣的結果，標 * 的位置超出照片可以比對的範圍，是照曲線往外延伸的推估值。全片幅量得到 17.04 mm，19.88 和 21.3 mm（角落）是推估。APS-C 量得到 11.36 mm，14.2 mm 是推估。
• 算出來不在 15–200 mm 時，多半是伸出量填錯，會改成提示，不顯示成結果，也不能複製。
• 「填入值」預設用整體平均，也就是韌體編輯器「出瞳距離」要填的值。選別的位置時，平的 slot B 會跟著變。
• 大字後面的 ± 只包括伸出量誤差和各張的差異。
• slot B 第一行是平的（整個畫面同一值），第二行是中央到邊緣的曲線。邊緣和中央差不到 10% 時用平的就好。曲線有沒有幫助還沒有實機比較過。
• slot B 的 6 個 byte 有 5 個位置：前 2 個 byte 是離中心 14.2 mm 的值，後 4 個是往中央 11.36、8.52、5.68、2.84 mm 每一段的差。
• 9 bytes 的寫法只有 117 bytes 的 0x05 才有：第 1–6 個在 pl[38..43]，第 7–9 個在 pl[99..101]，是往角落延伸的 21.3、19.88、17.04 mm（最外面的在前）。105 bytes 時，機身把 14.2 mm 以外都當成 14.2 mm 的值。
  韌體編輯器版本 58 起，在 slot 表下面選「117 bytes」，就可以把 9 個 byte 整組貼到「0x05 slot B」。
• 相鄰兩個位置差太多、一個 byte 放不下時，會自動改用低一級的精度，第 1 個 byte 會從 2 開頭變成 1 開頭。

■ 量無限遠位置、量最遠端伸出量
原理和量出瞳距離相同，反過來算：已經知道出瞳距離時，由放大率反推鏡頭伸出多少。
第 1 張縮到底時，伸出量 =（放大率 − 1）× 出瞳距離，再修正景物距離。放大率也是離中心 14.2 mm 以內的平均，和「整體平均」同一個定義，所以要用整體平均來算。這裡只用照片算，沒有用到轉接環的位置感測器，所以感測器在縮到底附近不準也沒有影響。
第 1 張不是縮到底時，把它的伸出量填進去，程式會一起算。
出瞳距離要先知道，所以量到的長度會跟著它的誤差走：出瞳差 1%，長度也差 1%。最遠端最好用卡尺量，這個方法拿來核對。量無限遠時，還會扣掉因為景物不是真的無限遠而多伸出的部分。

■ 離焦比例：光圈怎麼設
• 鏡頭上的光圈環：開到最大，例如 f/4.5。這是鏡頭實際的光圈，量到的值由它決定。
• 相機轉盤的光圈：轉到和鏡頭同一個數字。轉接環不能控制鏡頭的光圈，所以轉盤只是告訴相機一個數字，不會改變進光的大小。兩個轉到一樣，是為了不讓它干擾。
• 只改轉盤、鏡頭光圈環不動，等於光圈沒有改。

■ 離焦比例：為什麼會隨實際光圈變大
• 相位對焦是比較穿過鏡頭左半邊和右半邊的光。沒對到焦時，兩邊的影像會錯開；錯開多少 = 0.42 × 離焦幾 mm ÷ 光圈值。這是幾何光學，和焦距、出瞳距離都無關，所有鏡頭都一樣。
• 所以同樣離焦 1 mm，f/8 錯開的量只有 f/4 的一半。反過來，錯開同樣的量，f/8 要走 2 倍的距離。
• 相機要求移動時用的單位接近「錯開的量」，不是 mm。離焦比例就是一個單位要走幾格，所以大約和光圈值成正比。用這種單位是 Sony 的設計；原生鏡頭回報的值也是收光圈就變大。
• 還沒量之前，可以先照最大光圈填。PRONTO 位置單位 1:1 時是「光圈值 × 1.24」，有小數就往下取，超過 2/3 才進位：f/4.5 填 5，f/2.8 填 3，f/2 填 2。不勾 1:1 時是「光圈值 × 5」：f/4.5 填 22，f/2 填 10。根據是 VM 15mm f/4.5 在 A6300 和 A7 IV 都量到一個單位 0.056 mm，也就是光圈值 × 0.0124 mm，別的光圈還沒有量過。
• 原生模式勾「新對焦程序」時，填的是「離焦單位 mm」（韌體編輯器版本 58 起）。建議先用 0.04（焦距 35–74 mm 的鏡頭用預設的 0.03），量測值只當上限參考。實機試過：填太大時 AF-S 沒什麼差別，但畫面邊緣的 AF-C 會前後多來回幾次。
  還沒量之前，上限可以用「光圈值 × 0.0124」估計：f/4.5 是 0.055。f/2.8 是 0.035、f/2 是 0.025，都比 0.04 小，這時從上限以下開始試。
• 只是大約：很大的光圈（f/2 以上）時，對焦像素用不到整個光圈，不一定照這個比例。
• 韌體只能填一個值，要填最大光圈量到的。收光圈時這個值偏小，只是多走幾次、比較慢；填收光圈量到的，開大光圈時會走過頭，停不下來。

■ 離焦比例：兩張照片
• 測試 BIN 已經把每一組算好，寫在照片的焦距：2045 = 近的 4.5，2553 = 遠的 5.3（減掉 2500 再除以 10）。
• 拍兩張一起加進來就有結果，不用填每一組。只有沒有測試 BIN、或結果奇怪想看細節時，才用「每一組的資料」。
• 要用「製作測試 BIN」分頁做的 BIN，或以前單獨的產生器 1.5 做的。之前的 BIN 用「對焦停下的位置」計算，而對焦在差一點點時就會停，所以結果會偏向測試時填的比例：真正是 6、測試填 4 時，會量成 5 左右。
• 近的和遠的差不到 30% 時取平均，比只看一個準：模擬中近的每次會差約 6%，遠的約 2%。遠的大很多時，是畫面太模糊、相機要求得比較少，以近的為準。
• 整數寧可填小一點：太小只會多修正一兩次，太大可能來回不停。所以小數超過 2/3 才進位。

■ 離焦比例：每一組的資料
• 條件：宣告成轉接環、相位對焦、AF-S、主體在畫面中央、相機固定，光圈照上面設。
• 每一組 = 一次半按對焦：「要求的距離」是相機第一次要求移動的距離，「到清楚位置的距離」是從開始的位置到真正清楚的位置。清楚的位置 = 從兩邊對焦各自停下的位置，取中間。直接用這一次停下的位置，結果會偏向測試時的比例，最多可能差 25%。用格或 mm 都可以，同一組的兩個數字要用同一種單位。往回走的填負數，兩個都要是負的。
• 該填的比例 = 測試時的比例 × 到清楚位置的距離總和 ÷ 要求距離總和。
• 第一次要求的距離，相機和正式版韌體都不會顯示，要由 PRONTO 的測試 BIN 或 EA9 的除錯記錄提供。
• 「從照片讀入」：讀 EXIF 焦距。預設 4000 + 要求距離 × 100、5000 + 到清楚位置的距離 × 100（mm），每組依拍攝順序兩張：先 4 開頭，再 5 開頭。1 開頭是測試的進度，2 開頭是測試 BIN 自己算的結果，都可以一起選。
• 「貼上」：從 Excel 或記事本複製兩欄數字貼進來。
• 剔除偏差：某一組和中位數差超過這個 % 就不算（至少 4 組才會剔除）。填 0 = 都不剔除。

■ 離焦比例：一格的大小怎麼換算
• 一格 = 相機叫鏡頭移動時的最小單位。0.01 mm 是用規格算的（5 mm ÷ 500 格），是推測值，每支轉接環可能不同。
• 可以用測試 BIN 的第 1 個和最後 1 個位置換算出你這支的值：
  1. 刷測試 BIN，短按 Fn 停在第 1 個位置，等 2 秒，拍一張。照片的焦距例如 3061。
  2. 用游標卡尺量相機機身正面到鏡頭前緣，量 3 次取平均，例如 40.00 mm。不要推到鏡頭。
  3. 一直短按 Fn 到最後 1 個位置，等 2 秒，拍一張，例如 3379。再量同一個地方，例如 43.15 mm。
  4. 走了幾格 = 兩個焦距相減 = 3379 − 3061 = 318 格。
  5. 實際走幾 mm = 43.15 − 40.00 = 3.15 mm。
  6. 一格 = 3.15 ÷ 318 = 0.0099 mm。這是勾「位置單位 1:1」的值；不勾時再除以 4，是 0.0025 mm。
• 量到的值只能填一個地方，不要填兩次：
  填「一格的大小」0.0099，「伸出量修正」留 100；或「一格的大小」留 0.01，「伸出量修正」填 0.0099 ÷ 0.01 = 99%。
• 建議填「伸出量修正」，因為「出瞳距離」分頁也要用同一個 %（那邊的欄位要另外填）。
• 卡尺差 0.05 mm，一格約差 1.6%，所以要多量幾次。
• 同一支轉接環「填多少」不受一格的大小影響，因為比例是用格數算的。只有 mm 值，和換到別的轉接環時才會變。

■ 離焦比例：換到別的轉接環
• mm 值可以通用，要填的數字 = mm 值 ÷ 那支轉接環一格的大小。出瞳距離不用換算。
• 換鏡頭或換相機時，建議重測。

■ EXIF 的數字
• 要讀「焦距」，不是「35mm 等效焦距」。程式讀的就是「焦距」。
• 3000、4000、5000 是 PRONTO 測試 BIN（在「製作測試 BIN」分頁做）的格式。正式版韌體不會寫這些數字，要手動填。
'''
def num(t,what,lo=None,hi=None,empty=None):
    t=str(t).strip().replace('，','.').replace('−','-')
    if not t:
        if empty is not None: return empty
        raise c.Bad('「%s」沒有填'%what)
    try: v=float(t)
    except ValueError: raise c.Bad('「%s」不是數字：%s'%(what,t))
    if not math.isfinite(v) or (lo is not None and v<lo) or (hi is not None and v>hi): raise c.Bad('「%s」要在 %g–%g'%(what,lo if lo is not None else -1e9,hi if hi is not None else 1e9))
    return v
def g(v,n=2): return ('%.*f'%(n,v)).rstrip('0').rstrip('.') if n else '%d'%round(v)

class Table(ttk.Treeview):
    """tree view with cells that can be edited: double click, Enter = next row, Tab = next cell.  First column = check mark"""
    def __init__(s,box,cols,edit,on_edit,on_check,height):
        super().__init__(box,columns=[k for k,_,_,_ in cols],show='headings',height=height,selectmode='extended'); s.edit=edit; s.on_edit=on_edit; s.on_check=on_check; s.box=None; s.keys=[k for k,_,_,_ in cols]
        for k,t,w,a in cols: s.heading(k,text=t); s.column(k,width=w,minwidth=36,anchor=a,stretch=k in('name','state'))
        s.tag_configure('ref',background='#e8f0fb'); s.tag_configure('off',foreground='#8a8a8a'); s.tag_configure('warn',background='#fdeccf')
        s.bind('<Button-1>',s._click); s.bind('<Double-1>',s._dbl); s.bind('<Return>',lambda e:s.focus() and s.open(s.focus(),s.edit[0]))
    def _click(s,e):
        s.close(True); i,k=s.identify_row(e.y),s.identify_column(e.x)
        if i and k=='#1': s.on_check(i); return 'break'
    def _dbl(s,e):
        i,k=s.identify_row(e.y),s.identify_column(e.x)
        if i and k: 
            k=s.keys[int(k[1:])-1]
            if k in s.edit: s.open(i,k)
        return 'break'
    def open(s,i,k):
        s.close(True)
        if not s.exists(i): return
        s.see(i); s.update_idletasks(); b=s.bbox(i,k)
        if not b: return
        s.at=(i,k); s.box=x=tk.Entry(s,justify='center',relief='solid',bd=1); x.insert(0,s.set(i,k).strip('*')); x.select_range(0,'end'); x.place(x=b[0],y=b[1],width=b[2],height=b[3]); x.focus_set()
        x.bind('<Escape>',lambda e:s.close(False)); x.bind('<FocusOut>',lambda e:s.close(True)); x.bind('<Return>',lambda e:s.step(0,1)); x.bind('<Down>',lambda e:s.step(0,1)); x.bind('<Up>',lambda e:s.step(0,-1)); x.bind('<Tab>',lambda e:s.step(1,0))
    def step(s,dx,dy):
        i,k=s.at; s.close(True); r=list(s.get_children()); n=r.index(i) if i in r else 0; m=s.edit.index(k)+dx; n+=dy+m//len(s.edit); m%=len(s.edit)
        if 0<=n<len(r): s.open(r[n],s.edit[m])
        return 'break'
    def close(s,keep):
        x,s.box=s.box,None
        if x is None: return
        v=x.get(); x.destroy()
        if keep and s.exists(s.at[0]): s.on_edit(*s.at,v)

class App(tk.Tk):
    def report_callback_exception(s,e,v,tb): messagebox.showerror('這個動作沒有完成','%s：%s'%(e.__name__,v))
    def __init__(s):
        super().__init__(); s.title('出瞳距離、離焦比例量測　%s'%VER); s.geometry('1060x760'); s.minsize(860,600); s.v={}; s.todo=None; s.job=None; s.q=queue.Queue(); s.out={}; s.whole=None; s.rev_win=None; s.mm=False
        top=ttk.Frame(s,padding=(8,6,8,2)); top.pack(fill='x')
        for t,f in (('儲存資料…',s.save),('讀取資料…',s.load)): ttk.Button(top,text=t,command=f).pack(side='left',padx=3)
        ttk.Label(top,text='所有數值都可以改，改了會立刻重算。表格的格子按兩下就能填。').pack(side='left',padx=10)
        s.nb=ttk.Notebook(s); s.nb.pack(fill='both',expand=True,padx=8,pady=(2,8)); a,b,w,h,z=[ttk.Frame(s.nb,padding=8) for _ in range(5)]; s.tab=w
        for f,t in ((a,'　出瞳距離　'),(b,'　離焦比例　'),(w,'　量測步驟　'),(h,'　說明　'),(z,'　製作測試 BIN　')): s.nb.add(f,text=t)
        s.mk=Maker(z); s.mk.pack(fill='both',expand=True)
        s.unbind_class('TCombobox','<MouseWheel>'); s.pup(a); s.dfc(b); s.how(w)
        t=tk.Text(h,wrap='char',font='TkDefaultFont',padx=10,pady=8,relief='flat',spacing1=2,spacing3=2); y=ttk.Scrollbar(h,command=t.yview); t.config(yscrollcommand=y.set); y.pack(side='right',fill='y'); t.pack(fill='both',expand=True); t.insert('1.0',HELP); t.config(state='disabled')
        s.recalc(); s.protocol('WM_DELETE_WINDOW',s.destroy)
    def how(s,w):
        """the steps of each measurement, for each adapter"""
        f=ttk.Frame(w); f.pack(fill='x',pady=(0,6)); s.hk=tk.IntVar(value=5); s.ha=tk.IntVar(value=0)
        for r,(t,v,L) in enumerate((('要量什麼',s.hk,KINDS),('轉接環',s.ha,ADAPT))):
            ttk.Label(f,text=t).grid(row=r,column=0,sticky='e',padx=(4,8),pady=2)
            for j,(n,x) in enumerate([(5,L[5])]+list(enumerate(L[:5])) if r==0 else enumerate(L)): tk.Radiobutton(f,text=x,variable=v,value=n,command=s.showsteps,indicatoron=False,padx=10,pady=4,selectcolor='#ffd58a').grid(row=r,column=j+1,sticky='ew',padx=1,pady=1)
        s.hb=ttk.Button(f,command=s.preset); s.hb.grid(row=1,column=4,columnspan=2,sticky='w',padx=8)
        m=ttk.Frame(w); m.pack(fill='both',expand=True); s.ht=t=tk.Text(m,wrap='char',font='TkDefaultFont',padx=14,pady=8,relief='solid',bd=1,spacing1=3,spacing3=3,background='#fbfbfb'); y=ttk.Scrollbar(m,command=t.yview); t.config(yscrollcommand=y.set); y.pack(side='right',fill='y'); t.pack(fill='both',expand=True)
        t.tag_configure('h',font=('TkDefaultFont',11,'bold'),spacing1=10); t.tag_configure('n',lmargin1=12,lmargin2=30); s.showsteps()
    def showsteps(s):
        k,a=s.hk.get(),s.ha.get(); t=s.ht; t.config(state='normal'); t.delete('1.0','end')
        for l in steps(k,a).rstrip().split('\n'): t.insert('end',l.strip('【】')+'\n' if l.startswith('【') else l+'\n','h' if l.startswith('【') else 'n')
        t.config(state='disabled'); t.yview_moveto(0); p=PRE[a]; ok=p and k in(0,1)
        if ok: s.hb.config(text='填入推測的伸出量 %g–%g、無限遠 %g'%p); s.hb.grid()
        else: s.hb.grid_remove()
    def preset(s):
        for k,x in zip(('e0','e1','inf'),PRE[s.ha.get()]): s.v[k].set('%g'%x)
        s.nb.select(0); s.stat.config(text='已填入推測值，每支可能不同，最好用卡尺量。加入照片後按「平均分配」。')
    def goto(s,k): s.hk.set(k); s.showsteps(); s.nb.select(s.tab); s.lift()
    def field(s,box,r,col,key,text,dflt,w=8,after=''):
        ttk.Label(box,text=text).grid(row=r,column=col,sticky='e',padx=(10,3),pady=2); v=s.v[key]=tk.StringVar(value=dflt); f=ttk.Frame(box); f.grid(row=r,column=col+1,sticky='w'); ttk.Entry(f,textvariable=v,width=w,justify='center').pack(side='left')
        if after: ttk.Label(f,text=after,foreground='#555').pack(side='left',padx=3)
        v.trace_add('write',lambda *_:s.later())
    def later(s):
        if s.todo: s.after_cancel(s.todo)
        s.todo=s.after(150,s.recalc)
    def recalc(s):
        s.todo=None; s.pcalc(); s.dcalc()
    def get(s,key,what,lo=None,hi=None): return num(s.v[key].get(),what,lo,hi)
    def outbox(s,box,h):
        t=tk.Text(box,height=h,wrap='word',relief='solid',bd=1,padx=8,pady=6,spacing1=1,background='#fbfbfb',font='TkDefaultFont'); t.tag_configure('tab',tabs=sum((('%d'%x,'center') for x in range(130,860,82)),())); t.tag_configure('big',font=('TkDefaultFont',15,'bold'),spacing3=4); t.tag_configure('b',font=('TkDefaultFont',10,'bold')); t.tag_configure('warn',foreground='#a04a00'); t.tag_configure('m',font=('Consolas' if s.tk.call('tk','windowingsystem')=='win32' else 'TkFixedFont',11)); return t
    def show(s,t,parts):
        t.config(state='normal'); t.delete('1.0','end')
        for p in parts: t.insert('end',p[0],p[1] if len(p)>1 else ())
        t.config(state='disabled')
        if t is s.__dict__.get('po'):          # as high as the result needs, so that no line is cut off; the table gives way
            t.update_idletasks(); n=t.count('1.0','end-1c','displaylines'); n=(n[0] if isinstance(n,tuple) else n) or 0; t.config(height=max(8,min(20,n+3)))
    def copy(s,key):
        if s.out.get(key): s.clipboard_clear(); s.clipboard_append(s.out[key]); s.stat.config(text='已複製：'+s.out[key].split('\n')[0])
        else: s.stat.config(text='還沒有可以複製的結果')

    # ------------------------------------------------------------ exit pupil
    def pup(s,a):
        f=ttk.LabelFrame(a,text='影響計算的數值',padding=4); f.pack(fill='x')
        s.field(f,0,0,'D','主體距離','10',after='m（0 = 很遠）'); s.field(f,0,2,'sens','感光元件寬度','23.5',after='mm'); s.field(f,0,4,'trav','伸出量修正','100',after='%')
        s.field(f,1,0,'inf','無限遠位置','0',after='mm（PRONTO 推測 0.35）'); s.field(f,1,2,'perr','伸出量誤差','2',after='%'); s.field(f,1,4,'base','EXIF 起始值','3000'); s.field(f,1,6,'per','每 mm','100')
        s.cam=ttk.Combobox(f,state='readonly',width=20,values=['A6300／APS-C（23.5）','A7 IV／全片幅（35.9）']); s.cam.grid(row=0,column=6,columnspan=3,padx=10,sticky='w'); s.cam.bind('<<ComboboxSelected>>',lambda e:s.v['sens'].set(('23.5','35.9')[s.cam.current()])); s.cam.set('選相機填寬度')
        ttk.Button(f,text='量無限遠／伸出量…',command=lambda:Reverse(s)).grid(row=1,column=8,padx=4)
        s.free=tk.BooleanVar(value=True); ttk.Checkbutton(f,text='用所有照片一起推算基準（伸出最少的那張）的位置（4 張以上才有作用）',variable=s.free,command=s.recalc).grid(row=2,column=0,columnspan=9,sticky='w',padx=10)
        b=ttk.Frame(a); b.pack(fill='x',pady=(6,3)); s.busy=[]
        def bt(t,fn,side='left'): x=ttk.Button(b,text=t,command=fn); x.pack(side=side,padx=2); s.busy.append(x); return x
        bt('加入照片…',s.addp); s.v['addn']=tk.StringVar(value='1'); bt('新增手動列',s.addm); ttk.Spinbox(b,from_=1,to=50,width=4,textvariable=s.v['addn'],justify='center').pack(side='left'); ttk.Label(b,text='列').pack(side='left',padx=(2,8)); bt('刪除選取',s.delp); bt('清空',lambda:s.delp(True))
        ttk.Label(b,text='伸出量從').pack(side='left',padx=(14,2)); s.v['e0']=tk.StringVar(value='0'); s.v['e1']=tk.StringVar(value='4.4')
        ttk.Entry(b,textvariable=s.v['e0'],width=5,justify='center').pack(side='left'); ttk.Label(b,text='到').pack(side='left',padx=2); ttk.Entry(b,textvariable=s.v['e1'],width=5,justify='center').pack(side='left'); ttk.Label(b,text='mm').pack(side='left',padx=2); bt('平均分配',s.spread); s.v['rev']=tk.BooleanVar(value=False); x=ttk.Checkbutton(b,text='順序相反（先拍最遠端）',variable=s.v['rev']); x.pack(side='left',padx=(6,0)); s.busy.append(x)
        m=ttk.Frame(a); m.pack(fill='both',expand=True)
        s.pt=Table(m,(('use','使用',46,'center'),('name','照片',200,'w'),('fl','EXIF 焦距',80,'center'),('e','伸出量 mm',86,'center'),('L','量測長度 px',94,'center'),('r','放大率',84,'center'),('p','單張出瞳 mm',94,'center'),('state','狀態',240,'w')),['e','L','r'],s.pedit,s.pcheck,8)
        y=ttk.Scrollbar(m,command=s.pt.yview); s.pt.config(yscrollcommand=y.set); y.pack(side='right',fill='y'); s.pt.pack(fill='both',expand=True); s.rows={}
        l=ttk.Frame(a); l.pack(fill='x',pady=(3,3)); s.bar=ttk.Progressbar(l,length=160); s.stat=ttk.Label(l,text='加入照片，或新增手動列。'); s.stat.pack(side='left'); s.go=ttk.Button(l,text='比對照片並計算',command=s.start); s.go.pack(side='right',padx=2); s.busy.append(s.go); ttk.Button(l,text='看步驟',command=lambda:s.goto(0)).pack(side='right',padx=2)
        k=ttk.Frame(a); k.pack(fill='x'); ttk.Label(k,text='填入值用：').pack(side='left'); s.pick=ttk.Combobox(k,state='readonly',width=30,values=['量得到的最外圈','整體平均（建議）']+['離中心 %g mm'%h for h in c.HEIGHTS]); s.pick.current(1); s.pick.pack(side='left'); s.pick.bind('<<ComboboxSelected>>',lambda e:s.recalc())
        for t,q in (('複製出瞳距離','P'),('複製 slot B（平的）','flat'),('複製 slot B（曲線）','curve'),('複製 slot B（9 bytes）','outer')): ttk.Button(k,text=t,command=lambda q=q:s.copy(q)).pack(side='left',padx=(8,0))
        s.po=s.outbox(a,11)
        for w in (m,l,k): w.pack_forget()
        s.po.pack(side='bottom',fill='x',pady=(4,0)); k.pack(side='bottom',fill='x'); l.pack(side='bottom',fill='x',pady=(3,3)); m.pack(fill='both',expand=True)          # the table last: it is the one that shrinks
    def prow(s,**k):
        q=dict(use=True,path=None,name='手動',fl=None,e='',L='',r='',im=None,m=None,mref=None,msg='',auto=False); q.update(k); i=s.pt.insert('','end',values=['']*8); s.rows[i]=q; return i
    def addp(s):
        fs=filedialog.askopenfilenames(title='選擇照片（可以一次選多張）',filetypes=[('JPG','*.jpg *.jpeg *.JPG *.JPEG'),('全部','*.*')])
        if fs: s.addfiles(fs)
    def addfiles(s,fs):
        new=[]; bad=[]; have={q['path'] for q in s.rows.values()}
        for fn in fs:
            fn=os.path.abspath(fn)
            if fn in have: continue
            try: x=c.exif(c.read_file(fn)); new.append((x.get('time',''),os.path.basename(fn),fn,x))
            except OSError as e: bad.append('%s：%s'%(os.path.basename(fn),e.strerror or e))
        for _,n,fn,x in sorted(new,key=lambda t:t[:3]):
            s.prow(path=fn,name=n,fl=x.get('focal'),auto=True)
        w={c.SENSORS[x['model']] for *_,x in new if x.get('model') in c.SENSORS}
        if len(w)==1: s.v['sens'].set('%g'%w.pop())
        s.recalc(); s.stat.config(text='加入 %d 張。'%len(new)+('沒有伸出量的，請在表格填，或用「平均分配」。' if any(not s.rowe(q) for q in s.rows.values() if q['path']) else '按「比對照片並計算」。'))
        if bad: messagebox.showwarning('有照片讀不到','\n'.join(bad[:10]))
    def addm(s):
        for _ in range(int(num(s.v['addn'].get(),'列數',1,50))):
            have={q['name'] for q in s.rows.values()}; s.prow(name=next('手動 %d'%k for k in range(1,9999) if '手動 %d'%k not in have))
        s.recalc(); s.stat.config(text='在格子按兩下，填伸出量和量測長度（或放大率）。')
    def delp(s,all_=False):
        for i in (s.pt.get_children() if all_ else s.pt.selection()): s.pt.delete(i); del s.rows[i]
        s.recalc(); s.stat.config(text='')
    def spread(s):
        a,b=num(s.v['e0'].get(),'伸出量起點',0,50),num(s.v['e1'].get(),'伸出量終點',0,50); u=[q for q in s.rows.values() if q['use']]
        if len(u)<2: raise c.Bad('至少要有兩列')
        if s.v['rev'].get(): u=u[::-1]
        for n,q in enumerate(u): q['e']=g(a+(b-a)*n/(len(u)-1),3); q['auto']=False
        s.recalc()
    def pcheck(s,i): s.rows[i]['use']^=True; s.recalc()
    def pedit(s,i,k,t):
        q=s.rows[i]; t=t.strip()
        if k=='e':
            if t!=s.rowe(q): q['auto']=False; q['e']=t
            if not t and q['path']: q['auto']=True
        elif k=='r' and not q['r'] and t==s.pt.set(i,'r'): return          # opened and closed, still the automatic value
        else: q[k]=t
        s.recalc()
    def rowe(s,q):
        """extension of a row as text: typed, or from the focal length"""
        if not q['auto']: return q['e']
        try: v=c.decode(q['fl'],s.get('base','EXIF 起始值'),s.get('per','每 mm',1e-6))
        except c.Bad: return ''
        return '' if v is None else g(v,3)
    def e_of(s,q): return num(s.rowe(q),'伸出量',0,50)
    def pcalc(s):
        rows=s.rows; s.out.update(P=None,flat=None,curve=None,outer=None); warn=[]; res=None; use=[]; ref=None; state={}; rr={}; odd=set()
        for i,q in rows.items():
            state[i]=q['msg']
            if not q['use']: state[i]='不使用'; continue
            try: q['ev']=s.e_of(q); use.append(i)
            except c.Bad as e: state[i]='請填伸出量' if not s.rowe(q) else str(e)
        if use:
            lk=[q['mref'] for i,q in rows.items() if i in use and q['m'] and q['mref'] in use]          # the photo the comparison was made with stays the reference
            ref=lk[0] if lk else min([i for i in use if rows[i]['path']] or use,key=lambda i:rows[i]['ev']); data=[]
            try: sens=s.get('sens','感光元件寬度',5,60)
            except c.Bad: sens=23.5
            for i in use:
                q=rows[i]; d=dict(i=i,e=q['ev'],r=1.0,ref=i==ref,pts=None,size=None)
                if i!=ref:
                    try:
                        if q['r']: d['r']=num(q['r'],'放大率',.5,2)
                        elif q['L']:
                            if not rows[ref]['L']: raise c.Bad('基準那一列也要填量測長度')
                            d['r']=num(q['L'],'量測長度',1)/num(rows[ref]['L'],'基準的量測長度',1)
                        elif q['m'] and q['mref']==ref: d.update(r=c.enlargement(q['m']['pts'],q['m']['size'],sens),pts=q['m']['pts'],size=q['m']['size']); state[i]=q['msg']
                        elif q['path']: state[i]='基準改了，請再按「比對」' if q['m'] else q['msg'] or '還沒比對'; continue
                        else: raise c.Bad('請填量測長度或放大率')
                    except c.Bad as e: state[i]=str(e); continue
                    rr[i]=d['r']
                else: state[i]='基準'
                data.append(d)
            if len(data)>1:
                rev,odd=c.order(data); odd={d['i'] for d in odd}; names='、'.join(rows[i]['name'] for i in odd if i in rows)
                if rev: warn.append('伸出量的順序和照片相反：伸出較多的照片，畫面應該放大較多，但現在是相反的。\n先拍最遠端的話，勾「順序相反」再按「平均分配」；或在「伸出量」的格子按兩下自己改。')
                elif odd: warn.append('伸出量可能填錯：%s。伸出較多的照片，畫面應該放大較多；放大率不同的照片，伸出量也應該不同。'%names)
                for i in odd: state[i]='伸出量可能填反了' if rev else '伸出量可能填錯'
                try:
                    if odd: raise c.Bad('')
                    D=s.get('D','主體距離',0)*1000; k=dict(D=D,travel=s.get('trav','伸出量修正')/100,inf=s.get('inf','無限遠位置',-5,5),sensor=s.get('sens','感光元件寬度',5,60),err=s.get('perr','伸出量誤差',0,50)); res=c.pupil(data,free=s.free.get(),heights=(c.OUTER if k['sensor']>30 else ())+c.HEIGHTS,**k); s.whole=res['P']; sus=res['sus']
                    for d,e in sus: odd.add(d['i']); state[d['i']]='伸出量可能不對，推算約 %.2f'%e
                    if sus: warn.append('伸出量可能不對：'+'、'.join('%s 寫 %s，照其他照片推算約 %.2f'%(rows[d['i']]['name'],g(d['e'],2),e) for d,e in sus)+'，沒有算進去。\n請在「伸出量」按兩下改正、取消勾選，或重拍。')
                    for d in data:
                        i=d['i']; p=res['each'].get(id(d)); rows[i]['p']=p
                        if d['pts'] is not None: rr[i]=res['ratio'][id(d)]
                        if id(d) in res['bad']: state[i]='伸出量和放大率不合理'; warn.append('有照片的伸出量和放大率不合理：伸出較多的應該放大較多。這一列沒有算進去。')
                except c.Bad as e: warn=[str(e)] if str(e) else warn; res=None
        for i,q in rows.items():
            p=res and next((res['each'].get(id(d)) for d in data if d['i']==i),None); far=p and abs(p-res['P'])>.05*res['P'] and len(res['each'])>1
            if far and i not in odd: state[i]='和整體差 %+.0f%%，檢查伸出量'%(100*(p/res['P']-1)) if not state[i] or state[i].startswith('可以') else state[i]
            s.pt.item(i,values=('☑' if q['use'] else '☐',q['name'],'' if q['fl'] is None else g(q['fl'],1),s.rowe(q),q['L'],(g(rr[i],5)+('*' if q['r'] else '') if i in rr else '1' if i==ref else q['r']),'' if not p else '%.1f'%p,state[i]),tags=('off',) if not q['use'] else ('warn',) if far or i in odd else ('ref',) if i==ref else ())
        s.presult(res,warn)
    def presult(s,res,warn):
        note=[]
        if not res: s.show(s.po,[(('\n'.join(dict.fromkeys(warn)) if warn else '還沒有結果。至少要兩張伸出量不同的照片，或兩列手動資料。'),('warn',) if warn else ())]); return
        full=res['curve']; cur=full and full[-5:]; out3=full[:-5] if full and res['reach']>=15 else []; k=s.pick.current(); P=res['P']; where='整體平均' if full else '量的那兩個點所在的位置'
        if cur and k!=1:
            j=next((j for j,x in enumerate(cur) if x[1] and x[2]),None) if k==0 else k-2
            if j is not None and cur[j][1]: P=cur[j][1]; where='離中心 %g mm'%cur[j][0]+('' if cur[j][2] else '，推估')
        elif not cur and k>1: warn.append('手動資料沒有中央到邊緣的結果，用整體平均。')
        if not c.LIKELY[0]<=P<=c.LIKELY[1] or not c.LIKELY[0]<=res['P']<=c.LIKELY[1]:
            v=res['P'] if c.LIKELY[0]<=P<=c.LIKELY[1] else P
            s.show(s.po,[('請檢查伸出量\n',('big',)),('算出來是 %.1f mm，不像真的鏡頭（一般是 %d–%d mm），所以不當成結果。\n'%(v,*c.LIKELY),('warn',)),('最常見的原因是伸出量填錯：現在最多和最少只差 %.2f mm。\nPRONTO 用 Fn 拍時，最近端填 0，最遠端推測約 4.4。'%res['span'],)]); return
        if res['base'] is not None and abs(res['base']-res['er'])>.03: note.append('基準讀到 %.2f mm，用所有照片推算是 %.2f mm，計算用推算的。'%(res['er'],res['base']) if res['refok'] else '基準讀到 %.2f mm，和其他照片對不起來，沒有採用；照其他照片推算是 %.2f mm。'%(res['er'],res['base']))
        elif .2<=res['er']<=.5 and res['base'] is None: warn.append('伸出最少的照片填了 %g mm。用 Fn 縮到最近端拍的要填 0；0.35 是無限遠的位置，要填在上面的「無限遠位置」。'%res['er'])
        flat,_=c.slot_b([P]); s.out['P']='%.1f'%P; txt=[('出瞳距離 %.1f mm'%P,('big',)),('　±%.1f mm（%s，用了 %d 張）\n'%(res['err']*P/res['P'],where,res['n']),)]
        if cur:
            up=cur[::-1]+out3[::-1]; line=lambda a,w: (a+''.join('\t'+x for x in w)+'\n',('tab',))
            txt+=[line('離中心 mm',['%.2f'%h for h,_,_ in up]),line('出瞳 mm',[('—' if not p else '%.1f'%p)+('' if ok else '*') for _,p,ok in up])]
            if not all(ok for _,_,ok in up): txt.append(('* 推估：照片比對得到離中心 %.1f mm，更外面照曲線往外延伸。\n'%res['reach'],))
            v=[(h,p) for h,p,ok in cur if p and ok]
            if len(v)>1: d=v[0][1]/v[-1][1]-1; txt.append(('離中心 %g mm 的出瞳比中央%s %.0f%%：%s。\n'%(v[0][0],'長' if d>0 else '短',abs(d)*100,'差不多，slot B 用平的就好' if abs(d)<.1 else '差別較大，可以試曲線'),))
        if cur: txt.append(('整體平均 %.1f mm（離中心 14.2 mm 以內）。韌體編輯器的「出瞳距離」填這個。\n'%res['P'],))
        if note: txt.append(('\n'.join(note)+'\n',))
        if flat: s.out['flat']=flat.hex(' ').upper(); txt+=[('0x05 slot B（平的）　',('b',)),(s.out['flat']+'\n',('m',))]
        else: warn.append('slot B 只能表示 10–273 mm。')
        if cur:
            b,cut=c.slot_b([p for _,p,_ in cur])
            if b: s.out['curve']=b.hex(' ').upper(); txt+=[('0x05 slot B（曲線）　',('b',)),(s.out['curve'],('m',)),('　有一段變化太大，已截短\n' if cut else '\n',)]
            x=c.slot_b([p for _,p,_ in cur],[p for _,p,_ in out3])[0] if b and out3 else None
            if x: s.out['outer']=x.hex(' ').upper(); txt+=[('0x05 slot B（9 bytes）　',('b',)),(s.out['outer'],('m',)),('　韌體編輯器選「117 bytes」時整組貼上（版本 58 起），105 用上面那一行\n',)]
        if res['span']<1: warn.append('伸出量只差 %.2f mm，誤差會很大。盡量從 0 拍到最遠端。'%res['span'])
        if len(res['each'])>1 and max(res['each'].values())/min(res['each'].values())>1.08 and not any('伸出量可能不對' in w for w in warn): warn.append('各張算出來差超過 8%，檢查伸出量，或取消勾選差最多的那張。')
        if warn: txt.append(('\n'.join(dict.fromkeys(warn)),('warn',)))
        s.show(s.po,txt)
    def start(s):
        """compare all photos that are in use with the one of the smallest extension, in a thread"""
        s.pt.close(True)
        if s.job: return
        u=[i for i,q in s.rows.items() if q['use'] and q['path']]
        if len(u)<2: s.recalc(); s.stat.config(text='沒有兩張以上的照片要比對，只用手動資料計算。' if s.rows else '請先加入照片。'); return
        miss=[s.rows[i]['name'] for i in u if not s.rowe(s.rows[i])]
        if miss: messagebox.showinfo('請先填伸出量','這些照片沒有伸出量：\n'+'\n'.join(miss[:10])+'\n\n在「伸出量」的格子按兩下填入，或用「平均分配」。'); return
        ev={i:s.e_of(s.rows[i]) for i in u}; ref=min(u,key=ev.get); need=[i for i in u if i!=ref and not(s.rows[i]['m'] and s.rows[i]['mref']==ref)]
        if not need: s.recalc(); s.stat.config(text='照片都比對過了，結果是最新的。'); return
        for b in s.busy: b.config(state='disabled')
        s.bar.config(maximum=len(need),value=0); s.bar.pack(side='right'); s.stat.config(text='比對中…（0／%d）'%len(need)); paths={i:s.rows[i]['path'] for i in [ref]+need}; q=s.q
        def work():
            try: base=c.load_gray(c.read_file(paths[ref]))
            except Exception as e: q.put(('fail',ref,'讀不到基準照片：%s'%e)); q.put(('end',None,None)); return
            for i in need:
                try:
                    im=c.load_gray(c.read_file(paths[i]))
                    if im[1]!=base[1]: raise ValueError('照片大小和基準照片不同（裁切過？）')
                    q.put(('ok',i,c.compare(base[0],im[0])))
                except Exception as e: q.put(('fail',i,str(e) or type(e).__name__))
            q.put(('end',None,None))
        s.job=(ref,len(need)); threading.Thread(target=work,daemon=True).start(); s.poll()
    def poll(s):
        while True:
            try: k,i,x=s.q.get_nowait()
            except queue.Empty: break
            if k=='end':
                s.job=None; s.bar.pack_forget()
                for b in s.busy: b.config(state='normal')
                s.recalc(); n=sum(1 for q in s.rows.values() if q['use'] and q['path'] and q['msg'].startswith('不能用')); s.stat.config(text='比對完成。'+('有 %d 張不能用，原因在表格的「狀態」。'%n if n else '')); return
            if i not in s.rows: continue
            r=s.rows[i]
            if k=='fail': r.update(m=None,mref=None,msg='不能用：'+x)
            else: r.update(m=x,mref=s.job[0],msg='可以用，比對 %d 處'%len(x['pts'])+('；有些區域沒有細節' if x['empty']>2 else ''))
            if i!=s.job[0]: s.bar.step(.999); s.stat.config(text='比對中…'); s.recalc()
        s.after(80,s.poll)

    # ------------------------------------------------------------ defocus ratio
    def dfc(s,b):
        n=ttk.LabelFrame(b,text='量的時候光圈怎麼設',padding=(8,3)); n.pack(fill='x',pady=(0,5)); ttk.Label(n,justify='left',text='鏡頭上的光圈環：開到最大（例如 f/4.5）。量到的值由它決定，收小光圈，量到的值會跟著變大。\n相機轉盤的光圈：轉到同一個數字。它只是告訴相機一個數字，不會改變鏡頭實際的光圈。').pack(anchor='w')
        m=ttk.Frame(b); m.pack(fill='x',pady=(0,4)); s.how2=tk.IntVar(value=0)
        for v,t in enumerate(('兩張照片（測試 BIN 已經算好近的和遠的）','每一組的資料（沒有測試 BIN，或想看細節）')): ttk.Radiobutton(m,text=t,variable=s.how2,value=v,command=s.dmode).pack(side='left',padx=(2,14))
        ttk.Button(m,text='看步驟',command=lambda:s.goto(4)).pack(side='right',padx=2); ttk.Button(m,text='複製結果',command=lambda:s.copy('K')).pack(side='right',padx=4)
        f=ttk.LabelFrame(b,text='換算用',padding=4); f.pack(fill='x')
        ttk.Label(f,text='測試用的轉接環').grid(row=0,column=0,sticky='e',padx=(10,3)); s.ad=ttk.Combobox(f,state='readonly',width=30,values=[t for t,_ in c.CELLS]+['其他（自己填一格的大小）']); s.ad.current(0); s.ad.grid(row=0,column=1,columnspan=3,sticky='w'); s.ad.bind('<<ComboboxSelected>>',s.adset)
        s.field(f,0,4,'cell','一格的大小','0.01',after='mm（每支可能不同，要換算，見「說明」）')
        s.field(f,1,0,'dtrav','伸出量修正','100',after='%'); s.field(f,1,4,'other','換算到別的一格','0.005',after='mm')
        s.do=s.outbox(b,12); s.do.pack(side='bottom',fill='x',pady=(6,0)); s.two=t=ttk.LabelFrame(b,text='測試 BIN 的結果',padding=6); s.many=b=ttk.Frame(b)
        ttk.Button(t,text='加入兩張照片…',command=s.dphotos).grid(row=0,column=0,padx=(2,8)); s.field(t,0,1,'near','近的','',after='（2045 或 4.5）'); s.field(t,0,3,'far','遠的','',after='（2553 或 5.3，可以不填）'); s.tl=ttk.Label(t,foreground='#555',text='測試做完後連拍兩張，一起選進來。也可以照相機上看到的焦距數字自己填。'); s.tl.grid(row=1,column=0,columnspan=5,sticky='w',padx=2,pady=(5,0))
        f=ttk.LabelFrame(b,text='影響計算的數值',padding=4); f.pack(fill='x',pady=(5,0)); s.field(f,0,0,'now','測試時的離焦比例','4'); s.field(f,0,2,'cut','剔除偏差超過','25',after='%（0 = 不剔除）')
        s.field(f,2,0,'dask','EXIF 要求 起始值','4000'); s.field(f,2,2,'ddone','EXIF 到清楚 起始值','5000'); s.field(f,2,4,'dper','EXIF 每 mm','100')
        k=ttk.Frame(b); k.pack(fill='x',pady=(6,3)); ttk.Label(k,text='組數').pack(side='left',padx=(2,3)); s.v['n']=tk.StringVar(value='10'); sp=ttk.Spinbox(k,from_=1,to=200,width=5,textvariable=s.v['n'],justify='center',command=s.setn); sp.pack(side='left'); sp.bind('<Return>',lambda e:s.setn()); sp.bind('<FocusOut>',lambda e:s.setn())
        for t,fn in (('從照片讀入…',s.dphotos),('貼上（兩欄數字）',s.paste),('清空',s.dclear)): ttk.Button(k,text=t,command=fn).pack(side='left',padx=(8,0))
        m=ttk.Frame(b); m.pack(fill='both',expand=True)
        s.dt=Table(m,(('use','使用',46,'center'),('n','組',46,'center'),('a','第一次要求的距離',150,'center'),('d','到清楚位置的距離',150,'center'),('k','這組算出的比例',130,'center'),('state','狀態',300,'w')),['a','d'],s.dedit,s.dcheck,10)
        y=ttk.Scrollbar(m,command=s.dt.yview); s.dt.config(yscrollcommand=y.set); y.pack(side='right',fill='y'); s.dt.pack(fill='both',expand=True); s.gr={}; s.setn(); s.dmode()
    def dmode(s):
        for w in (s.two,s.many): w.pack_forget()
        if s.how2.get(): s.many.pack(fill='both',expand=True)
        else: s.two.pack(fill='x',pady=(5,0))
        s.later()
    def adset(s,_=None):
        k=s.ad.current()
        if k<len(c.CELLS): s.v['cell'].set('%g'%c.CELLS[k][1])
    def setn(s,n=None):
        try: n=n or int(num(s.v['n'].get(),'組數',1,200))
        except c.Bad: s.v['n'].set(str(len(s.gr))); return
        n=min(n,200); ids=list(s.dt.get_children()); lost=[i for i in ids[n:] if s.gr[i]['a'] or s.gr[i]['d']]
        if lost and not messagebox.askyesno('減少組數','最後 %d 組有資料，會被刪除。要繼續嗎？'%len(lost)): s.v['n'].set(str(len(ids))); return
        for i in ids[n:]: s.dt.delete(i); del s.gr[i]
        for _ in range(n-len(ids)): s.gr[s.dt.insert('','end',values=['']*6)]=dict(use=True,a='',d='')
        s.v['n'].set(str(n)); s.later()
    def dcheck(s,i): s.gr[i]['use']^=True; s.recalc()
    def dedit(s,i,k,t): s.gr[i][k]=t.strip(); s.recalc()
    def dclear(s):
        s.mm=False
        for q in s.gr.values(): q.update(use=True,a='',d='')
        s.recalc()
    def fill(s,pairs):
        have=[q for q in s.gr.values() if q['a'] or q['d']]
        if have and not messagebox.askyesno('取代資料','表格裡已經有 %d 組資料，要用讀到的 %d 組取代嗎？'%(len(have),len(pairs))): return
        s.dclear(); s.setn(len(pairs))
        for q,(a,d) in zip(s.gr.values(),pairs): q.update(a=g(a,4),d=g(d,4))
        s.recalc()
    def paste(s):
        try: t=s.clipboard_get()
        except tk.TclError: raise c.Bad('剪貼簿沒有文字')
        P=[]
        for l in t.splitlines():
            w=l.replace(',',' ').replace(';',' ').split()
            if len(w)<2: continue
            try: P.append((num(w[0],''),num(w[1],'')))
            except c.Bad: continue          # a heading
        if not P: raise c.Bad('剪貼簿裡沒有兩欄數字')
        s.fill(P[:200])
    def dphotos(s):
        fs=filedialog.askopenfilenames(title='選擇照片（依拍攝順序，每組兩張）',filetypes=[('JPG','*.jpg *.jpeg *.JPG *.JPEG'),('全部','*.*')])
        if fs: s.dfiles(fs)
    def dfiles(s,fs):
        a0,d0,per=s.get('dask','EXIF 要求 起始值'),s.get('ddone','EXIF 到清楚 起始值'),s.get('dper','EXIF 每 mm',1e-6); X=[]; P=[]; skip=[]; wait=None; last=None; told=None; tfar=None; prog=None
        for fn in fs: x=c.exif(c.read_file(fn)); X.append((x.get('time',''),os.path.basename(fn),x.get('focal')))
        for _,n,f in sorted(X,key=lambda t:t[:2]):
            if f is not None and f==last: continue                    # the same number twice: one reading
            last=f; r=c.decode(f,2000,10)
            if r is not None and a0>=3000:
                if r<50: told=r
                else: tfar=r-50
                continue           # the result that the test BIN has worked out itself
            if c.decode(f,1000,1) is not None and a0>=3000: prog=round(f-1000); continue
            a,d=c.decode(f,a0,per),c.decode(f,d0,per)
            if a is not None:
                if wait: skip.append(wait[1])
                wait=(a,n)
            elif d is not None and wait: P.append((wait[0],d)); wait=None
            else: skip.append(n)
        if wait: skip.append(wait[1])
        if told is not None or tfar is not None: s.v['near'].set('' if told is None else g(told,1)); s.v['far'].set('' if tfar is None else g(tfar,1))
        if not P and (told is not None or tfar is not None):
            s.how2.set(0); s.dmode(); s.recalc(); s.tl.config(text='已讀入近的和遠的。' if None not in (told,tfar) else '只讀到%s的。再拍一張就會是另一個，兩張一起選。'%('近' if tfar is None else '遠')); return
        if not P and prog is not None: raise c.Bad('測試還沒做完：已經有 %d 次可以用%s。\n請繼續半按，做完再拍照。'%(prog%100,'，%d 次沒有算進去'%(prog//100) if prog>=100 else ''))
        if not P: raise c.Bad('照片的 EXIF 焦距裡沒有離焦測試的數字（要求 %g 起、到清楚位置 %g 起）。請自己填在表格裡。'%(a0,d0))
        have=next((n for n in range(1,len(P)) if P[n:]==P[:len(P)-n]),None)
        if have and len(P)>2 and told is not None: P=P[:have]          # the photos went round more than once
        s.how2.set(1); s.dmode(); s.fill(P[:200]); s.mm=True; s.recalc()
        if told is not None:
            try:
                k=c.defocus2(P,s.get('now','測試時的離焦比例'),1,1,.25)['k']
                if len(P)>=3 and abs(k-told)>.15*told: messagebox.showwarning('和測試 BIN 的結果不同','測試 BIN 算出的離焦比例是 %.1f，這裡算出 %.1f。\n\n請檢查「測試時的離焦比例」有沒有填成測試 BIN 用的值，或照片有沒有少選。'%(told,k))
            except c.Bad: pass
        if skip: messagebox.showwarning('有照片沒有用到','這些照片沒有配成一組，沒有讀入：\n'+'\n'.join(skip[:12]))
    def dcalc(s):
        s.out['K']=None; pairs=[]; ids=[]; state={}
        if not s.how2.get(): s.dtwo(); return
        for i,q in s.gr.items():
            state[i]=''
            if not q['use']: state[i]='不使用'; continue
            if not q['a'] and not q['d']: continue
            try: a,d=num(q['a'],'要求的距離'),num(q['d'],'到清楚位置的距離')
            except c.Bad as e: state[i]=str(e); continue
            pairs.append((a,d)); ids.append(i)
        res=None; err=''
        if pairs:
            try: res=(c.defocus2 if s.mm else c.defocus)(pairs,s.get('now','測試時的離焦比例'),s.get('cell','一格的大小'),s.get('dtrav','伸出量修正')/100,s.get('cut','剔除偏差',0,100)/100)
            except c.Bad as e: err=str(e)
        k=dict(zip(ids,zip(res['each'],res['used']))) if res else {}
        for n,(i,q) in enumerate(s.gr.items(),1):
            v,u=k.get(i,(None,None)); warn=i in k and not u
            if warn: state[i]='方向不同，或距離是 0' if v is None else '和其他組差太多，沒有算進去'
            elif u: state[i]='可以用'
            s.dt.item(i,values=('☑' if q['use'] else '☐',n,q['a'],q['d'],'' if v is None else '%.2f'%v,state[i]),tags=('off',) if not q['use'] else ('warn',) if warn else ())
        if not res: s.show(s.do,[(err or '還沒有結果。每組填兩個數字：相機第一次要求的距離、從開始到清楚位置的距離（格或 mm 都可以）。',('warn',) if err else ())]); return
        K=res['k']; cell=res['mm']/K; N=res['n']; se=res['se']; how=''
        if 'far' in res:
            F=res['far']['k']; f=res['far']; how='近的（移開 0.45 mm 以內）%.2f，%d 組；遠的 %.2f，%d 組。%s\n'%(K,N,F,f['n'],s.versus(K,F))
            if c.best(K,F)!=K: K=c.best(K,F); N+=f['n']; se=math.hypot(se,f['se'])/2 if se is not None and f['se'] is not None else None
        mm=K*cell
        n=c.suggest(K); L=s.others(K,n,cell); T=[('離焦比例 %.2f　→　填 %d'%(K,n),('big',)),('　'+('±%.2f，'%se if se is not None else '')+'用了 %d 組\n'%N,)]+([(how,)] if how else [])+[('一個離焦單位 = %.4f mm\n'%mm,('b',)),(s.unit(mm)+'\n\n',),('換到別的轉接環要填多少\n',('b',)),('\n'.join(L)+'\n',)]
        w=[]
        if N<5: w.append('只有 %d 組，建議至少 5 組，10 組更準。'%N)
        if se and se>.4*max(1,K/8): w.append('各組差很多，結果不太可靠。')
        if s.off(K,n,cell): w.append(s.off(K,n,cell))
        if not 1<=round(K)<=255: w.append('超出可以填的範圍（1–255），請檢查資料。')
        if w: T.append(('\n'.join(w),('warn',)))
        s.show(s.do,T); s.out['K']='離焦比例 %.2f（填 %d），一個離焦單位 %.4f mm，%d 組\n'%(K,n,mm,N)+s.unit(mm)+'\n'+'\n'.join(L)
    def unit(s,mm):
        """the editor's field for the native focus procedure: what was measured is only the limit (steps of 0.0025 mm, rounded down); on the camera a large value made AF-C at the edge go back and forth"""
        u=round(max(4,min(80,int(mm/.0025+1e-6)))*.0025,4)
        return '原生模式「新對焦程序」的「離焦單位 mm」：'+('建議先用 0.04，量測值 %g 只當上限參考。'%u if u>=.04 else '量測值 %g 比預設 0.04 小，不要填超過 %g。'%(u,u))+'填太大時，邊緣 AF-C 會多來回幾次'
    def versus(s,K,F): return '遠的大很多：畫面太模糊時相機要求得比較少，以近的為準。' if F>1.3*K else '兩個相差不大，取平均。' if F>=K/1.3 else '遠的小很多，請檢查主體或再測一次。'
    def off(s,K,n,cell):
        """how far the whole number is from what was measured, when that is worth a word"""
        d=n/K-1
        if abs(d)<.08: return ''
        return '填 %d 比量到的%s %.0f%%：%s'%(n,'大' if d>0 else '小',abs(d)*100,('AF-C 來回停不下來時，改填 %d。'%(n-1) if n>1 else 'AF-C 可能會來回。') if d>0 else '只會多修正一兩次，不會來回。')+('想更接近，可以不勾 1:1，填 %d。'%c.suggest(K*cell/.0025) if abs(cell/.01-1)<.25 else '')
    def others(s,K,n,cell):
        """the number for each kind of adapter: from what was measured, not from the whole number shown above, since a finer step can come closer to it"""
        mm=K*cell
        try: oth=[('自己填的一格',s.get('other','換算到別的一格',1e-6))]
        except c.Bad: oth=[]
        return ['一格 %g mm　填 %d　%s'%(q,n if abs(q/cell-1)<1e-6 else c.suggest(mm/q),t) for t,q in list(c.CELLS)+oth]
    def dtwo(s):
        """the near and the far result of the test BIN, from two photos or typed"""
        a,b=[s.v[k].get().strip() for k in ('near','far')]
        if not a and not b: s.show(s.do,[('還沒有結果。用測試 BIN 做完離焦比例測試後，拍兩張照片加進來，或填相機上看到的焦距數字。',)]); return
        try:
            K=c.told(num(a,'近的',.5,2999)) if a else None; F=c.told(num(b,'遠的',.5,2999),True) if b else None; cell=s.get('cell','一格的大小',1e-6)*s.get('dtrav','伸出量修正',50,200)/100
        except c.Bad as e: s.show(s.do,[(str(e),('warn',))]); return
        w=[]
        if K is None: V=F; how='遠的 %.1f。沒有近的，先用遠的算。\n'%F
        elif F is None: V=K; how='近的 %.1f（移開 0.45 mm 以內）。\n'%K
        else: V=c.best(K,F); how='近的 %.1f（移開 0.45 mm 以內），遠的 %.1f。%s\n'%(K,F,s.versus(K,F))
        n=c.suggest(V); mm=V*cell; L=s.others(V,n,cell)
        T=[('離焦比例　填 %d'%n,('big',)),('　量到 %.1f\n'%V,),(how,),('一個離焦單位 = %.3f mm\n'%mm,('b',)),(s.unit(mm)+'\n\n',),('換到別的轉接環要填多少\n',('b',)),('\n'.join(L)+'\n',)]
        if s.off(V,n,cell): w.append(s.off(V,n,cell))
        if F is None: w.append('再拍一張可以看到遠的，用來確認近的對不對。')
        if w: T.append(('\n'.join(w),('warn',)))
        s.show(s.do,T); s.out['K']='離焦比例 填 %d（近的 %s，遠的 %s），一個離焦單位 %.3f mm\n'%(n,'—' if K is None else '%.1f'%K,'—' if F is None else '%.1f'%F,mm)+s.unit(mm)+'\n'+'\n'.join(L)

    # ------------------------------------------------------------ all of it in a file
    KEEP=('D','sens','trav','inf','perr','base','per','cell','now','dtrav','cut','other','dask','ddone','dper','near','far')
    def save(s):
        s.pt.close(True); s.dt.close(True); fn=filedialog.asksaveasfilename(title='儲存資料',defaultextension='.json',filetypes=[('資料檔','*.json')])
        if fn: s.save_to(fn); s.stat.config(text='已儲存 '+os.path.basename(fn))
    def save_to(s,fn):
        d=dict(app='pronto-measure',ver=VER,values={k:s.v[k].get() for k in s.KEEP},rev=s.v['rev'].get(),adapter=s.ad.current(),pick=s.pick.current(),
               mm=s.mm,two=s.how2.get()==0,free=s.free.get(),photos=[{k:q[k] for k in ('use','path','name','fl','e','L','r','auto')} for q in s.rows.values()],groups=[dict(q) for q in s.gr.values()])
        with open(fn,'w',encoding='utf-8') as f: json.dump(d,f,ensure_ascii=False,indent=1)
    def load(s):
        if s.job: raise c.Bad('正在比對照片，請等它完成')
        fn=filedialog.askopenfilename(title='讀取資料',filetypes=[('資料檔','*.json')])
        if fn: s.load_from(fn)
    def load_from(s,fn):
        try:
            with open(fn,encoding='utf-8-sig') as f: d=json.load(f)
            if d.get('app')!='pronto-measure': raise ValueError
            ph=[dict(use=bool(q['use']),path=q['path'],name=str(q['name']),fl=None if q['fl'] is None else float(q['fl']),e=str(q['e']),L=str(q['L']),r=str(q['r']),auto=bool(q['auto'])) for q in d['photos']]; gr=[dict(use=bool(q['use']),a=str(q['a']),d=str(q['d'])) for q in d['groups']][:200]; val={k:str(d['values'][k]) for k in s.KEEP if k in d['values']}; rv=bool(d.get('rev')); mm=bool(d.get('mm')); fr=bool(d.get('free',True)); tw=bool(d.get('two',not any(q['a'] or q['d'] for q in gr))); ad,pk=int(d['adapter']),int(d['pick'])
        except (OSError,ValueError,KeyError,TypeError,AttributeError): raise c.Bad('這不是本程式的資料檔，或檔案已損壞。目前的資料沒有變。')
        s.pt.close(False); s.dt.close(False)
        for i in s.pt.get_children(): s.pt.delete(i)
        for i in s.dt.get_children(): s.dt.delete(i)
        s.rows.clear(); s.gr.clear()
        for q in ph: s.prow(**q)
        for q in gr: s.gr[s.dt.insert('','end',values=['']*6)]=q
        s.v['n'].set(str(len(gr) or 10)); s.setn()
        s.ad.current(ad if 0<=ad<=len(c.CELLS) else 0); s.pick.current(pk if 0<=pk<7 else 0)
        for k,v in val.items(): s.v[k].set(v)
        s.v['rev'].set(rv); s.mm=mm; s.free.set(fr); s.how2.set(0 if tw else 1); s.dmode()
        s.recalc(); s.stat.config(text='已讀取。有照片時，請按「比對照片並計算」。')
class Reverse(tk.Toplevel):
    """the extension from the enlargement, with a known exit pupil: where infinity is, or how far the adapter goes"""
    def __init__(s,a):
        if a.rev_win and a.rev_win.winfo_exists(): a.rev_win.destroy()
        super().__init__(a); a.rev_win=s; s.a=a; s.title('量無限遠位置、最遠端伸出量'); s.transient(a); s.resizable(False,False); s.one=None; s.more=[]; s.meas={}; s.q=queue.Queue(); s.busy=False; s.res=None
        f=ttk.Frame(s,padding=12); f.pack(); s.kind=tk.IntVar(value=0); k=ttk.Frame(f); k.grid(row=0,column=0,columnspan=3,sticky='w',pady=(0,6)); ttk.Label(k,text='要量什麼：').pack(side='left')
        for v,t in enumerate(('無限遠位置','最遠端伸出量')): ttk.Radiobutton(k,text=t,variable=s.kind,value=v,command=s.changed).pack(side='left',padx=6)
        s.v={}
        def field(r,key,text,val,after):
            s.v[key]=tk.StringVar(value=val); ttk.Label(f,text=text).grid(row=r,column=0,sticky='e',padx=4,pady=2); ttk.Entry(f,textvariable=s.v[key],width=10,justify='center').grid(row=r,column=1,sticky='w'); l=ttk.Label(f,text=after,foreground='#555'); l.grid(row=r,column=2,sticky='w',padx=4); s.v[key].trace_add('write',lambda *_:s.calc()); return l
        field(1,'P','出瞳距離','' if a.whole is None else '%.1f'%a.whole,'mm（這支鏡頭的「整體平均」）'); s.dl=field(2,'D','景物距離','0','m（0 = 非常遠）'); field(3,'f','鏡頭焦距','15','mm（只有量無限遠時會用到）')
        s.b1=ttk.Button(f,text='第 1 張：縮到底…',command=s.first); s.b1.grid(row=4,column=0,sticky='ew',pady=(8,2)); s.l1=ttk.Label(f,text='還沒選'); s.l1.grid(row=4,column=1,columnspan=2,sticky='w',padx=4)
        s.b2=ttk.Button(f,command=s.second); s.b2.grid(row=5,column=0,sticky='ew',pady=2); s.l2=ttk.Label(f,text='還沒選'); s.l2.grid(row=5,column=1,columnspan=2,sticky='w',padx=4)
        field(6,'e0','第 1 張的伸出量','0','mm（縮到底 = 0；測試 BIN 拍的會自動填）'); field(7,'r','或自己填放大率','','有填就不用照片；多個用空格分開')
        s.go=ttk.Button(f,text='比對並計算',command=s.start); s.go.grid(row=8,column=0,sticky='ew',pady=(8,4)); s.st=ttk.Label(f,text=''); s.st.grid(row=8,column=1,columnspan=2,sticky='w',padx=4)
        s.o=a.outbox(f,9); s.o.config(width=62); s.o.grid(row=9,column=0,columnspan=3,pady=4)
        s.put=ttk.Button(f,command=s.fill,state='disabled'); s.put.grid(row=10,column=0,columnspan=2,sticky='w'); z=ttk.Frame(f); z.grid(row=10,column=2,sticky='e'); ttk.Button(z,text='看步驟',command=lambda:a.goto(2+s.kind.get())).pack(side='left',padx=4); ttk.Button(z,text='關閉',command=s.destroy).pack(side='left'); s.changed()
    def changed(s):
        k=s.kind.get(); s.b2.config(text=('第 2 張起：對焦在遠景…','第 2 張起：最遠端…')[k]); s.put.config(text=('填入「無限遠位置」','填入「伸出量到」')[k]); s.calc()
    def pickfiles(s,many):
        o=dict(parent=s,title='選擇照片',filetypes=[('JPG','*.jpg *.jpeg *.JPG *.JPEG'),('全部','*.*')]); r=(filedialog.askopenfilenames if many else filedialog.askopenfilename)(**o); return list(r) if many else r
    def first(s):
        p=s.pickfiles(False)
        if p: s.set1(p)
    def set1(s,p):
        s.one=p; s.meas={}; s.l1.config(text=os.path.basename(p)); x=c.exif(c.read_file(p)).get('focal')
        try: e=c.decode(x,s.a.get('base','EXIF 起始值'),s.a.get('per','每 mm',1e-6))
        except c.Bad: e=None
        s.v['e0'].set('0' if e is None or e>15 else g(e,2))
        if x and 5<=x<=400: s.v['f'].set(g(x,1))
        s.calc()
    def second(s):
        p=s.pickfiles(True)
        if p: s.set2(p)
    def set2(s,p): s.more=[q for q in p]; s.meas={}; n=[os.path.basename(q) for q in p]; s.l2.config(text='、'.join(n[:3])+(' 等 %d 張'%len(n) if len(n)>3 else '')); s.calc()
    def start(s):
        if s.busy: return
        if s.v['r'].get().strip(): s.calc(); return
        if not s.one or not s.more: raise c.Bad('請先選第 1 張和第 2 張照片，或自己填放大率')
        if s.one in s.more: raise c.Bad('第 1 張和第 2 張選到同一個檔案')
        s.busy=True; one,more=s.one,list(s.more); s.meas={}
        for b in (s.go,s.b1,s.b2): b.config(state='disabled')
        s.st.config(text='比對中…')
        def work():
            try: A=c.load_gray(c.read_file(one))
            except Exception as e: s.q.put((None,'第 1 張讀不到：%s'%e)); return
            for p in more:
                try:
                    B=c.load_gray(c.read_file(p))
                    if A[1]!=B[1]: raise ValueError('照片大小不同')
                    s.q.put((p,c.compare(A[0],B[0])))
                except Exception as e: s.q.put((p,str(e) or type(e).__name__))
            s.q.put((None,None))
        threading.Thread(target=work,daemon=True).start(); s.poll()
    def poll(s):
        while True:
            try: p,x=s.q.get_nowait()
            except queue.Empty: break
            if p is None:
                s.busy=False; s.st.config(text=x or '比對完成')
                for b in (s.go,s.b1,s.b2): b.config(state='normal')
                s.calc(); return
            s.meas[p]=x; s.st.config(text='比對中…（%d／%d）'%(len(s.meas),len(s.more)))
        s.after(80,s.poll)
    def calc(s):
        if not hasattr(s,'put'): return
        s.res=None; s.put.config(state='disabled'); k=s.kind.get(); t=s.v['r'].get().split(); L=[]; ok=[]
        try:
            sens=num(s.a.v['sens'].get(),'感光元件寬度（主視窗）',5,60); rows=[('手動 %d'%i,num(x,'放大率',.5,2)) for i,x in enumerate(t,1)] if t else [(os.path.basename(p),x if isinstance(x,str) else c.enlargement(x['pts'],x['size'],sens)) for p,x in s.meas.items()]
            if not rows: s.a.show(s.o,[('選好照片後按「比對並計算」。\n第 1 張要是縮到底拍的，或知道伸出量的（填在「第 1 張的伸出量」）。',)]); return
            P=num(s.v['P'].get(),'出瞳距離',10,300); D=num(s.v['D'].get(),'景物距離',0)*1000; F=num(s.v['f'].get(),'鏡頭焦距',1,400) if k==0 and D else 0; P0=P-num(s.a.v['inf'].get(),'無限遠位置',-5,5,empty=0); e0=num(s.v['e0'].get(),'第 1 張的伸出量',0,15,empty=0)
            for n,x in rows:
                if isinstance(x,str): L.append('%s　不能用：%s'%(n,x)); continue
                e=c.extension(x,P0,D,F,e0); ok.append(e); L.append('%s　放大率 %.5f　→　%.3f mm'%(n,x,e))
        except c.Bad as e: s.a.show(s.o,[(str(e),('warn',))]); return
        if not ok: s.a.show(s.o,[('\n'.join(L),('warn',))]); return
        m=sum(ok)/len(ok); sd=math.sqrt(sum((v-m)**2 for v in ok)/(len(ok)-1)) if len(ok)>1 else None; w=[]
        good=(-.1<=m<=2) if k==0 else .5<=m<=15
        if not good: w.append('結果不合理。第 1 張要是縮到底拍的，或伸出量要填對'+('，第 2 張要對焦在遠景。' if k==0 else '，第 2 張要伸到最遠端。')+('兩張可能選反了。' if m<0 else ''))
        if k==0 and len(ok)<3: w.append('自動對焦每次停的位置會差一點，建議對焦 3–5 次各拍一張再平均。')
        if sd and sd>(.08 if k==0 else .05): w.append('各張差 %.2f mm，偏大。確認相機和鏡頭都沒有動過。'%sd)
        s.a.show(s.o,[('%s %.2f mm'%(('無限遠位置','最遠端伸出量')[k],m) if good else '請檢查照片',('big',)),('　每次差 ±%.2f mm\n'%sd if sd is not None and good else '\n',),('\n'.join(L),)]+([('\n'+'\n'.join(w),('warn',))] if w else []))
        if good: s.res=max(0,round(m,2)); s.put.config(state='normal')
    def fill(s):
        if s.res is None: return
        s.a.v[('inf','e1')[s.kind.get()]].set(g(s.res,2)); s.st.config(text='已填入 %s mm%s'%(g(s.res,2),'' if s.kind.get()==0 else '，再到主視窗按「平均分配」'))
def bad_input(app):
    """a value that cannot be used is a message, not a program error"""
    old=app.report_callback_exception
    def f(e,v,tb): messagebox.showwarning('請檢查',str(v)) if issubclass(e,(c.Bad,testbin_core.Bad)) else old(e,v,tb)
    app.report_callback_exception=f
def main():
    a=App(); bad_input(a); a.mainloop()
if __name__=='__main__': main()
