# -*- coding: utf-8 -*-
"""PRONTO V1.03 韌體編輯器 (Windows / tkinter).  匯入 BIN -> 修改欄位 -> 另存新檔。
空白欄位 = 維持匯入 BIN 裡的原值；任何欄位超出範圍會提醒並且不產生 BIN。"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, font as tkfont
import os, sys, json
import pronto_core as c
SLOT_KEYS=('s05A','s05B','s28A','s28B')
SLOT_NAMES=('0x05 slot A','0x05 slot B','0x28 slot A','0x28 slot B')
SLOT_DEFAULTS={'s05A':c.DEF05A,'s05B':c.DEF05B,'s28A':c.DEF28A,'s28B':c.DEF28B}

HELP='''\
■ 基本操作
• 空白欄位 = 維持匯入 BIN 的原值。任何欄位超出範圍會提醒，並且不產生 BIN。
• 匯入 BIN：原廠 Fotodiox_LM-SONYE_MkII_V103.bin，或本工具產生的檔案。舊測試版產生的檔案（標頭版本低於 17）不再支援。
• 另存新檔：原檔不會被改，存完會讀回比對。出現「存檔失敗」時，那個檔案不要刷入。刷入前請先備份原廠韌體。
• 儲存設定／讀取設定：把畫面上的值存成 .json。讀取前要先匯入 BIN，讀入後按「另存新檔」才會產生 BIN。
• 光圈刻度（1/3 或 1/2 檔）：用於最大／最小光圈、Fn 光圈與「填入連續光圈」，不限制「鏡頭選擇光圈」。建議和相機設定一致。
• 省電睡眠：收到關機訊息 0x16 後進 STOP 並關 ADC。相機沒回應時也會睡：通電或醒來後機身沒動作 10 秒；握手中途機身 TXD 拉低 10 秒，或 60 秒沒資料；正常運作中要 TXD 拉低且 60 秒沒資料（長曝光、播放、選單不會睡）。相機開機時自動醒來。版本 24 起，回覆 0x16 後機身的 TXD 沒有照預期變化時，10 秒後也會睡（原廠會一直醒著）。
• 視窗標題的版本是工具版本；匯入後，檔名旁邊是那個 BIN 的版本。換新版後 exe 要重新打包，否則存出來的仍是舊版。
• 版本 24 以前的工具打不開版本 25 的 BIN（會說不是本工具輸出的檔案），請用新版工具開。

■ 鏡頭表（索引 0–9）
• 鏡頭選擇光圈：開機時按住 Fn，在相機上撥到這個光圈值再拍一張，就選到該索引。可填 f/1.0–22.6 任意值，10 格不可重複；機身送來的光圈對應到最接近的一格。更新韌體後要重新選一次鏡頭。
• 名稱：EXIF 的鏡頭名稱，最多 19 個英數字元。
• 焦距：EXIF 焦距，也寫在送給機身的鏡頭資料裡。
• 最大／最小光圈：回報給機身的光圈範圍（M 鏡頭實際光圈仍由光圈環決定）。
• 離焦比例：一個離焦單位等於幾個機身位置單位（0x06 pl[13]）。本韌體的移動指令沒有用到它。開「位置單位 1:1」時建議把原廠值除以 4。
• 出瞳距離：對焦在無限遠時，出瞳到感光元件的距離。只用於「算 0x05 slot B」按鈕和光學檔。匯入原廠時帶入的值只是依焦距給的通用值，請改成鏡頭實際值（同焦距的鏡頭，出瞳也可能差很多）。
• A 接環 LensType：0x08 pl[34..35]，原廠 61340（EF9C），見「轉接環身分」。

■ 光學 slot（每個索引 4 組，各 6 byte hex）
• 0x05 每一幀送出；0x28 在拍照時由機身讀取。
• slot A：周邊減光（暗角）補償曲線，00×6 = 不補償。
• 0x05 slot B：數值 = 64 ÷ 出瞳距離（mm），和焦距無關。前 2 byte 是最外圈（像高 14.2 mm）的值，第 1 byte 代表出瞳的範圍：23 = 64–85 mm、24 = 51–64、25 = 43–51、26 = 37–43、27 = 32–37、14 = 26–32、15 = 21–26。
  後 4 byte 是往中心（11.4、8.5、5.7、2.8 mm）依序扣掉的差值，有正負號：00 = 整個畫面同一值；正值 = 越靠中心數值越小（出瞳越長）。
• 「依出瞳距離算 0x05 slot B」：算出前 2 byte，後 4 byte 填 00（平的曲線）。例：出瞳 40 mm 是 26 66 00 00 00 00，30 mm 是 14 44 00 00 00 00。
  出瞳 32 mm 以下，第 1 byte 是 1 開頭。已知的轉接環沒有送過 1 開頭，轉接環身分下機身怎麼讀沒有文件；畫面邊緣反而對不準時，改填 27 FF 00 00 00 00 比較。
  版本 27 以前的按鈕用「出瞳 ÷ 焦距」，是錯的；用它算過的值，匯入後請按這個按鈕重算。
• 0x28 slot B：另一種格式（第 1 byte ≥ 80），A7 IV 不解碼，建議保留預設。
• 「全部索引填入預設值」：四組 slot 都回到按鈕右邊列出的值。
• 實機（A6300 對比 AF）：slot B 正確時邊緣比較對得到焦。建議在畫面邊緣、2–3 m 距離校正。

■ 用兩張照片估算出瞳距離（不伸出、最伸出各一張）
原理：轉接環把鏡頭往前推時畫面會放大；出瞳離感光元件越近，放大越多。
1. 相機固定，對著 3 m 以外、細節多的景物。光圈 f/16，鏡頭的對焦環轉到無限遠，之後都不要動。
2. 在自動對焦時短按 Fn：轉接環縮到最近端（不伸出），拍第 1 張。
3. 再短按一次 Fn：伸到最遠端（最伸出），拍第 2 張。這張會模糊，不影響量測。拍完長按 Fn 2 秒回到自動對焦。
4. 在兩張照片量同樣兩個點的距離（選左右各一個、離中心遠的點），放大率 r = 第 2 張 ÷ 第 1 張。
5. 出瞳距離（mm）≈ 4.4 ÷ (r − 1)。例：4000 px 變成 4456 px，r = 1.114，出瞳約 39 mm。
• 4.4 mm 是實測的那一支轉接環的行程；韌體的上限是 5.0 mm，每支可能不同。誤差約 ±10%。
• 景物比 3 m 近時改用：1 ÷ ((r − 1) ÷ 4.4 − 1 ÷ 景物距離)，距離單位 mm。
• 把結果填進「出瞳距離」，再按「依出瞳距離算 0x05 slot B」。

■ Fn 選鏡頭
• 「自動取自上表」：Fn 狀態的光圈範圍由 10 格選擇光圈算出；取消勾選才使用下面手動的最大／最小光圈。
• 回報方式：不處理／改成最接近的設定值／每撥一格跳到相鄰的設定值。實機上相機仍顯示自己的光圈刻度，回報值不會改變畫面上的數字。
• 「填入 10 格連續光圈」：從起始光圈起，依上方刻度填滿鏡頭選擇光圈。
• A6300：要先按「移除未實作的…」，Fn 選鏡頭後重開機才正常。
• A7 IV：不支援開機按 Fn 選鏡頭（原廠韌體也一樣）。可在別的機身選好再裝到 A7 IV；若畫面黑住，約 30 秒後相機自行關機，再開機就是新選的鏡頭。

■ 馬達與對焦
• 位置單位 1:1：機身位置範圍改成 0–500，和感測器一致（原廠 0–2000）。
• PID：誤差 0 立刻煞車；推力不足時，靜止起步至少給「起步推力」（預設 1040），移動中至少給「維持推力」（預設 650）。上限 5040。
  版本 26 起，累積推力和目前誤差的方向相反時會清掉，避免推過頭；這個選項有沒有勾都套用。
• 到位容許：目標和目前位置差在此範圍內就不移動。原廠 3；越小越精準，太小可能來回抖動。
  移動途中收到這種目標時，版本 25 起會先煞車再回報完成（原廠不煞車，鏡頭會繼續滑）。
• 完成回報時間：位置進入到位容許範圍，並停穩這麼多 ms，就煞車並回報完成。原廠（填 0）每 100 ms 才檢查一次是否停住，移動 10 ms 就到位也要等到 100 或 200 ms。
  建議先試 10。對焦停得不準或來回修正就調大（20–30）；想更快可試 5。
  沒到位、卡住或讀值一直跳動時，仍由原廠的 100 ms 檢查收尾，所以不會比原廠慢。掃描與 Drive 的到位判斷也會跟著變快。
  感測器在最近端與最遠端較粗（一個讀值約 1–3 單位），這兩段的容許會自動放寬到最多 ±2。
• PID 微分增益：接近目標時讓鏡頭減速的力道，原廠 800。太大會在目標附近來回震動（嗡嗡聲），甚至誤判停住、停在錯的地方；太小會衝過頭再回來。
  建議先試 300，200–400 差別不大。還有震動就往下調，會衝過頭就往上調。「PID」選項有沒有勾都套用。
• 記錄歷史修正：原廠收到不認得的指令會寫超出緩衝區；勾選後只記錄停止／移動，最多 5 筆，滿了就丟掉最舊的。建議勾選。
• 位置回報修正：0x06 回報實際位置並標記「位置有效」。建議勾選。
• Drive 0x3C／掃描 0x1F：給對比對焦用。原廠韌體停在最遠端時，A6300 的對比對焦不會動；開啟後機身改用掃描，最遠端也能對焦（實機有效，推力上限 5040）。需同時勾「記錄歷史修正」。
  掃描兩端各外加 5 個感測器單位；Drive 推力 = 上限 ÷ 2 + 速度 × 上限 ÷ 128（300–5040）。
  「Drive 推力依速度調整」取消時，Drive 用一般移動推力；「同方向接續不重新起步」取消時，每個 Drive 都重新起步。

■ 宣告的訊息 ID（訊息 0x01）
• 只能刪除，不能新增；01 一定要有。按鈕會移除宣告了但沒實作的 ID。
• 勾選光學檔或 Drive／掃描時，需要的 ID（3A 3B 3D、1F 3C）會自動加上。

■ 光學檔（0x3D／0x3A／0x3B）
• 實機 A6300、A7 IV 都看不出效果，一般不用勾。
• 每個索引只有出瞳距離、焦距、最大／最小光圈會變。0x3D 只宣告 0 號檔；0x3A 回大小 416、1 頁；0x3B 檔案版本 0x0B、型號 0x9140、全片幅，LC = [1, 848, 1008, 最大光圈, 3195, 0]。
• 對焦軸 8 點 = 伸出 0–5 mm 換算的拍攝距離；type 0 = 出瞳 × 15.6（無限遠）與（出瞳 + 5）× 15.6（最近），15.6 = 1000 ÷ 64，和 0x05 slot B 用同一個換算；type 1、2 依永諾 50 DF 的形狀（焦距限 30–70 mm）。

■ 轉接環身分（實驗用；改完請把轉接環拔下再裝）
• Lens ID pl[9..10]：EXIF 的 LensType2。0001 = LA-EA1（原廠）、0003 = LA-EA3、0007 = LA-EA5。
• 特徵碼 pl[15..18]：原廠 1A 3C 9C 79；pl[11..14] 固定 00。
• 協議版本 pl[2..3]：低位元組在前。08 01 = 1.08（原廠）、20 01 = 1.20、40 01 = 1.40；不可用 05 0C、06 0C。
• 套用組合：原廠、C563（第三方鏡頭代碼）、004E + 60 92 86 5E（第三方轉接環）。
• subtype：0 = 基本轉接環、1 = 提供鏡頭資料（原廠）、2 = 第二類轉接環（實機：機身當成手動鏡頭）、3 = 未定義。不是 1 時不可宣告 2B。
• 0x08 pl[14] bit0 = A 接環資料庫可用；pl[85] bit6 = 功能等級 3；pl[20] = 依最大光圈填銘牌光圈。
• pl[15]：01 = DT、02 = FE。pl[22]：01 = SSM、02 = SAM，可加 04 = ZA、08 = G。
• 「套用 LA-EA3」：Lens ID 0003、原廠特徵碼、subtype 1、依焦距填型號 60／70／61／67、pl[14] bit0、pl[20]，pl[15] = 00、pl[22] = 02。
• 「0x08 回原廠」：A 接環 LensType 與 0x08 各欄回原廠值；不動 Lens ID、特徵碼、版本、subtype。
• pl[13]：A1 = 原廠、20 = EA9／Viltrox、81／8C = APS-C（a9 II 上對焦範圍縮到 APS-C）；bit5 和 bit6 不可同時為 1（例如 E1）。
• 實機：改 Lens ID、特徵碼或 A 接環欄位，EXIF 會跟著變，但邊緣相位對焦點沒有變多。協議版本與 pl[13] 尚無實機結果。

■ 機身本身的限制（A6300）
• VM 15mm 的相位對焦只在畫面中央直條；換焦距較長的鏡頭範圍較寬（推測和 15mm 出瞳距離短有關）。
• 對比對焦只能選 AF-S（原廠韌體也一樣）。
'''

def write_checked(fn,data):
    """Write data to fn, read it back and compare.  Returns None, or the reason (text) why the file is not good."""
    import errno,time
    def why(e):
        if isinstance(e,PermissionError): return '檔案是唯讀、正被其他程式使用，或這個位置不允許寫入'
        if isinstance(e,FileNotFoundError): return '找不到資料夾，或檔名不正確'
        if e.errno==errno.ENOSPC: return '磁碟空間不足'
        return e.strerror or str(e)
    try:
        with open(fn,'wb') as f: f.write(data)
    except OSError as e: return why(e)
    for _ in range(5):                      # a virus scanner can hold a new file for a moment
        try:
            with open(fn,'rb') as f: return None if f.read()==data else '寫入後讀回的內容和要存的不同'
        except OSError: time.sleep(0.2)
    return '寫入後無法讀回檢查，檔案可能正被其他程式使用'
def same_file(a,b): return bool(a and b) and os.path.normcase(os.path.abspath(a))==os.path.normcase(os.path.abspath(b))

class App(tk.Tk):
    def report_callback_exception(s,exc,val,tb):
        # the exe has no console: without this an unexpected error would leave no trace
        messagebox.showerror('程式錯誤，這個動作沒有完成','%s：%s'%(exc.__name__,val))
    def __init__(s):
        super().__init__(); s.title('PRONTO V1.03 韌體編輯器　版本 %d'%c.HDR_VER); s.resizable(False,False)
        s.raw=None; s.p=None; s.orig={}; s.path=None
        s.ev=tk.IntVar(value=0)          # 0 = 1/3 檔, 1 = 1/2 檔
        s.stop=tk.BooleanVar(value=True); s.optfile=tk.BooleanVar(value=False); s.drivescan=tk.BooleanVar(value=False); s.dsspeed=tk.BooleanVar(value=True); s.dsabsorb=tk.BooleanVar(value=True); s.scanpwm=tk.StringVar(value='2500')
        s.unit=tk.BooleanVar(value=False); s.pid=tk.BooleanVar(value=False)
        s.kick=tk.StringVar(); s.creep=tk.StringVar(); s.tol=tk.StringVar(); s.donems=tk.StringVar(); s.kd=tk.StringVar(); s.fnauto=tk.BooleanVar(value=True); s.fnsnap=tk.BooleanVar(value=True); s.fnmode=tk.IntVar(value=2); s.caps=tk.StringVar(); s.rechist=tk.BooleanVar(value=True); s.posfix=tk.BooleanVar(value=True); s.start=tk.StringVar(value='8'); s.fnmin=tk.StringVar()
        top=ttk.Frame(s,padding=6); top.grid(row=0,column=0,columnspan=2,sticky='w')
        ttk.Button(top,text='匯入 BIN…',command=s.load).grid(row=0,column=0,padx=3)
        s.lbl=ttk.Label(top,text='尚未匯入'); s.lbl.grid(row=0,column=1,padx=6)
        ttk.Label(top,text='光圈類欄位刻度（全部共用）:').grid(row=0,column=2,padx=(20,3))
        ttk.Radiobutton(top,text='1/3 檔',variable=s.ev,value=0).grid(row=0,column=3)
        ttk.Radiobutton(top,text='1/2 檔',variable=s.ev,value=1).grid(row=0,column=4)
        ttk.Checkbutton(top,text='省電睡眠（相機關機或沒回應時 STOP）',variable=s.stop).grid(row=0,column=5,padx=(15,15))
        ttk.Button(top,text='另存新檔…',command=s.save).grid(row=0,column=6,padx=3)
        tb=ttk.Frame(top); tb.grid(row=1,column=0,columnspan=7,sticky='w',pady=(4,0))
        ttk.Button(tb,text='儲存設定…',command=s.save_settings).pack(side='left',padx=3)
        ttk.Button(tb,text='讀取設定…',command=s.load_settings).pack(side='left',padx=3)
        ttk.Button(tb,text='關閉',command=s.destroy).pack(side='left',padx=3)
        ttk.Label(tb,text='（設定檔 .json 存的是目前畫面上填的所有值；讀取前要先匯入 BIN）').pack(side='left',padx=6)
        g=ttk.Frame(s,padding=6); g.grid(row=1,column=0,sticky='nw')
        heads=['索引','鏡頭選擇光圈\n(f 1.0–22.6 任意值)','名稱\n(≤19 字元)','焦距 mm\n(1–255)','最大光圈\n(f 值 1.0–22.6)','最小光圈\n(f 值 1.0–22.6)','離焦比例\n(0–255)','出瞳距離 mm\n(10–273)','A 接環 LensType\n0x08 pl[34..35]']
        for j,h in enumerate(heads): ttk.Label(g,text=h,justify='center').grid(row=0,column=j,padx=3)
        s.v={k:[tk.StringVar() for _ in range(10)] for k in ('sel','name','focal','maxap','minap','defocus','xpd','atype')}
        s.slots={k:[tk.StringVar() for _ in range(10)] for k in SLOT_KEYS}
        wid={'sel':9,'name':24,'focal':8,'maxap':11,'minap':11,'defocus':9,'xpd':10,'atype':11}
        for i in range(10):
            ttk.Label(g,text=str(i)).grid(row=i+1,column=0)
            for j,k in enumerate(('sel','name','focal','maxap','minap','defocus','xpd','atype')):
                ttk.Entry(g,textvariable=s.v[k][i],width=wid[k],justify='left' if k=='name' else 'center').grid(row=i+1,column=j+1,padx=2,pady=1)
        sl=ttk.LabelFrame(s,text='每個鏡頭索引的 0x05 / 0x28 slot A、B（各 6 byte hex；空白 = 維持原值）',padding=6); sl.grid(row=1,column=1,sticky='nw',padx=6,pady=6)
        for j,h in enumerate(['索引']+list(SLOT_NAMES)): ttk.Label(sl,text=h,justify='center').grid(row=0,column=j,padx=3)
        for i in range(10):
            ttk.Label(sl,text=str(i)).grid(row=i+1,column=0)
            for j,key in enumerate(SLOT_KEYS): ttk.Entry(sl,textvariable=s.slots[key][i],width=19,justify='center').grid(row=i+1,column=j+1,padx=2,pady=1)
        bf=ttk.Frame(sl); bf.grid(row=11,column=0,columnspan=5,sticky='w',pady=3)
        ttk.Button(bf,text='全部索引填入預設值',command=s.slot_defaults).pack(side='left')
        ttk.Button(bf,text='依出瞳距離算 0x05 slot B',command=s.slotb_auto).pack(side='left',padx=4)
        ttk.Label(bf,text='　預設：0x05 A = 00×6；0x05 B = 26 E1 F6 F6 F6 F5；0x28 A = 00×6；0x28 B = D1 D0 D5 E8 E9 EF').pack(side='left')
        r=ttk.Frame(s,padding=6); r.grid(row=2,column=0,sticky='nw')
        nf=ttk.Frame(s,padding=6); nf.grid(row=2,column=1,sticky='new')
        ttk.Checkbutton(r,text='Fn 選鏡頭時回報的光圈範圍，自動取自上表「鏡頭選擇光圈」的最寬～最窄',variable=s.fnauto).grid(row=2,column=0,columnspan=11,sticky='w')
        ttk.Label(r,text='Fn 選鏡頭時回報光圈的方式:').grid(row=7,column=0,sticky='w')
        ttk.Radiobutton(r,text='不處理（機身要求什麼就回報什麼）',variable=s.fnmode,value=0).grid(row=7,column=1,columnspan=10,sticky='w')
        ttk.Radiobutton(r,text='改成最接近的設定值',variable=s.fnmode,value=1).grid(row=8,column=1,columnspan=10,sticky='w')
        ttk.Radiobutton(r,text='每撥一格跳到相鄰的設定值（機身採用回報值時使用）',variable=s.fnmode,value=2).grid(row=9,column=1,columnspan=10,sticky='w')
        ttk.Label(r,text='連續刻度填入：起始光圈 f').grid(row=10,column=0,sticky='w')
        ttk.Entry(r,textvariable=s.start,width=6,justify='center').grid(row=10,column=1,columnspan=2)
        ttk.Button(r,text='依上方刻度（1/3 或 1/2 檔）填入 10 格連續光圈',command=s.fill_consecutive).grid(row=10,column=3,columnspan=8,sticky='w')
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
        ttk.Checkbutton(r,text='光學檔：宣告並回覆 0x3D／0x3A／0x3B（每個索引用上表的出瞳距離、最大／最小光圈、焦距；實機看不出效果）',variable=s.optfile).grid(row=19,column=0,columnspan=11,sticky='w')
        df=ttk.Frame(r); df.grid(row=20,column=0,columnspan=11,sticky='w')
        ttk.Checkbutton(df,text='Drive 0x3C／掃描 0x1F：宣告並處理（需同時勾選「記錄歷史修正」）',variable=s.drivescan).pack(side='left')
        ttk.Label(df,text='　掃描推力上限（300–5040）:').pack(side='left')
        ttk.Entry(df,textvariable=s.scanpwm,width=7,justify='center').pack(side='left')
        idf=ttk.LabelFrame(nf,text='轉接環身分（空白 = 維持原值）',padding=4); idf.pack(side='bottom',anchor='w',pady=(8,0))
        s.lensid=tk.StringVar(); s.fam07=tk.StringVar()
        ttk.Label(idf,text='0x07 Lens ID pl[9..10]（hex，例 0001 = LA-EA1、0003 = LA-EA3、0007 = LA-EA5）:').grid(row=0,column=0,sticky='w')
        ttk.Entry(idf,textvariable=s.lensid,width=8,justify='center').grid(row=0,column=1,padx=3,sticky='w')
        ttk.Label(idf,text='0x07 特徵碼 pl[15..18]（4 byte hex；pl[11..14] 固定 00）:').grid(row=1,column=0,sticky='w')
        ttk.Entry(idf,textvariable=s.fam07,width=14,justify='center').grid(row=1,column=1,padx=3,sticky='w')
        PROTOS=('08 01 = 1.08（原廠）','20 01 = 1.20','40 01 = 1.40')
        s.proto=tk.StringVar(value=PROTOS[0]); s.PROTOS=PROTOS
        ttk.Label(idf,text='0x07 協議版本 pl[2..3]（2 byte hex，低位元組在前）:').grid(row=2,column=0,sticky='w')
        ttk.Combobox(idf,textvariable=s.proto,values=PROTOS,width=18,justify='center').grid(row=2,column=1,padx=3,sticky='w')
        pr=ttk.Frame(idf); pr.grid(row=3,column=0,columnspan=2,sticky='w',pady=(2,0))
        ttk.Label(pr,text='套用組合：').pack(side='left')
        for t,lid,fam in (('原廠 0001+1A3C9C79',0x0001,'1A 3C 9C 79'),('C563+1A3C9C79',0xC563,'1A 3C 9C 79'),('004E+6092865E',0x004E,'60 92 86 5E')):
            ttk.Button(pr,text=t,command=lambda lid=lid,fam=fam:(s.lensid.set('%04X'%lid),s.fam07.set(fam))).pack(side='left',padx=2)
        SUBS=('0 = 基本轉接環（type 1）','1 = 提供鏡頭資料（type 5，原廠）','2 = 第二類轉接環（type 2）','3 = 未定義')
        s.subtype=tk.StringVar(value=SUBS[1]); s.SUBS=SUBS
        sb=ttk.Frame(idf); sb.grid(row=4,column=0,columnspan=2,sticky='w',pady=(3,0))
        ttk.Label(sb,text='subtype（0x09 pl[0]、0x05 pl[59] 低 2 位元同步）:').pack(side='left')
        ttk.Combobox(sb,textvariable=s.subtype,values=SUBS,state='readonly',width=30).pack(side='left',padx=3)
        s.lib14=tk.BooleanVar(); s.fl85=tk.BooleanVar(); s.ap20=tk.BooleanVar(); s.pl15=tk.StringVar(); s.pl22=tk.StringVar()
        d8=ttk.Frame(idf); d8.grid(row=5,column=0,columnspan=2,sticky='w',pady=(4,0))
        ttk.Label(d8,text='0x08：').pack(side='left')
        ttk.Checkbutton(d8,text='pl[14] bit0 資料庫可用',variable=s.lib14).pack(side='left')
        ttk.Checkbutton(d8,text='pl[85] bit6 功能等級 3',variable=s.fl85).pack(side='left',padx=6)
        ttk.Checkbutton(d8,text='pl[20] 依最大光圈填',variable=s.ap20).pack(side='left')
        d9=ttk.Frame(idf); d9.grid(row=6,column=0,columnspan=2,sticky='w',pady=(2,0))
        ttk.Label(d9,text='Lens Spec pl[15]（01 DT、02 FE）:').pack(side='left')
        ttk.Entry(d9,textvariable=s.pl15,width=4,justify='center').pack(side='left')
        ttk.Label(d9,text='　pl[22]（01 SSM、02 SAM、+04 ZA、+08 G）:').pack(side='left')
        ttk.Entry(d9,textvariable=s.pl22,width=4,justify='center').pack(side='left')
        d10=ttk.Frame(idf); d10.grid(row=7,column=0,columnspan=2,sticky='w',pady=(3,0))
        ttk.Button(d10,text='套用 LA-EA3 + A 接環鏡頭（依焦距填型號）',command=s.la_ea3).pack(side='left')
        ttk.Button(d10,text='0x08 回原廠',command=s.d08_stock).pack(side='left',padx=4)
        PL13S=('A1 = 原廠','20 = EA9／Viltrox','81 = APS-C 永諾','8C = APS-C SELP1650')
        s.pl13=tk.StringVar(value=PL13S[0]); s.PL13S=PL13S
        ttk.Label(d10,text='　pl[13]:').pack(side='left')
        ttk.Combobox(d10,textvariable=s.pl13,values=PL13S,width=22).pack(side='left',padx=3)
        df2=ttk.Frame(r); df2.grid(row=21,column=0,columnspan=11,sticky='w')
        ttk.Label(df2,text='　　').pack(side='left')
        ttk.Checkbutton(df2,text='Drive 推力依速度調整（取消 = 用一般移動推力）',variable=s.dsspeed).pack(side='left')
        ttk.Checkbutton(df2,text='　同方向 Drive 接續不重新起步（取消 = 每個 Drive 都重新起步）',variable=s.dsabsorb).pack(side='left')
        ttk.Checkbutton(r,text='位置回報修正：0x06 的「目前位置」pl[20..21] 同步實際位置，並把「位置有效」旗標 pl[6] 設為 0x10（與其他轉接環一致）',variable=s.posfix).grid(row=18,column=0,columnspan=11,sticky='w')
        tf=ttk.Frame(r); tf.grid(row=6,column=0,columnspan=11,sticky='w')
        ttk.Label(tf,text='到位容許 ±（感測器單位 0–50，原廠 3；移動目標與目前位置差在此範圍內就不移動）:').grid(row=0,column=0,sticky='w')
        ttk.Entry(tf,textvariable=s.tol,width=5,justify='center').grid(row=0,column=1,padx=4)
        ttk.Label(tf,text='完成回報時間 ms（到位並停穩這麼久就回報完成；1–100，建議先試 10；0 = 原廠方式）:').grid(row=1,column=0,sticky='w')
        ttk.Entry(tf,textvariable=s.donems,width=5,justify='center').grid(row=1,column=1,padx=4,pady=1)
        ttk.Label(tf,text='PID 微分增益（0–%d，原廠 %d；太大會在目標附近震動，建議先試 300；沒勾 PID 也有效）:'%(c.KD_MAX,c.STOCK_KD)).grid(row=2,column=0,sticky='w')
        ttk.Entry(tf,textvariable=s.kd,width=5,justify='center').grid(row=2,column=1,padx=4,pady=1)
        hf=ttk.LabelFrame(nf,text='說明（可捲動）',padding=4); hf.pack(side='top',fill='x')
        ttk.Button(hf,text='放大說明',command=s.help_window).pack(side='top',anchor='w',pady=(0,3))
        s.help_box(hf,height=10).pack(fill='both',expand=True)
    def help_box(s,parent,height):
        f=ttk.Frame(parent)
        t=tk.Text(f,width=40,height=height,wrap='char',font='TkDefaultFont',relief='flat',padx=6,pady=4)
        sc=ttk.Scrollbar(f,orient='vertical',command=t.yview); t.config(yscrollcommand=sc.set)
        sc.pack(side='right',fill='y'); t.pack(side='left',fill='both',expand=True)
        bold=tkfont.nametofont('TkDefaultFont').copy(); bold.configure(weight='bold'); t.bold=bold
        t.tag_configure('h',font=bold,spacing1=6); t.tag_configure('b',lmargin2=12); t.tag_configure('c',lmargin1=12,lmargin2=12)
        for line in HELP.splitlines():
            t.insert('end',line.strip()+'\n' if line.startswith('  ') else line+'\n','h' if line.startswith('■') else 'c' if line.startswith('  ') else 'b')
        t.config(state='disabled')
        return f
    def help_window(s):
        w=getattr(s,'helpwin',None)
        if w is not None and w.winfo_exists(): w.lift(); return
        w=s.helpwin=tk.Toplevel(s); w.title('說明'); w.geometry('900x700')
        s.help_box(w,height=30).pack(fill='both',expand=True)
    # ---- helpers ----
    def fill(s,p):
        stock=not p['ver']              # an imported stock file starts with the recommended switches on
        ev=p['ev']; s.ev.set(0 if ev==0.3 else 1); s.stop.set(True if stock else p['stop'])
        s.unit.set(p['unit']); s.pid.set(p['pid']); s.rechist.set(True if stock else p['rechist']); s.posfix.set(True if stock else p['posfix']); s.caps.set(','.join('%02X'%i for i in p['caps'])); s.kick.set(str(p['kick'])); s.tol.set(str(p['tol'])); s.donems.set(str(p['donems'])); s.kd.set(str(p['kd'])); s.creep.set(str(p['creep']))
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
        for i in range(10): s.v['atype'][i].set(str(p['atype'][i]))
        s.lib14.set(p['lib14']); s.fl85.set(p['fl85']); s.ap20.set(p['ap20']); s.pl15.set('%02X'%p['pl15']); s.pl22.set('%02X'%p['pl22'])
        s.subtype.set(s.SUBS[p.get('subtype',1)]); s.lensid.set('%04X'%p['lensid']); s.fam07.set(' '.join('%02X'%b for b in p['fam07']))
        s.proto.set(s.proto_text(p['proto'])); s.pl13.set(s.pl13_text(p['pl13']))
        s.optfile.set(p['optfile']); s.drivescan.set(p['drivescan']); s.dsspeed.set(p.get('dsspeed',True)); s.dsabsorb.set(p.get('dsabsorb',True)); s.scanpwm.set(str(p['scanpwm'])); s.fnauto.set(True if stock else p['fnauto']); s.fnmode.set(2 if stock or p['fnstep'] else (1 if p['fnsnap'] else 0))
    def proto_text(s,v):
        h='%02X %02X'%(v&0xFF,v>>8)
        for t in s.PROTOS:
            if t.startswith(h): return t
        return h
    def pl13_text(s,v):
        h='%02X'%v
        for t in s.PL13S:
            if t.startswith(h): return t
        return h
    def la_ea3(s):
        # A-mount SAM/SSM lenses (ExifTool LensType): 60 Distagon 24/2 ZA SSM, 70 Planar 50/1.4 ZA SSM, 61 85/2.8 SAM, 67 70-200/2.8 G SSM II
        s.lensid.set('0003'); s.fam07.set('1A 3C 9C 79'); s.subtype.set(s.SUBS[1])
        for i in range(10):
            try: f=int(s.v['focal'][i].get())
            except Exception: f=50
            s.v['atype'][i].set(str(60 if f<=35 else 70 if f<=60 else 61 if f<=100 else 67))
        s.lib14.set(True); s.ap20.set(True); s.fl85.set(False); s.pl15.set('00'); s.pl22.set('02')
    def d08_stock(s):
        for i in range(10): s.v['atype'][i].set(str(c.STOCK_ATYPE))
        s.pl13.set(s.PL13S[0])
        s.lib14.set(False); s.fl85.set(False); s.ap20.set(False); s.pl15.set('%02X'%c.STOCK_PL15); s.pl22.set('%02X'%c.STOCK_PL22)
    def fill_consecutive(s):
        import unicodedata
        try: f=float(unicodedata.normalize('NFKC',s.start.get()).strip().lower().lstrip('f/').replace(',','.'))
        except Exception: messagebox.showwarning('欄位不合規定','起始光圈必須是 f 值數字'); return
        ev=0.3 if s.ev.get()==0 else 0.5; nom=c.nominal(ev); k0=c.snap_grid(max(1.0,min(22.0,f)),ev)
        if k0+10>len(nom): messagebox.showwarning('超出範圍','從 f/%g 起連續 10 格會超過 f/22，請把起始光圈調寬一點'%nom[k0]); return
        for i in range(10): s.v['sel'][i].set('%g'%nom[k0+i])
    def slotb_auto(s):
        bad=[]; low=[]
        for i in range(10):
            try:
                x=float(s.v['xpd'][i].get().replace(',','.'))
                if not 10<=x<=273: raise ValueError
            except Exception: bad.append(str(i)); continue
            r=c.slotb_from_pupil(x); s.slots['s05B'][i].set(' '.join('%02X'%b for b in r))
            if r[0]<0x20: low.append(str(i))
        msg='已依「64 ÷ 出瞳距離」填入 0x05 slot B（平的曲線）。0x28 slot B（type 1，機身忽略）不變。'
        if low: msg+='\n索引 '+'、'.join(low)+' 的出瞳距離在 32 mm 以下，第 1 個 byte 是 1 開頭（見說明）。'
        if bad: msg+='\n索引 '+'、'.join(bad)+' 的出瞳距離不合規定，沒有填。'
        messagebox.showinfo('0x05 slot B',msg)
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
        s.raw=raw; s.p=p; s.path=fn; s.fill(p); s.lbl.config(text='%s（%s）'%(os.path.basename(fn),'版本 %d'%p['ver'] if p['ver'] else '原廠'))
        if p.get('foreign'): messagebox.showwarning('有不認得的修改','這個檔案的原廠程式區，和原廠 V1.03 有本工具不認得的差異（不是本工具產生的修改）。\n\n存檔時這些差異會原樣保留；如果不確定來源，請改匯入原廠 BIN。')
    def collect(s):
        """read all fields -> params; blank = keep original; raise ValueError on bad input"""
        if s.p is None: raise ValueError('請先匯入 BIN')
        p={k:(list(v) if isinstance(v,list) else v) for k,v in s.p.items()}
        ev=0.3 if s.ev.get()==0 else 0.5; p['ev']=ev; p['stop']=s.stop.get(); p['optfile']=s.optfile.get(); p['drivescan']=s.drivescan.get(); p['dsspeed']=s.dsspeed.get(); p['dsabsorb']=s.dsabsorb.get(); p['unit']=s.unit.get(); p['pid']=s.pid.get(); p['rechist']=s.rechist.get(); p['posfix']=s.posfix.get();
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
        if s.donems.get().strip(): p['donems']=num(s.donems.get(),0,100,'完成回報時間')
        if s.kd.get().strip(): p['kd']=num(s.kd.get(),0,c.KD_MAX,'PID 微分增益')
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
        t=s.lensid.get().strip()
        if t: p['lensid']=num(t[2:] if t.lower().startswith('0x') else t,0,0xFFFF,'0x07 Lens ID',16)
        t=s.fam07.get().strip()
        if t:
            parts=[x for x in _re.split(r'[\s,]+',t) if x]
            if len(parts)!=4: raise ValueError('0x07 pl[15..18] 需要剛好 4 個 byte（hex，例如 1A 3C 9C 79），目前是 %d 個'%len(parts))
            p['fam07']=[num(x,0,255,'0x07 pl[15..18] 的 byte',16) for x in parts]
        t=s.proto.get().split('=')[0].strip()
        if t:
            parts=[x for x in _re.split(r'[\s,]+',t) if x]
            if len(parts)!=2: raise ValueError('0x07 pl[2..3] 需要剛好 2 個 byte（hex，低位元組在前，例如 20 01），目前是 %d 個'%len(parts))
            lo,hi=[num(x,0,255,'0x07 pl[2..3] 的 byte',16) for x in parts]; p['proto']=lo|hi<<8
        t=s.pl13.get().split('=')[0].strip()
        if t: p['pl13']=num(t[2:] if t.lower().startswith('0x') else t,0,255,'0x08 pl[13]',16)
        p['subtype']=int(s.subtype.get()[0])
        for i in range(10):
            t=s.v['atype'][i].get().strip()
            if t: p['atype'][i]=num(t,0,65535,'索引%d A 接環 LensType'%i)
        for k,w in (('pl15','0x08 pl[15]'),('pl22','0x08 pl[22]')):
            t=getattr(s,k).get().strip()
            if t: p[k]=num(t,0,255,w,16)
        p['lib14']=s.lib14.get(); p['fl85']=s.fl85.get(); p['ap20']=s.ap20.get()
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
        why=write_checked(fn,out); path=os.path.normpath(fn)
        if why:
            messagebox.showerror('存檔失敗','BIN 沒有存成功：\n%s\n\n原因：%s。\n\n請不要刷入這個檔案，內容可能是舊的或不完整。請換一個檔名或資料夾再存一次。'%(path,why)); return
        messagebox.showinfo('完成','已另存，讀回比對正確：\n%s\n\n%d bytes，版本 %d，省電睡眠：%s\n%s刷入前請先備份原廠韌體。'%(path,len(out),c.HDR_VER,'開' if p['stop'] else '關','' if same_file(fn,s.path) else '原檔沒有被修改。'))
    SKIP_KEYS=('foreign',)
    def save_settings(s):
        try: p=s.collect()
        except ValueError as e:
            messagebox.showwarning('欄位不合規定，未儲存設定',str(e)); return
        fn=filedialog.asksaveasfilename(title='儲存設定',defaultextension='.json',filetypes=[('設定檔','*.json')])
        if not fn: return
        d={k:v for k,v in p.items() if k not in s.SKIP_KEYS}; d['ver']=c.HDR_VER; d['_tool']='PRONTO V1.03 editor settings'
        why=write_checked(fn,json.dumps(d,ensure_ascii=False,indent=1).encode('utf-8'))
        if why:
            messagebox.showerror('存檔失敗','設定沒有存成功：\n%s\n\n原因：%s。\n\n請換一個檔名或資料夾再存一次。'%(os.path.normpath(fn),why)); return
        messagebox.showinfo('完成','已儲存設定：%s'%os.path.basename(fn))
    def load_settings(s):
        if s.p is None:
            messagebox.showwarning('請先匯入 BIN','設定要套用在一個匯入的 BIN 上，請先匯入原廠 BIN（或本工具產生的檔案）。'); return
        fn=filedialog.askopenfilename(title='讀取設定',filetypes=[('設定檔','*.json'),('All','*.*')])
        if not fn: return
        try:
            with open(fn,encoding='utf-8') as f: d=json.load(f)
            if d.get('_tool')!='PRONTO V1.03 editor settings': raise ValueError('不是本工具的設定檔')
            p=dict(s.p); p.update({k:v for k,v in d.items() if k in p and k not in s.SKIP_KEYS}); p['ver']=c.HDR_VER
            c.validate(dict(p))
        except Exception as e:
            messagebox.showerror('讀取失敗',str(e)); return
        s.p=p; s.fill(p)
        messagebox.showinfo('完成','已讀取設定：%s\n畫面上的值已換成設定檔的內容，按「另存新檔」才會產生 BIN。'%os.path.basename(fn))
if __name__=='__main__':
    App().mainloop()
