# -*- coding: utf-8 -*-
"""PRONTO V1.03 韌體編輯器 (Windows / tkinter).  匯入 BIN -> 修改欄位 -> 另存新檔。
空白欄位 = 維持匯入 BIN 裡的原值；任何欄位超出範圍會提醒並且不產生 BIN。"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, font as tkfont
import os, json
import pronto_core as c
PD_WAYS=('相位優先','對比優先')
SLOT_KEYS=('s05A','s05B','s28A','s28B')
SLOT_NAMES=('0x05 slot A','0x05 slot B','0x28 slot A','0x28 slot B')
SLOT_DEFAULTS={'s05A':c.DEF05A,'s05B':c.DEF05B,'s28A':c.DEF28A,'s28B':c.DEF28B}
DECL=('轉接環','轉接環，上面是全片幅鏡頭','原生 E 接環鏡頭')            # what the adapter says it is (0, 1, 2)
OPT_FILES=('原本的（光圈照上表）','比照 EA9（光圈自己選）')              # layout of the optical file
EA_TAB='依上表'
EA_MAXS=(EA_TAB,'1.0','1.1','1.2','1.4','1.6','1.8','2','2.2','2.5','2.8','3.2','3.5','4','4.5','5','5.6','6.3','7.1','8')
EA_MINS=(EA_TAB,'8','9','10','11','13','14','16','18','20','22','25','29','32')
LENS_IDS=('0001 = LA-EA1（原廠）','0003 = LA-EA3','0007 = LA-EA5','C563 = 第三方鏡頭','004E = 第三方轉接環')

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
• 螢幕放不下整個視窗時，會出現捲軸，也可以用滑鼠滾輪；按住 Shift 滾動是左右移動（版本 57 起）。

■ 鏡頭表（索引 0–9）
• 鏡頭選擇光圈：開機時按住 Fn，在相機上撥到這個光圈值再拍一張，就選到該索引。可填 f/1.0–22.6 任意值，10 格不可重複；機身送來的光圈對應到最接近的一格。更新韌體後要重新選一次鏡頭。
• 名稱：EXIF 的鏡頭名稱，最多 19 個英數字元。
• 焦距：EXIF 焦距，也寫在送給機身的鏡頭資料裡。
• 最大／最小光圈：回報給機身的光圈範圍（M 鏡頭實際光圈仍由光圈環決定）。
• 離焦比例：一個離焦單位等於幾個機身位置單位（0x06 pl[13]）。機身用它把「差幾個離焦單位」換算成鏡頭要去的位置。依鏡頭實際的最大光圈填：
  勾「位置單位 1:1」：f/4.5 填 5、f/3.5 填 4、f/2.8 填 3、f/2 填 2、f/1.4 填 2。
  不勾：f/4.5 填 22、f/3.5 填 17、f/2.8 填 14、f/2 填 10、f/1.4 填 7。
  這些是由 VM 15mm f/4.5 的實測值換算的（一個離焦單位 = f 值 × 0.0124 mm），其他鏡頭還沒有驗證。太大會來回停不下來，太小只是多修正幾次，不確定時填小一點。
  勾「新對焦程序」時，這一欄換成「離焦單位 mm」，見「新對焦程序」。原來的離焦比例會保留。
• 出瞳距離：對焦在無限遠時，出瞳到感光元件的距離。只用於「算 0x05 slot B」按鈕和光學檔。匯入原廠時帶入的值只是依焦距給的通用值，請改成鏡頭實際值（同焦距的鏡頭，出瞳也可能差很多）。
• A 接環 LensType：0x08 pl[34..35]，原廠 61340（EF9C），見「轉接環，上面是全片幅鏡頭」。

■ 光學 slot（每個索引 4 組，hex）
• 0x05 每一幀送出；0x28 在拍照時由機身讀取。
• slot A：周邊減光（暗角）補償曲線，00×6 = 不補償。
• 0x05 slot B：數值 = 64 ÷ 出瞳距離（mm），和焦距無關。前 2 byte 是最外圈（像高 14.2 mm）的值，第 1 byte 代表出瞳的範圍：23 = 64–85 mm、24 = 51–64、25 = 43–51、26 = 37–43、27 = 32–37、14 = 26–32、15 = 21–26。
  後 4 byte 是往中心（11.4、8.5、5.7、2.8 mm）依序扣掉的差值，有正負號：00 = 整個畫面同一值；正值 = 越靠中心數值越小（出瞳越長）。
• 0x05 光學數值回報長度（版本 58 起可以選）：
  105 bytes：slot A、slot B 各送 6 個值，最外面是像高 14.2 mm（大約 APS-C 的角落）。
  117 bytes：各送 9 個值，多出來的 3 個依序是像高 21.3、19.9、17.0 mm（全片幅的角落到 14.2 mm 之間）。
  不管選哪一個，0x05 的兩組都可以填 6 個或 9 個 byte。選 105 時只送前 6 個，後 3 個存在檔案裡，以後改選 117 就會送。選 117 但只填 6 個時，後 3 個送 00，意思是 14.2 mm 以外都和 14.2 mm 的值相同。
  後 3 個是往外一步一步加上去的差值：第 9 個 = 17.0 減 14.2 mm 的值，第 8 個 = 19.9 減 17.0，第 7 個 = 21.3 減 19.9。
  9 個一組時，第 1、2 個 byte 可能和 6 個一組的寫法不同（例如 27 34 和 13 9A，是同一個值），所以要整組一起貼。PRONTO_Measure 的「0x05 slot B（9 bytes）」可以整組貼上。
  9 個一組的第 1 個 byte 常是 1 開頭。改回轉接環時，建議換成 6 個一組、2 開頭的寫法（「9 個換成 6 個」會這樣換；原因見下面 1 開頭的說明）。
  預設：新對焦程序是 117（和版本 57 相同），其他都是 105。
  填的數量不對，或有不是 hex 的字時，那一格會變紅，表下面會寫原因，而且不能存檔。數量正確但算不出出瞳距離時，表下面會用橘色提醒，仍可存檔。
  選 105 又填 9 個時，表下面會出現「9 個換成 6 個」：換成 2 開頭的 6 個，數值相同，切回 117 時恢復成 9 個。原生模式不用換；轉接環建議換。
  數量都正確時，表下面會把點選的那一列 0x05 slot B 換算成出瞳距離，可以和量到的值比對，確認沒有貼錯。
  A6300 等舊機身在新對焦程序裡固定送 105。
  選 117 時，0x08 pl[13] 的 bit5、bit6 會自動變成 1（例如 A1 變成 E1），機身看到才會收 117；拍照時機身改用 0x35 問光學值（105 時是 0x28），兩種都會回覆。
  新對焦程序選 105 時，要勾「省電睡眠」。轉接環選 117 時，subtype 要是 1；文件只確認機身會收，沒有確認會用到多的 3 個值，也還沒有實機結果。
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
  匯入原廠 BIN 時是「不處理」（版本 56 以前是「每撥一格跳到相鄰的設定值」；相機的光圈刻度是 1/2 檔時，它有時會選到隔壁的鏡頭）。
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
  建議 650（實機：600 以下會前後震盪，650 以上正常；以前寫的 300 只是模擬的結果）。停住前嗡嗡震動就往下調，會衝過頭或前後震盪就往上調。「PID」選項有沒有勾都套用。
  勾了「精準停止」或「加強對焦穩定度」時，一般的移動不用這個值，只有 Drive、走到兩端、Fn 等動作會用到。
• 記錄歷史修正：原廠收到不認得的指令會寫超出緩衝區；勾選後只記錄停止／移動，最多 5 筆，滿了就丟掉最舊的。建議勾選。
• 位置回報修正：0x06 回報實際位置並標記「位置有效」。建議勾選。
• Drive 0x3C／掃描 0x1F：給對比對焦用。原廠韌體停在最遠端時，A6300 的對比對焦不會動；開啟後機身改用掃描，最遠端也能對焦（實機有效，推力上限 5040）。需同時勾「記錄歷史修正」。
  掃描兩端各外加 5 個感測器單位；Drive 推力 = 上限 ÷ 2 + 速度 × 上限 ÷ 128（300–5040）。
  「Drive 推力依速度調整」取消時，Drive 用一般移動推力；「同方向接續不重新起步」取消時，每個 Drive 都重新起步。

■ 宣告成（視窗上方，三選一）
• 轉接環：原本的身分和對焦程序，和以前完全相同。
• 轉接環，上面是全片幅鏡頭（版本 41 起）：只改身分，對焦程序和「轉接環」相同。
• 原生 E 接環鏡頭（版本 30 起）：身分和對焦程序一起換成原生鏡頭的。
• 選了之後，用不到或必須固定的欄位會變灰。灰色欄位的值會保留。換回原來的宣告時，自動改過的欄位會回到原來的值；剛匯入的 BIN 沒有原來的值，身分會回到原廠值。
• 每種宣告會記住自己選過的值，例如 A 接環 LensType、pl[85] bit6、光學檔。切換再切回來時不會變（版本 57 起；匯入別的檔案後重新開始）。
• 刷入後請把轉接環拔下再裝，讓機身重新讀取身分。不適合時匯入這個 BIN，改選別的再存一次即可。

■ 轉接環，上面是全片幅鏡頭（版本 41 起）
• 原廠送給機身的身分是 LA-EA1（0001）加 DT 鏡頭（pl[15] = 01），兩個都是 APS-C 用的。這裡改成 LA-EA3 或 LA-EA5，加上全片幅的 A 接環鏡頭。
• 自動填好並鎖住：特徵碼 1A 3C 9C 79、subtype 1、pl[14] bit0、pl[20] 依最大光圈、pl[15] = 00、pl[22] = 02、pl[13] = A1。
• 可以改：Lens ID（LA-EA3 或 LA-EA5）、A 接環 LensType、協議版本、pl[85] bit6。
• A 接環 LensType 依焦距自動填：35 mm 以下 60（24/2 ZA）、60 mm 以下 70（50/1.4 ZA）、100 mm 以下 61（85/2.8）、更長 67（70-200/2.8 G）。改了焦距後，按「依焦距填 A 接環型號」重填。DT（APS-C）鏡頭的型號會被擋下，不能存檔。
• 想用原廠的 LensType 時，按「填原廠型號」，10 個索引都填回 61340，其他身分欄位不變（版本 55 起，這樣也可以存檔）。
• 實機（VM 15mm）：A6300、A7 IV 的對焦都正常，但相位對焦還是只有畫面中央的長條對得準，沒有因為改身分變大；A7 IV 沒有黑框；A6300 的 EXIF 變成全片幅鏡頭。
• 機身可能把那支 A 接環鏡頭的機內補償（變形、周邊亮度）套到照片上；照片看起來不對時，把相機的鏡頭補償關掉。

■ 宣告成原生 E 接環鏡頭（版本 30 起）
• 改的宣告：0x07 pl[0] 02 → 01、0x08 pl[9] 02 → 01、0x05 pl[59] 01 → 00。Lens ID 不變，仍用「轉接環身分」裡填的值。
• 自動勾選 Drive／掃描、記錄歷史修正、位置回報修正（必要，會鎖住）和光學檔，並移除未實作的訊息 ID。換成別的宣告時，這些選項會回到原來的狀態。
• 變灰的身分欄位：subtype、A 接環 LensType、pl[14] bit0、pl[85] bit6、pl[20]，機身只對轉接環看這些。勾了「新對焦程序」時，pl[13]、pl[15]、pl[22] 也會變灰，因為整份 0x08 換成 EA9 的內容。
• 原生對焦程序和轉接環的差別：
  移動：分辨位置、距離、相對位置、相對離焦量四種指令。相對離焦量會乘上「離焦比例」。
  連續對焦：同方向的相對移動會從還沒走完的目標往上加，馬達不重新起步。
  完成回覆：只回最新的指令，停止回 1C 01。
  掃描：依機身指定的速度移動（單位是每個畫面走多少）。
  掃描改成同方向的 Drive 時，馬達不停下來。
  狀態：靜止和移動中的旗標會回報給機身。
• 光圈範圍：原生鏡頭的光圈範圍，機身只在裝上轉接環時從 0x08 讀一次。所以平常也會宣告成「鏡頭的範圍＋Fn 選鏡頭的範圍」，按 Fn 開機時轉盤才撥得到選擇光圈。平常拍照時，轉盤也能撥到鏡頭實際沒有的光圈；M 鏡頭的實際光圈仍由光圈環決定。EXIF 的鏡頭規格最大光圈也會是放寬後的值。
• 調整出瞳距離：改完「出瞳距離」後，光學檔會自動跟著變，0x05 slot B 要再按一次「依出瞳距離算 0x05 slot B」。只想改其中一個來比較時，直接改 slot B 欄位即可。
• 沒勾「新對焦程序」時，離焦比例會影響對焦和掃描速度，太大時鏡頭會來回移動停不下來。填法見「鏡頭表」的離焦比例；還在來回就改小。
• 「掃描依機身指定的速度」「相對移動從目前位置算起」「位置回報比照 EA9」和版本 36 的「精準停止」已併入「新對焦程序」，不再單獨提供。
• 到位容許建議 0–1：機身常送 1–5 單位的小步，小於容許的移動不會動。
• 實機：A6300 不能自選相位或對比對焦（EA9 的原生模式也一樣）。沒勾「新對焦程序」時，A6300 的畫面邊緣比轉接環模式難對到焦，A7 IV 的畫面邊緣會一直來回，建議勾選。

■ 精準停止，停住後位置固定（版本 40 起；轉接環和原生模式都能用，預設不勾）
• 從新對焦程序拆出來的一部分。機身要鏡頭移到某個位置時：快到位就提早煞車，再用短脈衝補到位；停住後，回報給機身的位置固定不跳動。
• 只影響移動指令和位置讀取。掃描、Drive、走到最近端／最遠端、Fn、關機收回，仍照「馬達與對焦」各欄的設定。
• 勾選時，移動指令不使用起步推力、維持推力、PID 微分增益、完成回報時間。到位容許仍然有效，建議 0–1。
• 停得比較準，但每次移動要多花一點時間補到位（模擬約多 0.1 秒）。
• 停止控制的參數是用一支轉接環量出來的，別支可能停得沒那麼準。實機：A6300 的轉接環模式可用，每次移動會慢一點。

■ 三個容許和「先嚴後寬」（版本 59 起）
• 到位容許：出發前看。要走的距離在這個範圍內就不出發。單位 0.01 mm。
• 停止容許：走完時看。誤差在 ±0.025 mm 以內就算到位，不再用短脈衝補。只有「精準停止」和「新對焦程序」有。
• 連續對焦容許：只有「新對焦程序」的 AF-C 有。鏡頭停著時，機身要求的修正在這個範圍內就不理會。單位 0.01 mm。
• 停止容許先嚴後寬（預設不勾，不勾時動作和版本 58 相同；實機測試沒問題）：快到目標時馬達一直小聲地響，表示差一點點、一直在補。
  勾選後，前 3 次短脈衝仍照 ±0.025 mm，還不到位才放寬到右邊填的值（0.03–0.075 mm，每級 0.0025，建議 0.04）。機身只微調目標時，補的次數和 0.5–0.6 秒的時限繼續算，不重來。
  放寬的值會依鏡頭的最大光圈限制在 f 值 × 0.015 mm（f/2.8 是 0.04、f/4 是 0.06）；最大光圈比 f/2.8 大的鏡頭不放寬。所以最大光圈要填對。
  只減少補位的聲音。掃描的聲音、兩個位置之間來回，不會因此消失。
  放寬後停的位置可能差一點，對焦框容易變白。選了相位或對比優先之後，實機不勾也沒有長響，所以可以不勾。
• 關係：到位容許 ≤ 停止容許（0.025，所以填 0–2）；連續對焦容許 > 停止容許（有放寬時，比放寬後的值大）。
  關係不對時，鏡頭表下面會用橘色寫出要改成多少，按「照建議改」就會填好。存檔時也會再問一次，仍可照原來的值存。連續對焦容許建議是停止容許的 1.5 倍：0.025 填 4，0.04 填 6。

■ 相位優先／對比優先（版本 60、61 起；只有「新對焦程序」的 AF-C，預設不勾，不勾時動作和版本 59 相同）
• 用在：畫面邊緣的 AF-C，鏡頭在兩個位置之間不停來回，或停住後對焦框變白色。可能是相位對焦和對比對焦找到的位置不同，機身輪流叫鏡頭去這兩個地方。
• 對比優先：停在對比對焦確認過的位置，不理會範圍內的相位移動。停在哪裡由畫面清不清楚決定。
• 相位優先：照機身的相位移動走，然後停在那裡。之後對比對焦的掃描位置離那裡在範圍內，就不搬過去，只定時確認。
• 實機（ZM 18mm f/4，原生 AF-C）：兩種都有效，使用者覺得對比優先比較準。
  設定是對比優先、範圍 0.05、維持 1 秒，連續對焦容許 3，「停止容許先嚴後寬」不勾：不對焦在畫面最邊緣時，白框基本沒有。
• 白框多半是差一點點：連續對焦容許太大，或停止容許放寬，最後的小修正就不做了。所以選了相位或對比優先時，「停止容許先嚴後寬」可以不勾，連續對焦容許用 3。
• 範圍：0.05–0.5 mm。先用小的，還是來回就調大（0.15、0.2、0.3）。範圍內的主體移動可能要等到下一次確認才跟上，或停在差一點的地方。
  差得比範圍多時會跟過去。機身大範圍搜尋、放開快門，都照常處理。
• 秒數（1–60）：被優先的那一種對焦，機身多久沒有再用，就恢復原本的做法。等待重新確認的期間不算。還是來回時用 10。
• 只有相位對焦或只有對比對焦的地方、AF-S、轉接環模式都不受影響。10 支鏡頭共用同一組設定。範圍太小沒有作用時會提醒。

■ 加強對焦穩定度（版本 56 起；只有轉接環，兩種轉接環宣告都能用，預設不勾）
• 給比較難的場景用：一開始很模糊、主體對比低，或鏡頭來回修正停不下來。一般情況和不勾差不多。
• 勾選時會自動勾上「精準停止，停住後位置固定」並鎖住，同時開放「最近對焦」欄位。包含三項：
  限制行程：自動對焦最多只伸到「最近對焦」的距離再多約 0.6 mm，鏡頭不會跑到全部模糊的地方，機身搜尋也比較快。比「最近對焦」更近的主體會對不到，要拍更近就把數字調小，0 = 整段行程。
    按 Fn 手動對焦時仍可用整段行程。長按 Fn 回到自動對焦時，鏡頭如果伸得比較遠，會自己退回這個範圍。
    依焦距換算，所以焦距要填對，換鏡頭時也要先用 Fn 選到對的那一支，不然近的主體會對不到。35 mm 以上的鏡頭填 35 cm 時本來就需要整段行程，等於沒有限制。
  來回時減少修正量：機身連續來回修正時，從第三次修正起，每次只走要求的 5/8，再來回就更少，鏡頭比較快停下來。同方向的修正、停頓超過 0.6 秒，或機身改用掃描時，回到走完全部。
  掃描放慢：掃描時每個畫面走約 0.09 mm（原本約 0.18 mm），速度固定，清楚的範圍內可以多拍到幾張。範圍太長時會走快一點，讓整段不超過約 15 個畫面。
    推力不會超過「掃描推力上限」。要勾「Drive／掃描」，而且機身用掃描對焦（例如 A6300 的對比對焦）時才有差別。
• 鏡頭來回修正，通常是「離焦比例」太大。勾了「位置單位 1:1」時，每個鏡頭都要用小的值（見「鏡頭表」的離焦比例），原廠的 15、14、8 是不勾 1:1 時用的。
• 實機（版本 56，勾選，最近對焦 35 cm）：A6300、A7 IV 的 AF-S、AF-C 都正常；A6300 的對比對焦整個畫面都能對，大約 2 秒。沒有和不勾的比較過。

■ 新對焦程序（版本 37 起；宣告成原生 E 接環鏡頭時才能勾，轉接環模式完全不受影響）
• 做法來自 A7 IV 實測可用的測試檔。預設不勾，不勾時是版本 32 的原生對焦程序。
• 實機（版本 56）：A7 IV 整個畫面都能對焦，AF-C 和錄影會自動追焦。A6300 畫面中間正常；邊緣對比低時可能來回找或對不到，再半按一次基本會對到；錄影設成 AF-C 時自動追焦。
• 已包含「精準停止，停住後位置固定」，勾選時那一格會變灰，不用另外勾。對焦時還會多送畫面內的細分位置，0x08 也換成 EA9 的內容，讓機身算得準。
• 停住後重新確認：畫面邊緣的 AF-C，機身只用對比對焦，鏡頭要動一下，機身才看得出有沒有清楚。
  新程序掃描 3 次左右、結果一致就先停住，再隔 0.7、2、5 秒各確認一次，之後每隔「停住後最久」的秒數確認一次（版本 38 起；預設 10）。欄位填得比較小時，間隔不會超過那個秒數。
  第一次停住（版本 54 起；0.7–25 秒，預設 0.7 = 和以前一樣）：連續三次掃描的結果相差 0.1 mm 以內，第一次就停這麼久，比它短的間隔會跳過。填 3 就是 3、5、10、10……秒，填 5 就是 5、10、10……秒。三次不一致時先停 0.7 秒再看一次，對得上之後才停久。
    停得越久越來得及拍照。但停住時目標前後移動，機身又沒有要求大範圍搜尋，畫面會模糊到下一次確認。
  拍完照後停住時間不重新算起（版本 54 起；預設不勾，還沒有在相機上確認）：不勾時，每拍一張都當成重新半按，鏡頭馬上再掃描，停住時間從頭算。勾選後，拍完鏡頭不動，把剩下的時間停完才確認。
    勾選時，拍完約半秒內就放開再半按，會當成同一次對焦。
  機身改要大範圍搜尋時（沒對到焦，對焦框是白色），會立刻照做；確認時結果變了，也會馬上接著對焦。
  秒數越短，主體或構圖改變後越快重新對焦，但越常動一下；錄影或主體會動時建議填 4。填 0 = 確認兩次後不再動，要重新對焦就放開快門再半按。
  機身改送移動指令時（畫面中間的相位對焦）會立刻照做，不受這些秒數影響，要不要動由「連續對焦容許」決定。
• 連續對焦容許：AF-C 停住後，機身要求的修正在這個範圍內就不動。大光圈鏡頭覺得對不準時調小（3–4），一直微動時調大。
• 最近對焦：自動對焦只在無限遠到這個距離之間找，要拍更近就調小，0 = 整段行程。依焦距換算，所以焦距要填對。按 Fn 手動對焦時仍可用整段行程。
  A7 IV 從版本 56 起，把鏡頭伸到無限遠前的那一段（約 0.35 mm）也算進去。版本 55 以前沒有算，15 mm 鏡頭填 35 cm 實際只到約 60 cm；以前為了這個填得比較小的，可以改回實際的距離。
  轉接環模式的「加強對焦穩定度」也用同一個欄位。
• 回報光圈：固定回報給機身的光圈，EXIF 也會是這個值。實測用 f/1.0；填鏡頭實際光圈尚未實測。
• 回報給 A7 IV 的對焦距離：依焦距和鏡頭伸出多少換算。版本 57 起從無限遠的位置算起；以前從縮到底的位置算，會偏近，15 mm 對在無限遠時報約 0.7 m。
• 出瞳距離（光學檔）、slot A、slot B 仍照上表，可以自己調整。改完刷入後，要拔下轉接環再裝，機身才會重讀光學檔。
• 離焦單位（版本 58 起可以自己填，每支鏡頭一個；在鏡頭表裡取代「離焦比例」那一欄）：機身每差一個離焦單位，鏡頭要走幾 mm。
  預設 0.04 mm，焦距 35 mm 到未滿 75 mm 是 0.03 mm，和版本 54 到 57 相同。改焦距時，還是預設值的欄位會跟著換成新焦距的預設值。
  怎麼填：建議先用 0.04（焦距 35–74 mm 的鏡頭用預設的 0.03），PRONTO_Measure 的量測值只當上限參考。
    實機試過：填太大時 AF-S 沒什麼差別，但畫面邊緣的 AF-C 會前後多來回幾次。用 0.04 邊緣還是會來回時，再試 0.035、0.03。
    沒有量過時，上限用鏡頭實際的最大光圈估計（f 值 × 0.0124）：f/4.5 是 0.055、f/3.5 是 0.0425、f/2.8 是 0.035、f/2 是 0.025、f/1.4 是 0.0175。比預設值小的，從上限以下開始試。
    這個倍數是用 VM 15mm f/4.5 量的，其他鏡頭還沒有驗證。
  太大：鏡頭會走過頭、來回修正。太小：要多修正一兩次才到位，對焦比較慢。不確定時填小一點。
  A7 IV 的小範圍掃描，速度也照這個值換算：填大時每個畫面走得比較遠，最快還是 0.1 mm。邊緣 AF-C 靠這種掃描，來回變多可能就是這個原因（推測）。
  範圍 0.01–0.2 mm，每級 0.0025 mm；填別的數字時會自動換成最接近的一級（例如 0.056 變成 0.055）。
  A6300 等舊機身每級是 0.01 mm：0.0475 到 0.055 都是 0.05，0.0375 到 0.045 都是 0.04，0.0275 到 0.035 都是 0.03。它的掃描動作是用 0.04 調出來的，改了要重新試。
• 勾選時這些欄位變灰，由新程序自己決定：位置單位、PID 各欄、到位容許、完成回報時間、掃描推力、Drive 選項。欄位裡的值會保留，取消勾選後照舊。
• 最大光圈：A7 IV 在光學檔選「依上表」時才用，A6300 等舊機身會用。
• 停止控制的參數是用一支轉接環量出來的，別支可能停得沒那麼準。
• A6300 等舊機身（自動判斷，不用設定）：送給機身的資料照版本 32，自動對焦的動作是另外寫的（版本 52 起是新的做法）。
  最大光圈照上表，光學檔固定用「原本的」；回報光圈不作用。
  最近對焦：自動對焦掃描到這個距離再多伸出約 0.6 mm 為止（整段至少 1.6 mm），比這更近的主體對不到。要拍更近就調小；填得遠一點掃得比較快。
  AF-S 沒對到焦（沒有綠框）時，鏡頭會退到伸出 0.9 mm 的位置等待，畫面會變模糊；再半按一次就從那裡重新掃描。AF-C 對到焦後放開快門，鏡頭停在最後找到的位置（版本 53 起）。
  實測（VM 15mm，AF-S，1–3 公尺）：大多對得到，照片清楚；主體對比低時比較容易失敗。其他鏡頭還沒有實機結果。
  要一次半按就掃完整段，最近對焦不能填得太近：24 mm 以下的鏡頭填 35 cm 以上，28 mm 填 42 以上，35 mm 填 64 以上，50 mm 填 130 以上。填得更近時一次只掃其中一段，沒對到要再半按，下次會換另一段。

■ 宣告的訊息 ID（訊息 0x01）
• 只能刪除，不能新增；01 一定要有。按鈕會移除宣告了但沒實作的 ID。
• 勾選光學檔、Drive／掃描，或 0x05 選 117 bytes 時，需要的 ID（3A 3B 3D、1F 3C、35）會自動加上。

■ 光學檔（0x3D／0x3A／0x3B）
• 轉接環模式：A6300、A7 IV 都看不出效果，不用勾。原生模式：A7 IV 沒有收到光學檔時會出現黑框，請勾選。
• 右邊的選單二選一（版本 41 起）。兩種都用上表的焦距和出瞳距離，差在光圈和檔案格式：
  原本的：400 bytes。光圈用上表每個鏡頭的最大／最小光圈。
  比照 EA9：296 bytes，和 EA9 相同的格式。最大、最小光圈在旁邊自己選，EA9 的原值是 1.8 和 32。選「依上表」就用上表每個鏡頭的值；清單沒有的值可以直接輸入，到小數一位。
• 第一次勾「新對焦程序」時會自動選「比照 EA9」，可以再改。A7 IV 實測過「比照 EA9」（f/1.8、f/32）和「原本的」，都沒有黑框，對焦正常；其他光圈還沒有實機結果。
• 這裡的光圈是給相位對焦換算用的，不會改變回報的光圈和 EXIF。依協定文件，機身看目前光圈比最大光圈縮了幾級，在最大和最小之間換算；新對焦程序的回報光圈維持 f/1.0 時，只會用到最大光圈。
• 0x3D 只宣告 0 號檔，0x3A 回大小與 1 頁；0x3B 檔案版本 0x0B、型號 0x9140、全片幅，LC = [1, 848, 1008, 最大光圈, 3195, 0]。
• 對焦軸 8 點 = 伸出 0–5 mm（比照 EA9：0–4.5 mm）換算的拍攝距離；type 0 = 出瞳 × 15.6（無限遠）與（出瞳 + 5）× 15.6（最近；比照 EA9：無限遠的值 + 67），15.6 = 1000 ÷ 64，和 0x05 slot B 用同一個換算；type 1、2 依永諾 50 DF 的形狀。

■ 轉接環身分的各欄（實驗用；改完請把轉接環拔下再裝）
• Lens ID pl[9..10]：EXIF 的 LensType2。0001 = LA-EA1（原廠）、0003 = LA-EA3、0007 = LA-EA5。
• 特徵碼 pl[15..18]：原廠 1A 3C 9C 79；pl[11..14] 固定 00。
• 協議版本 pl[2..3]：低位元組在前。08 01 = 1.08（原廠）、20 01 = 1.20、40 01 = 1.40；不可用 05 0C、06 0C。
• 套用組合：原廠、C563（第三方鏡頭代碼）、004E + 60 92 86 5E（第三方轉接環）。
• subtype：0 = 基本轉接環、1 = 提供鏡頭資料（原廠）、2 = 第二類轉接環（實機：機身當成手動鏡頭）、3 = 未定義。不是 1 時不可宣告 2B。
• 0x08 pl[14] bit0 = A 接環資料庫可用；pl[85] bit6 = 功能等級 3；pl[20] = 依最大光圈填銘牌光圈。
• pl[15]：01 = DT、02 = FE。pl[22]：01 = SSM、02 = SAM，可加 04 = ZA、08 = G。
• 以前的「套用 LA-EA3 + A 接環鏡頭」按鈕，改成視窗上方的「轉接環，上面是全片幅鏡頭」。
• 「填原廠型號」：只把 10 個索引的 A 接環 LensType 填回原廠的 61340。
• 「0x08 回原廠」：A 接環 LensType 與 0x08 各欄回原廠值；不動 Lens ID、特徵碼、版本、subtype。
• pl[13]：A1 = 原廠、20 = EA9／Viltrox、81／8C = APS-C（a9 II 上對焦範圍縮到 APS-C）；bit5 和 bit6 不可同時為 1（例如 E1）；要送 117 bytes 時，在 slot 表下面選「117 bytes」，這兩個 bit 會自動加上。
• 實機：改 Lens ID、特徵碼或 A 接環欄位，EXIF 會跟著變，但邊緣相位對焦點沒有變多。協議版本 1.40（40 01）在 A6300、A7 IV 都正常；pl[13] 尚無實機結果。

■ 機身本身的限制（A6300，轉接環模式）
• VM 15mm 的相位對焦只在畫面中央直條；換焦距較長的鏡頭範圍較寬（推測和 15mm 出瞳距離短有關）。
• 對比對焦只能選 AF-S（原廠韌體也一樣）。
'''

EXT_KEYS={'s05A':'x05A','s05B':'x05B'}                 # bytes 7 to 9 of the rows of message 0x05
GUI_REV=1                                             # changes of this window that leave the BIN as it is
def row_bytes(txt):
    """the bytes of a slot field, or None if something in it is not one"""
    import re
    p=[x for x in re.split(r'[\s,]+',txt.strip()) if x]
    return [int(x,16) for x in p] if all(re.fullmatch('[0-9a-fA-F]{1,2}',x) for x in p) else None
def row_parts(b):
    """slot B row (type 0) -> exponent, value at 14.2 mm, steps with their sign"""
    e=b[0]>>4&7; v=(b[0]&15)<<8|b[1]; return e-8 if e&4 else e,v-4096 if v&2048 else v,[x-256 if x>127 else x for x in b[2:]]
def row_pupils(b):
    """exit pupils (mm) of a 0x05 slot B row at 2.84, 14.2 and (nine bytes) 21.3 mm from the centre; None = the body does not read it"""
    if b[0]&0x80: return None
    e,v,d=row_parts(b); P=[v-sum(d[:4]),v]+([v+sum(d[4:])] if len(b)==9 else [])
    q=v
    for x in d[:4]+[0]: 
        if q<=0: return None
        q-=x
    return None if min(P)<=0 else [16384*2.0**e/p for p in P]
def six_of(key,b):
    """nine bytes -> the six for 105 bytes; slot B with the first byte 2x where it fits, as adapters send it"""
    b=list(b[:6])
    if key=='s05B' and not b[0]&0x80:
        e,v,d=row_parts(b)
        while 0<=e<2 and 0<v<=1023 and all(-64<=x<=63 for x in d): e+=1; v*=2; d=[2*x for x in d]
        if e>=0 and v>0: b=[e<<4|v>>8,v&255]+[x&255 for x in d]
    return b
def unit_text(u): return '%g'%round(u*c.UNIT_MM,4)
def unit_of(txt,what):
    """mm for one defocus unit -> steps of c.UNIT_MM, the nearest one"""
    import unicodedata
    lo,hi=c.UNIT_MIN*c.UNIT_MM,c.UNIT_MAX*c.UNIT_MM
    try: x=float(unicodedata.normalize('NFKC',txt).lower().replace('mm','').replace(',','.').strip())
    except Exception: raise ValueError('%s 必須是數字（mm），例如 0.04，你輸入的是「%s」'%(what,txt))
    if not lo-1e-9<=x<=hi+1e-9: raise ValueError('%s 超出範圍 %g–%g mm'%(what,lo,hi))
    return int(x/c.UNIT_MM+.5+1e-6)
def ea_text(v): return EA_TAB if v==0 else '1.0' if v==1 else '%g'%v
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
        super().__init__(); s.title('PRONTO V1.03 韌體編輯器　版本 %d.%d'%(c.HDR_VER,GUI_REV))
        s.cv=tk.Canvas(s,highlightthickness=0,borderwidth=0,xscrollincrement=20,yscrollincrement=20); s.cv.grid(row=0,column=0,sticky='nsew'); s.rowconfigure(0,weight=1); s.columnconfigure(0,weight=1)
        s.body=ttk.Frame(s.cv); s.cv.create_window(0,0,window=s.body,anchor='nw'); s.size=None; s.scrolls=False          # everything is in body
        s.bars=(ttk.Scrollbar(s,orient='horizontal',command=s.cv.xview),ttk.Scrollbar(s,orient='vertical',command=s.cv.yview)); s.cv.config(xscrollcommand=s.bars[0].set,yscrollcommand=s.bars[1].set)
        s.raw=None; s.p=None; s.orig={}; s.path=None
        s.ev=tk.IntVar(value=0)          # 0 = 1/3 檔, 1 = 1/2 檔
        s.len5=tk.IntVar(value=0)          # message 0x05: 0 = 105 bytes, 1 = 117 bytes
        s.stop=tk.BooleanVar(value=True); s.optfile=tk.BooleanVar(value=False); s.drivescan=tk.BooleanVar(value=False); s.dsspeed=tk.BooleanVar(value=True); s.dsabsorb=tk.BooleanVar(value=True); s.scanpwm=tk.StringVar(value='2500')
        s.unit=tk.BooleanVar(value=False); s.pid=tk.BooleanVar(value=False)
        s.decl=tk.IntVar(value=0); s.decl_now=0; s.before_native=s.before_ff=s.before_naf=s.before_steady=None; s.kept={}
        s.optsel=tk.StringVar(value=OPT_FILES[0]); s.eamax=tk.StringVar(value='1.8'); s.eamin=tk.StringVar(value='32')
        s.exact=tk.BooleanVar(value=False); s.steady=tk.BooleanVar(value=False); s.naf=tk.BooleanVar(value=False); s.naffirst=tk.StringVar(); s.nafkeep=tk.BooleanVar(value=False); s.nafwait=tk.StringVar(); s.naftol=tk.StringVar(); s.nafnear=tk.StringVar(); s.nafap=tk.StringVar(); s.widen=tk.BooleanVar(value=False); s.wide=tk.StringVar(value='%g'%c.WIDE_DEF); s.fix={}; s.pd=tk.BooleanVar(value=False); s.pdph=tk.StringVar(value=PD_WAYS[1]); s.pdmm=tk.StringVar(value='%g'%c.PD_MM); s.pdsec=tk.StringVar(value=str(c.PD_SEC))
        s.kick=tk.StringVar(); s.creep=tk.StringVar(); s.tol=tk.StringVar(); s.donems=tk.StringVar(); s.kd=tk.StringVar(); s.fnauto=tk.BooleanVar(value=True); s.fnsnap=tk.BooleanVar(value=True); s.fnmode=tk.IntVar(value=0); s.caps=tk.StringVar(); s.rechist=tk.BooleanVar(value=True); s.posfix=tk.BooleanVar(value=True); s.start=tk.StringVar(value='8'); s.fnmin=tk.StringVar()
        top=ttk.Frame(s.body,padding=6); top.grid(row=0,column=0,columnspan=2,sticky='w')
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
        nt=ttk.Frame(top); nt.grid(row=2,column=0,columnspan=7,sticky='w',pady=(4,0))
        s.unbind_class('TCombobox','<MouseWheel>')          # the wheel over a menu must not change a value
        ttk.Label(nt,text='宣告成：').pack(side='left',padx=(6,0))
        for v,t in enumerate(DECL): tk.Radiobutton(nt,text=t,variable=s.decl,value=v,command=s.decl_changed,indicatoron=False,padx=10,pady=3,selectcolor='#ffd58a').pack(side='left',padx=1)
        s.nlbl=ttk.Label(nt,width=38); s.nlbl.pack(side='left',padx=(8,6))
        s.nexact=ttk.Checkbutton(nt,text='精準停止，停住後位置固定（轉接環、原生模式都能用）',variable=s.exact,command=s.refresh); s.nexact.pack(side='left',padx=(6,3))
        s.nsteady=ttk.Checkbutton(nt,text='加強對焦穩定度（只有轉接環，用到下面的「最近對焦」）',variable=s.steady,command=s.steady_toggle); s.nsteady.pack(side='left',padx=(12,3))
        nx=ttk.Frame(top); nx.grid(row=3,column=0,columnspan=7,sticky='w',pady=(4,0))
        s.nnaf=ttk.Checkbutton(nx,text='新對焦程序（只有原生模式）',variable=s.naf,command=s.naf_toggle); s.nnaf.pack(side='left',padx=(6,3)); s.nafw=[]
        for t1,v,w,t2 in (('第一次停住',s.naffirst,4,'秒'),('停住後最久',s.nafwait,4,'秒重新確認（0 = 確認兩次後不再動）'),('連續對焦容許',s.naftol,4,'×0.01 mm'),('最近對焦',s.nafnear,4,'cm（0 = 整段行程）'),('回報光圈 f/',s.nafap,5,'')):
            ttk.Label(nx,text='　'+t1).pack(side='left'); e=ttk.Entry(nx,textvariable=v,width=w,justify='center'); e.pack(side='left',padx=2); s.nafw.append(e) if v is not s.nafnear else setattr(s,'wnear',e); ttk.Label(nx,text=t2).pack(side='left')
            if v is s.nafwait: s.nkeep=ttk.Checkbutton(nx,text='拍完照後停住時間不重新算起',variable=s.nafkeep); s.nkeep.pack(side='left',padx=(8,0)); s.nafw.append(s.nkeep)
        g=ttk.Frame(s.body,padding=6); g.grid(row=1,column=0,sticky='nw')
        heads=['索引','鏡頭選擇光圈\n(f 1.0–22.6 任意值)','名稱\n(≤19 字元)','焦距 mm\n(1–255)','最大光圈\n(f 值 1.0–22.6)','最小光圈\n(f 值 1.0–22.6)','離焦比例\n(0–255)','出瞳距離 mm\n(10–273)','A 接環 LensType\n0x08 pl[34..35]']
        for j,h in enumerate(heads):
            w=ttk.Label(g,text=h,justify='center'); w.grid(row=0,column=j,padx=3)
            if j==6: s.hdef=w                             # its column shows the defocus unit (mm) instead while the new focus procedure is on
        s.v={k:[tk.StringVar() for _ in range(10)] for k in ('sel','name','focal','maxap','minap','defocus','nafunit','xpd','atype')}; s.udef=['']*10
        s.slots={k:[tk.StringVar() for _ in range(10)] for k in SLOT_KEYS}; s.wslot={}; s.row=0; s.nine={}; ttk.Style(s).configure('Bad.TEntry',foreground='#d00000')
        wid={'sel':9,'name':24,'focal':8,'maxap':11,'minap':11,'defocus':9,'xpd':10,'atype':11}
        s.ent={k:[] for k in s.v}
        for i in range(10):
            ttk.Label(g,text=str(i)).grid(row=i+1,column=0)
            for j,k in enumerate(('sel','name','focal','maxap','minap','defocus','xpd','atype')):
                e=ttk.Entry(g,textvariable=s.v[k][i],width=wid[k],justify='left' if k=='name' else 'center'); e.grid(row=i+1,column=j+1,padx=2,pady=1); s.ent[k].append(e)
            s.v['focal'][i].trace_add('write',lambda *_,i=i:s.focal_changed(i)); s.ent['defocus'][i].bind('<FocusOut>',lambda _,i=i:s.unit_tidy(i))
        s.unote=ttk.Label(g,justify='left'); s.unote.grid(row=11,column=0,columnspan=9,sticky='w',padx=3,pady=(6,0))
        wf=ttk.Frame(g); wf.grid(row=12,column=0,columnspan=9,sticky='w',padx=3,pady=(4,0))
        s.nwiden=ttk.Checkbutton(wf,text='停止容許先嚴後寬：先照 ±%g mm 停，補 3 次還不到位才放寬到 ±'%c.STOP_TOL,variable=s.widen,command=s.refresh); s.nwiden.pack(side='left')
        s.wwide=ttk.Entry(wf,textvariable=s.wide,width=6,justify='center'); s.wwide.pack(side='left',padx=2); ttk.Label(wf,text='mm（%g–%g）'%(c.WIDE_MIN,c.WIDE_MAX)).pack(side='left')
        s.bfix=ttk.Button(wf,text='照建議改',command=s.tol_fix)
        df0=ttk.Frame(g); df0.grid(row=13,column=0,columnspan=9,sticky='w',padx=3)
        s.npd=ttk.Checkbutton(df0,text='AF-C 在兩個位置來回時（新對焦程序）：',variable=s.pd,command=s.refresh); s.npd.pack(side='left')
        s.wpdw=ttk.Combobox(df0,textvariable=s.pdph,values=PD_WAYS,state='readonly',width=9); s.wpdw.pack(side='left',padx=2); s.wpdw.bind('<<ComboboxSelected>>',s.refresh); ttk.Label(df0,text='，範圍').pack(side='left')
        s.wpdm=ttk.Entry(df0,textvariable=s.pdmm,width=5,justify='center'); s.wpdm.pack(side='left',padx=2); ttk.Label(df0,text='mm，維持').pack(side='left')
        s.wpds=ttk.Entry(df0,textvariable=s.pdsec,width=4,justify='center'); s.wpds.pack(side='left',padx=2); ttk.Label(df0,text='秒').pack(side='left')
        s.tnote=ttk.Label(g,justify='left',wraplength=800); s.tnote.grid(row=14,column=0,columnspan=9,sticky='w',padx=3); g.rowconfigure(12,minsize=s.bfix.winfo_reqheight()+4)
        for v in [s.tol,s.naftol,s.wide,s.pdmm]+s.v['maxap']: v.trace_add('write',lambda *_:s.tol_check())
        sl=ttk.LabelFrame(s.body,text='每個鏡頭索引的 slot A、B（hex；0x05 每組 6 或 9 個 byte，0x28 每組 6 個；空白 = 維持原值）',padding=6); sl.grid(row=1,column=1,sticky='nw',padx=6,pady=6)
        for j,h in enumerate(['索引']+list(SLOT_NAMES)): ttk.Label(sl,text=h,justify='center').grid(row=0,column=j,padx=3)
        for i in range(10):
            ttk.Label(sl,text=str(i)).grid(row=i+1,column=0)
            for j,key in enumerate(SLOT_KEYS):
                e=ttk.Entry(sl,textvariable=s.slots[key][i],width=27 if key in EXT_KEYS else 19,justify='center'); e.grid(row=i+1,column=j+1,padx=2,pady=1)
                s.wslot[key,i]=e; e.bind('<FocusIn>',lambda _,i=i:s.slot_row(i)); s.slots[key][i].trace_add('write',lambda *_:s.slot_check())
        lf=ttk.Frame(sl); lf.grid(row=11,column=0,columnspan=5,sticky='w',pady=(5,0))
        ttk.Label(lf,text='0x05 光學數值回報長度：').pack(side='left')
        for v,t in ((0,'105 bytes（每組送前 6 個，到像高 14.2 mm）'),(1,'117 bytes（每組送 9 個，到 21.3 mm）')): ttk.Radiobutton(lf,text=t,variable=s.len5,value=v,command=s.len_changed).pack(side='left',padx=(4,8))
        s.lnote=ttk.Label(lf); s.lnote.pack(side='left')
        cf=ttk.Frame(sl); cf.grid(row=12,column=0,columnspan=5,sticky='w',pady=(3,0))
        s.sstat=ttk.Label(cf); s.sstat.pack(side='left'); s.bsix=ttk.Button(cf,text='9 個換成 6 個',command=s.to_six); sl.rowconfigure(12,minsize=s.bsix.winfo_reqheight()+3)          # room for the button all the time: the window keeps its height
        bf=ttk.Frame(sl); bf.grid(row=13,column=0,columnspan=5,sticky='w',pady=3)
        ttk.Button(bf,text='全部索引填入預設值',command=s.slot_defaults).pack(side='left')
        ttk.Button(bf,text='依出瞳距離算 0x05 slot B',command=s.slotb_auto).pack(side='left',padx=4)
        ttk.Label(bf,text='　預設：0x05 A = 00×6；0x05 B = 26 E1 F6 F6 F6 F5；0x28 A = 00×6；0x28 B = D1 D0 D5 E8 E9 EF').pack(side='left')
        r=ttk.Frame(s.body,padding=6); r.grid(row=2,column=0,sticky='nw')
        nf=ttk.Frame(s.body,padding=6); nf.grid(row=2,column=1,sticky='new')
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
        s.motor={}; s.need=[]
        s.motor['unit']=ttk.Checkbutton(r,text='機身位置單位 1:1（範圍 0–500，原廠 0–2000）',variable=s.unit); s.motor['unit'].grid(row=4,column=0,sticky='w')
        pf=ttk.Frame(r); pf.grid(row=5,column=0,columnspan=11,sticky='w')
        s.motor['pid']=ttk.Checkbutton(pf,text='PID：誤差 0 立刻煞車＋最小推力',variable=s.pid); s.motor['pid'].pack(side='left')
        ttk.Label(pf,text='　起步推力（0–5040）:').pack(side='left')
        s.motor['kick']=ttk.Entry(pf,textvariable=s.kick,width=7,justify='center'); s.motor['kick'].pack(side='left')
        ttk.Label(pf,text='　維持推力（0–5040）:').pack(side='left')
        s.motor['creep']=ttk.Entry(pf,textvariable=s.creep,width=7,justify='center'); s.motor['creep'].pack(side='left')
        ttk.Label(r,text='宣告給機身的訊息 ID（訊息 0x01，hex 逗號分隔；只能刪除，不能新增）:').grid(row=13,column=0,columnspan=11,sticky='w')
        ttk.Entry(r,textvariable=s.caps,width=72).grid(row=14,column=0,columnspan=11,sticky='w')
        ttk.Button(r,text='移除未實作的 11, 13, 14, 15, 17, 1A, 1F, 29, 2A, 2B, 34',command=s.drop_caps).grid(row=15,column=0,columnspan=6,sticky='w')
        w=ttk.Checkbutton(r,text='記錄歷史修正：只記錄停止／移動指令的完成回覆（避免機身送來不認得的指令時，覆寫記憶體）',variable=s.rechist); s.need.append(w); w.grid(row=17,column=0,columnspan=11,sticky='w')
        of=ttk.Frame(r); of.grid(row=19,column=0,columnspan=11,sticky='w')
        s.nopt=ttk.Checkbutton(of,text='光學檔（0x3D／0x3A／0x3B）',variable=s.optfile,command=s.refresh); s.nopt.pack(side='left')
        s.wopt=ttk.Combobox(of,textvariable=s.optsel,values=OPT_FILES,state='readonly',width=24); s.wopt.pack(side='left',padx=4); s.wopt.bind('<<ComboboxSelected>>',s.refresh); s.weap=[]
        for t,v,l in (('最大光圈 f/',s.eamax,EA_MAXS),('最小光圈 f/',s.eamin,EA_MINS)):
            ttk.Label(of,text='　'+t).pack(side='left'); w=ttk.Combobox(of,textvariable=v,values=l,width=7,justify='center'); w.pack(side='left'); s.weap.append(w)
            for ev in ('<<ComboboxSelected>>','<KeyRelease>','<FocusOut>'): w.bind(ev,s.refresh)
        df=ttk.Frame(r); df.grid(row=20,column=0,columnspan=11,sticky='w')
        w=ttk.Checkbutton(df,text='Drive 0x3C／掃描 0x1F：宣告並處理（需同時勾選「記錄歷史修正」）',variable=s.drivescan); s.need.append(w); w.pack(side='left')
        ttk.Label(df,text='　掃描推力上限（300–5040）:').pack(side='left')
        s.motor['scanpwm']=ttk.Entry(df,textvariable=s.scanpwm,width=7,justify='center'); s.motor['scanpwm'].pack(side='left')
        idf=ttk.LabelFrame(nf,text='轉接環身分（空白 = 維持原值）',padding=4); idf.pack(side='bottom',anchor='w',pady=(8,0))
        s.lensid=tk.StringVar(); s.fam07=tk.StringVar()
        ttk.Label(idf,text='0x07 Lens ID pl[9..10]（hex，可直接輸入）:').grid(row=0,column=0,sticky='w')
        s.wlid=ttk.Combobox(idf,textvariable=s.lensid,values=LENS_IDS,width=22); s.wlid.grid(row=0,column=1,padx=3,sticky='w'); s.wid=[]; s.w08=[]; s.wbit=[]      # wid: fixed for the full-frame adapter, w08: 0x08 fields, wbit: for adapters only
        ttk.Label(idf,text='0x07 特徵碼 pl[15..18]（4 byte hex；pl[11..14] 固定 00）:').grid(row=1,column=0,sticky='w')
        s.wfam=ttk.Entry(idf,textvariable=s.fam07,width=14,justify='center'); s.wfam.grid(row=1,column=1,padx=3,sticky='w'); s.wid.append(s.wfam)
        PROTOS=('08 01 = 1.08（原廠）','20 01 = 1.20','40 01 = 1.40')
        s.proto=tk.StringVar(value=PROTOS[0]); s.PROTOS=PROTOS
        ttk.Label(idf,text='0x07 協議版本 pl[2..3]（2 byte hex，低位元組在前）:').grid(row=2,column=0,sticky='w')
        ttk.Combobox(idf,textvariable=s.proto,values=PROTOS,width=18,justify='center').grid(row=2,column=1,padx=3,sticky='w')
        pr=ttk.Frame(idf); pr.grid(row=3,column=0,columnspan=2,sticky='w',pady=(2,0))
        ttk.Label(pr,text='套用組合：').pack(side='left')
        for t,lid,fam in (('原廠 0001+1A3C9C79',0x0001,'1A 3C 9C 79'),('C563+1A3C9C79',0xC563,'1A 3C 9C 79'),('004E+6092865E',0x004E,'60 92 86 5E')):
            w=ttk.Button(pr,text=t,command=lambda lid=lid,fam=fam:(s.lensid.set(s.lid_text(lid)),s.fam07.set(fam))); w.pack(side='left',padx=2); s.wid.append(w)
        SUBS=('0 = 基本轉接環（type 1）','1 = 提供鏡頭資料（type 5，原廠）','2 = 第二類轉接環（type 2）','3 = 未定義')
        s.subtype=tk.StringVar(value=SUBS[1]); s.SUBS=SUBS
        sb=ttk.Frame(idf); sb.grid(row=4,column=0,columnspan=2,sticky='w',pady=(3,0))
        ttk.Label(sb,text='subtype（0x09 pl[0]、0x05 pl[59] 低 2 位元同步）:').pack(side='left')
        s.subbox=ttk.Combobox(sb,textvariable=s.subtype,values=SUBS,state='readonly',width=30); s.subbox.pack(side='left',padx=3)
        s.lib14=tk.BooleanVar(); s.fl85=tk.BooleanVar(); s.ap20=tk.BooleanVar(); s.pl15=tk.StringVar(); s.pl22=tk.StringVar()
        d8=ttk.Frame(idf); d8.grid(row=5,column=0,columnspan=2,sticky='w',pady=(4,0))
        ttk.Label(d8,text='0x08：').pack(side='left')
        w=ttk.Checkbutton(d8,text='pl[14] bit0 資料庫可用',variable=s.lib14); w.pack(side='left'); s.wbit.append(w)
        s.wfl85=ttk.Checkbutton(d8,text='pl[85] bit6 功能等級 3',variable=s.fl85); s.wfl85.pack(side='left',padx=6)
        w=ttk.Checkbutton(d8,text='pl[20] 依最大光圈填',variable=s.ap20); w.pack(side='left'); s.wbit.append(w)
        d9=ttk.Frame(idf); d9.grid(row=6,column=0,columnspan=2,sticky='w',pady=(2,0))
        ttk.Label(d9,text='Lens Spec pl[15]（01 DT、02 FE）:').pack(side='left')
        w=ttk.Entry(d9,textvariable=s.pl15,width=4,justify='center'); w.pack(side='left'); s.w08.append(w)
        ttk.Label(d9,text='　pl[22]（01 SSM、02 SAM、+04 ZA、+08 G）:').pack(side='left')
        w=ttk.Entry(d9,textvariable=s.pl22,width=4,justify='center'); w.pack(side='left'); s.w08.append(w)
        d10=ttk.Frame(idf); d10.grid(row=7,column=0,columnspan=2,sticky='w',pady=(3,0))
        s.wtype=[ttk.Button(d10,text='依焦距填 A 接環型號',command=s.fill_types),ttk.Button(d10,text='填原廠型號',command=s.stock_types)]; s.wtype[0].pack(side='left'); s.wtype[1].pack(side='left',padx=(4,0))
        w=ttk.Button(d10,text='0x08 回原廠',command=s.d08_stock); w.pack(side='left',padx=4); s.w08.append(w)
        PL13S=('A1 = 原廠','20 = EA9／Viltrox','81 = APS-C 永諾','8C = APS-C SELP1650')
        s.pl13=tk.StringVar(value=PL13S[0]); s.PL13S=PL13S
        ttk.Label(d10,text='　pl[13]:').pack(side='left')
        w=ttk.Combobox(d10,textvariable=s.pl13,values=PL13S,width=22); w.pack(side='left',padx=3); s.w08.append(w)
        df2=ttk.Frame(r); df2.grid(row=21,column=0,columnspan=11,sticky='w')
        ttk.Label(df2,text='　　').pack(side='left')
        s.motor['dsspeed']=ttk.Checkbutton(df2,text='Drive 推力依速度調整（取消 = 用一般移動推力）',variable=s.dsspeed); s.motor['dsspeed'].pack(side='left')
        s.motor['dsabsorb']=ttk.Checkbutton(df2,text='　同方向 Drive 接續不重新起步（取消 = 每個 Drive 都重新起步）',variable=s.dsabsorb); s.motor['dsabsorb'].pack(side='left')
        w=ttk.Checkbutton(r,text='位置回報修正：0x06 的「目前位置」pl[20..21] 同步實際位置，並把「位置有效」旗標 pl[6] 設為 0x10（與其他轉接環一致）',variable=s.posfix); s.need.append(w); w.grid(row=18,column=0,columnspan=11,sticky='w')
        tf=ttk.Frame(r); tf.grid(row=6,column=0,columnspan=11,sticky='w')
        ttk.Label(tf,text='到位容許 ±（感測器單位 0–50，原廠 3；移動目標與目前位置差在此範圍內就不移動）:').grid(row=0,column=0,sticky='w')
        s.motor['tol']=ttk.Entry(tf,textvariable=s.tol,width=5,justify='center'); s.motor['tol'].grid(row=0,column=1,padx=4)
        ttk.Label(tf,text='完成回報時間 ms（到位並停穩這麼久就回報完成；1–100，建議先試 10；0 = 原廠方式）:').grid(row=1,column=0,sticky='w')
        s.motor['donems']=ttk.Entry(tf,textvariable=s.donems,width=5,justify='center'); s.motor['donems'].grid(row=1,column=1,padx=4,pady=1)
        ttk.Label(tf,text='PID 微分增益（0–%d，原廠 %d；太小會前後震盪，太大會震動，建議 650；勾精準停止時移動不用）:'%(c.KD_MAX,c.STOCK_KD)).grid(row=2,column=0,sticky='w')
        s.motor['kd']=ttk.Entry(tf,textvariable=s.kd,width=5,justify='center'); s.motor['kd'].grid(row=2,column=1,padx=4,pady=1)
        hf=ttk.LabelFrame(nf,text='說明（可捲動）',padding=4); hf.pack(side='top',fill='x')
        ttk.Button(hf,text='放大說明',command=s.help_window).pack(side='top',anchor='w',pady=(0,3))
        s.help_box(hf,height=9).pack(fill='both',expand=True)
        s.refresh(); s.update_idletasks(); s.fit(); s.body.bind('<Configure>',s.fit); s.bind_all('<MouseWheel>',s.wheel); s.bind_all('<FocusIn>',s.see)
    # ---- the window: as large as what is in it.  On a smaller screen as large as there is room for, with scroll bars ----
    def fit(s,*_):
        W,H=s.body.winfo_reqwidth(),s.body.winfo_reqheight()
        if s.size==(W,H): return
        w,h,t=s.winfo_screenwidth()-16,s.winfo_screenheight()-90,s.bars[1].winfo_reqwidth()          # room left by the frame, the title bar and the task bar; width of a scroll bar
        first=s.size is None; s.size=(W,H); s.scrolls=W>w or H>h
        s.cv.config(scrollregion=(0,0,W,H),width=min(W,w-t) if s.scrolls else W,height=min(H,h-t) if s.scrolls else H)
        for b,at in zip(s.bars,(dict(row=1,column=0,sticky='ew'),dict(row=0,column=1,sticky='ns'))): b.grid(**at) if s.scrolls else b.grid_remove()
        s.resizable(s.scrolls,s.scrolls)
        if s.scrolls:
            s.maxsize(W+t,H+t)
            if first: s.geometry('+0+0')
    def wheel(s,e):
        w=e.widget                                          # the help text and the lists scroll by themselves
        if not s.scrolls or not e.delta or isinstance(w,str) or w.winfo_toplevel() is not s or w.winfo_class() in ('Text','Listbox'): return
        (s.cv.xview_scroll if e.state&1 else s.cv.yview_scroll)(-int(e.delta/40.0) or (-1 if e.delta>0 else 1),'units')
    def see(s,e):
        w=e.widget                                          # the Tab key has gone to a field out of sight
        if not s.scrolls or isinstance(w,str) or not str(w).startswith(str(s.body)+'.') or w.winfo_class()=='Text': return
        for p,n,full,view,go in ((w.winfo_rootx()-s.body.winfo_rootx(),w.winfo_width(),s.size[0],s.cv.xview,s.cv.xview_moveto),(w.winfo_rooty()-s.body.winfo_rooty(),w.winfo_height(),s.size[1],s.cv.yview,s.cv.yview_moveto)):
            a,b=(v*full for v in view())
            if p<a or p+n>b: go(max(0,p-10 if p<a else p+n+10-(b-a))/full)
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
        w=s.helpwin=tk.Toplevel(s); w.title('說明'); w.geometry('%dx%d'%(min(900,s.winfo_screenwidth()-16),min(700,s.winfo_screenheight()-90)))
        s.help_box(w,height=30).pack(fill='both',expand=True)
    # ---- what the adapter declares itself as ----
    NATIVE_NEEDS=('drivescan','rechist','posfix','optfile')
    NATIVE_KEYS=NATIVE_NEEDS+('caps','optsel','exact','len5')
    FF_KEYS=('lensid','fam07','subtype','lib14','ap20','fl85','pl15','pl22','pl13')
    def keep(s,d):
        # the values that come with a declaration, as they are when it is left: they are put back when it is chosen again
        s.kept[d]={k:getattr(s,k).get() for k in (s.FF_KEYS if d==1 else s.NATIVE_KEYS)}
        if d==1: s.kept[d]['atype']=[v.get() for v in s.v['atype']]
    def again(s,d):
        for k,x in s.kept.get(d,{}).items():
            if k=='atype':
                for v,t in zip(s.v[k],x): v.set(t)
            else: getattr(s,k).set(x)
    def refresh(s,*_):
        """grey out what the present declaration and options do not use, or fix"""
        d=s.decl.get(); nat=d==2; naf=nat and s.naf.get(); std=not nat and s.steady.get()        # with the new procedure the whole message 0x08 is that of the EA9
        def st(ws,on,rd=False):
            for w in ws: w.config(state=('readonly' if rd else 'normal') if on else 'disabled')
        s.nlbl.config(text='對焦程序：轉接環，加強穩定度' if std else '對焦程序：轉接環（原本的）' if not nat else '對焦程序：新' if naf else '對焦程序：原生鏡頭，版本 32 的做法')
        st([s.nnaf],nat); st(s.nafw,naf); st([s.nsteady],not nat); st([s.wnear],naf or std)
        if std: s.exact.set(True)                         # it is part of it
        st([s.nexact],not naf and not std)
        # native: these are needed and stay on
        if nat:
            for k in s.NATIVE_NEEDS[:3]: getattr(s,k).set(True)
        if naf: s.optfile.set(True)
        st(s.need,not nat); st([s.nopt],not naf)
        ea=s.optsel.get()==OPT_FILES[1]; st([s.wopt],s.optfile.get(),True); st(s.weap,s.optfile.get() and ea)
        st([s.nwiden],naf or s.exact.get()); st([s.wwide],(naf or s.exact.get()) and s.widen.get()); st([s.npd],naf); st([s.wpds,s.wpdm],naf and s.pd.get()); st([s.wpdw],naf and s.pd.get(),True); s.tol_check()
        # the new focus procedure brings its own values
        st(s.motor.values(),not naf)          # the widest aperture stays: older bodies (A6300) use it
        for e,a,b in zip(s.ent['defocus'],s.v['nafunit'],s.v['defocus']): e.config(textvariable=a if naf else b)
        s.hdef.config(text='離焦單位 mm\n(預設 0.04)' if naf else '離焦比例\n(0–255)')
        s.unote.config(text='離焦單位：機身每差一個離焦單位，鏡頭要走幾 mm。預設 0.04 mm，焦距 35–74 mm 是 0.03 mm。\n每級 0.0025 mm（A6300 等舊機身每級 0.01 mm）。建議先用預設值，量測值只當上限：太大時邊緣 AF-C 會多來回幾次。' if naf else '')
        s.len_changed()
        # identity
        s.wlid.config(values=[t for t in LENS_IDS if int(t[:4],16) in c.FF_IDS] if d==1 else LENS_IDS,state='readonly' if d==1 else 'normal')
        st(s.wid,d!=1); st([s.subbox],d==0,True); st(s.wbit,d==0); st([s.wfl85]+s.wtype+s.ent['atype'],not nat); st(s.w08,d==0 or nat and not naf)
    def tol_check(s):
        """the three tolerances against each other while they are being typed: the line under the lens table says what to change, the button does it"""
        def val(t,d):
            try: return float(t.strip().replace(',','.'))
            except ValueError: return d
        P=s.p or {}; nat=s.decl.get()==2; p=dict(native=nat,naf=s.naf.get(),exact=s.exact.get(),widen=s.widen.get(),wide=val(s.wide.get(),P.get('wide',c.WIDE_DEF)),tol=val(s.tol.get(),P.get('tol',1)),naftol=val(s.naftol.get(),P.get('naftol',c.NAF_DEF['naftol'])),pd=s.pd.get(),pdph=s.pdph.get()==PD_WAYS[0],pdmm=val(s.pdmm.get(),P.get('pdmm',c.PD_MM)),maxap=[])
        for v in s.v['maxap']:
            f=val(v.get().strip().lower().lstrip('f/'),2.0); p['maxap'].append(c.code_from_grid(c.snap_grid(min(22.6,max(1.0,f)),0.3 if s.ev.get()==0 else 0.5),0.3 if s.ev.get()==0 else 0.5))
        a=c.tol_advice(p); s.fix={k:x for _,f in a for k,x in f.items()}
        if bool(a)!=bool(s.bfix.winfo_manager()): s.bfix.pack(side='left',padx=8) if a else s.bfix.pack_forget()
        if a: s.put(s.tnote,foreground='#b05a00',text='請檢查：'+'\n'.join(t.replace('。請把','。\n請把') for t,_ in a)+'。'); return
        t=''
        if c.stop_used(p):
            w=c.wide_of(p); on=[i for i in range(10) if w[i]>c.STOP_TOL+1e-9]
            t='容許的關係正確：'+('連續對焦容許 %g mm > 停止容許 ±%g mm。'%(round(p['naftol']/100,4),round(max(w),4)) if c.stop_used(p)==2 else '到位容許 %g mm ≤ 停止容許 ±%g mm。'%(round(p['tol']/100,4),c.STOP_TOL))
            if p['widen']: t+='\n'+('放寬：'+'；'.join('索引 %s 到 ±%g mm'%('、'.join(str(i) for i in on if w[i]==x),round(x,4)) for x in sorted({w[i] for i in on}))+('；其他不放寬（最大光圈比 f/2.8 大）' if len(on)<10 else '')) if on else '每支鏡頭的最大光圈都比 f/2.8 大，不會放寬。'
        s.put(s.tnote,foreground='',text=t)
    def tol_fix(s):
        for k,x in s.fix.items(): {'naftol':s.naftol,'tol':s.tol,'pdmm':s.pdmm}[k].set('%g'%x)
    def len_changed(s):
        """what depends on the length of message 0x05: nothing else is drawn again when it is chosen"""
        long=bool(s.len5.get()); s.put(s.lnote,text='A6300 等舊機身固定送 105' if long and s.decl.get()==2 and s.naf.get() else '')
        if long:                                          # the nine bytes that the button has taken away come back
            for (k,i),(six,nine) in list(s.nine.items()):
                if s.slots[k][i].get()==six: s.slots[k][i].set(nine)
            s.nine={}
        s.slot_check()
    @staticmethod
    def put(w,**k):          # only what is different: every config draws the widget again
        k={a:b for a,b in k.items() if str(w.cget(a))!=b}
        if k: w.config(**k)
    def naf_toggle(s):
        # the optical file: that of the EA9 the first time, afterwards the one that was chosen with the procedure on; the old choice is put back when it is switched off
        #   the same for the length of message 0x05: 117 bytes the first time
        if s.naf.get():
            s.before_naf=(s.optfile.get(),s.optsel.get(),s.len5.get()); k=s.kept.get('naf',(OPT_FILES[1],1)); s.optsel.set(k[0]); s.len5.set(k[1])
        else:
            s.kept['naf']=(s.optsel.get(),s.len5.get())
            if s.before_naf: s.optfile.set(s.before_naf[0]); s.optsel.set(s.before_naf[1]); s.len5.set(s.before_naf[2]); s.before_naf=None
            else: s.len5.set(0)
        s.refresh()
    def steady_toggle(s):
        # brings the stop control with it; put the old choice back afterwards
        if s.steady.get(): s.before_steady=s.exact.get()
        elif s.before_steady is not None: s.exact.set(s.before_steady); s.before_steady=None
        s.refresh()
    def native_on(s):
        # tick what the native focus procedure needs
        s.before_native={k:getattr(s,k).get() for k in s.NATIVE_KEYS}
        for k in s.NATIVE_NEEDS: getattr(s,k).set(True)
        if s.steady.get() and s.before_steady is not None: s.exact.set(s.before_steady)          # ticked by the option for the adapter only
        if s.naf.get(): s.optsel.set(OPT_FILES[1]); s.len5.set(1)
        if s.caps.get().strip(): s.drop_caps()
    def native_off(s):
        if s.before_native:
            for k,v in s.before_native.items(): getattr(s,k).set(v)
        elif s.naf.get(): s.optsel.set(OPT_FILES[0]); s.len5.set(0)          # an imported BIN with the new focus procedure
        s.before_native=None
    def ff_on(s):
        s.before_ff={k:getattr(s,k).get() for k in s.FF_KEYS}; s.before_ff['atype']=[v.get() for v in s.v['atype']]
        F=c.FF_FIX
        if s.lensid.get()[:4] not in ('%04X'%x for x in c.FF_IDS): s.lensid.set(s.lid_text(c.FF_IDS[0]))
        s.fam07.set(' '.join('%02X'%b for b in F['fam07'])); s.subtype.set(s.SUBS[F['subtype']]); s.lib14.set(F['lib14']); s.ap20.set(F['ap20']); s.fl85.set(False)
        s.pl15.set('%02X'%F['pl15']); s.pl22.set('%02X'%F['pl22']); s.pl13.set(s.pl13_text(F['pl13']))
        s.fill_types(only=True)
    def ff_off(s):
        b=s.before_ff; s.before_ff=None
        if b:
            for k in s.FF_KEYS: getattr(s,k).set(b[k])
            for v,t in zip(s.v['atype'],b['atype']): v.set(t)
        else:                                                 # an imported BIN: back to the stock identity
            s.d08_stock(); s.lensid.set(s.lid_text(c.STOCK_LENSID)); s.fam07.set(' '.join('%02X'%b for b in c.STOCK_FAM07)); s.subtype.set(s.SUBS[1])
    def decl_changed(s):
        old,new=s.decl_now,s.decl.get()
        if old!=new:
            if old: s.keep(old)
            if old==1: s.ff_off()
            if old==2: s.native_off()
            if new==1: s.ff_on()
            if new==2: s.native_on()
            s.again(new); s.decl_now=new
        s.refresh()
    # ---- helpers ----
    def focal_changed(s,i):
        # the default of the defocus unit depends on the focal length: a field that still has the old one gets the new one
        try: f=int(s.v['focal'][i].get())
        except ValueError: return
        t=unit_text(c.unit_default(f)); v=s.v['nafunit'][i]
        if v.get().strip()==s.udef[i]: v.set(t)
        s.udef[i]=t
    def unit_tidy(s,i):
        # show the value that will be written (steps of 0.0025 mm)
        if not (s.decl.get()==2 and s.naf.get()): return
        v=s.v['nafunit'][i]
        try: v.set(unit_text(unit_of(v.get(),'')))
        except ValueError: pass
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
        for i in range(10): s.v['nafunit'][i].set(unit_text(p['nafunit'][i]))          # after the focal lengths
        for key in SLOT_KEYS:
            for i in range(10):
                x=p[EXT_KEYS[key]][i] if key in EXT_KEYS else []
                s.slots[key][i].set(' '.join('%02X'%b for b in p[key][i]+(x if any(x) else [])))
        s.len5.set(1 if p['len117'] else 0)
        t=c.fmt_f(c.code_to_f(p['fnmax'])); s.fn.set(t); s.orig[('fn',0)]=t
        t=c.fmt_f(c.code_to_f(p['fnmin'])); s.fnmin.set(t); s.orig[('fnmin',0)]=t
        for i in range(10): s.v['atype'][i].set(str(p['atype'][i]))
        s.lib14.set(p['lib14']); s.fl85.set(p['fl85']); s.ap20.set(p['ap20']); s.pl15.set('%02X'%p['pl15']); s.pl22.set('%02X'%p['pl22'])
        s.subtype.set(s.SUBS[p.get('subtype',1)]); s.lensid.set(s.lid_text(p['lensid'])); s.fam07.set(' '.join('%02X'%b for b in p['fam07']))
        s.proto.set(s.proto_text(p['proto'])); s.pl13.set(s.pl13_text(p['pl13']))
        s.decl_now=2 if p['native'] else 1 if p['ffa'] else 0; s.decl.set(s.decl_now); s.before_native=s.before_ff=s.before_naf=s.before_steady=None; s.kept={}; s.nine={}
        s.optsel.set(OPT_FILES[1 if p['optea9'] else 0]); s.eamax.set(ea_text(p['eamax'])); s.eamin.set(ea_text(p['eamin']))
        s.widen.set(p['widen']); s.wide.set('%g'%p['wide']); s.pd.set(p['pd']); s.pdph.set(PD_WAYS[0 if p['pdph'] else 1]); s.pdmm.set('%g'%p['pdmm']); s.pdsec.set(str(p['pdsec']))
        s.exact.set(p['exact']); s.steady.set(p['steady']); s.naf.set(p['naf']); s.naffirst.set('%g'%p['naffirst']); s.nafkeep.set(p['nafkeep']); s.nafwait.set(str(p['nafwait'])); s.naftol.set('%g'%p['naftol']); s.nafnear.set(str(p['nafnear'])); t='%.1f'%c.code_to_f(p['nafap']); s.nafap.set(t); s.orig[('nafap',0)]=t
        s.optfile.set(p['optfile']); s.drivescan.set(p['drivescan']); s.dsspeed.set(p.get('dsspeed',True)); s.dsabsorb.set(p.get('dsabsorb',True)); s.scanpwm.set(str(p['scanpwm'])); s.fnauto.set(True if stock else p['fnauto']); s.fnmode.set(2 if p['fnstep'] else 1 if p['fnsnap'] else 0)
        s.refresh()
    def lid_text(s,v):
        for t in LENS_IDS:
            if int(t[:4],16)==v: return t
        return '%04X'%v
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
    def fill_types(s,only=False):
        # full-frame A-mount lens for the focal length of each index (only: not where one has been filled in already)
        for i in range(10):
            try: f=int(s.v['focal'][i].get())
            except Exception: f=50
            if not only or s.v['atype'][i].get().strip() in ('',str(c.STOCK_ATYPE)): s.v['atype'][i].set(str(c.ff_type(f)))
    def stock_types(s):
        for i in range(10): s.v['atype'][i].set(str(c.STOCK_ATYPE))
    def d08_stock(s):
        s.stock_types()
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
    def slot_counts(s,key): return (6,9) if key in EXT_KEYS else (6,)
    def slot_row(s,i): s.row=i; s.slot_check()
    def slot_check(s):
        """number of bytes of every slot field while it is being typed: a wrong one turns red, the line below the table says why"""
        bad=[]; nine=[]; long=s.len5.get()
        for key,nm in zip(SLOT_KEYS,SLOT_NAMES):
            for i in range(10):
                t=s.slots[key][i].get(); b=row_bytes(t); want=s.slot_counts(key); w=''
                if t.strip():
                    if b is None: w='有看不懂的字，每個 byte 要是 2 位 hex，中間空格'
                    elif len(b) not in want:
                        w='填了 %d 個，要 %s 個'%(len(b),' 或 '.join(map(str,want)))
                    elif len(b)==9 and not long and i not in nine: nine.append(i)
                s.put(s.wslot[key,i],style='Bad.TEntry' if w else 'TEntry')
                if w: bad.append('索引 %d 的 %s %s'%(i,nm,w))
        if bool(nine)!=bool(s.bsix.winfo_manager()): s.bsix.pack(side='left',padx=8) if nine else s.bsix.pack_forget()
        if bad: s.put(s.sstat,foreground='#d00000',text='；'.join(bad[:2])+('……共 %d 格'%len(bad) if len(bad)>2 else '')+'。改好才能存檔'); return
        odd=[i for i in range(10) if s.slots['s05B'][i].get().strip() and row_pupils(row_bytes(s.slots['s05B'][i].get())) is None]
        if odd: s.put(s.sstat,foreground='#b05a00',text='索引 %s 的 0x05 slot B 數量正確，但算不出出瞳距離，機身讀不到這一組，請檢查'%'、'.join(map(str,odd))); return
        b=row_bytes(s.slots['s05B'][s.row].get()); t='數量都正確。'
        if b:
            p=row_pupils(b); t+='索引 %d 的 slot B 換算出瞳：中央 %.1f、像高 14.2 mm %.1f'%((s.row,)+tuple(p[:2]))
            t+=' mm' if not long else '、角落 %.1f mm'%p[2] if len(p)>2 else ' mm（只填 6 個，角落用同一個值）'
        if nine: t+='。105 只送前 6 個'+('' if s.decl.get()==2 else '，轉接環建議換')
        s.put(s.sstat,foreground='',text=t)
    def to_six(s):
        for key in EXT_KEYS:
            for i in range(10):
                b=row_bytes(s.slots[key][i].get())
                if b and len(b)==9: old=s.slots[key][i].get(); new=' '.join('%02X'%x for x in six_of(key,b)); s.nine[key,i]=(new,old); s.slots[key][i].set(new)
    def slot_defaults(s):
        for key in SLOT_KEYS:
            for i in range(10): s.slots[key][i].set(' '.join('%02X'%b for b in SLOT_DEFAULTS[key]))
    def drop_caps(s):
        try: cur=[int(x,16) for x in s.caps.get().replace(' ','').split(',') if x]
        except Exception: messagebox.showwarning('欄位不合規定','訊息 ID 必須是 hex，用逗號分隔'); return
        s.caps.set(','.join('%02X'%i for i in cur if i not in c.DROP_CAPS))
    def old_note(s,names):
        if names: messagebox.showinfo('舊選項已合併','這個檔案用了：%s。\n\n這些選項已經併入「新對焦程序」，不再單獨提供，存檔時會變回版本 32 的做法。\n要用新的做法，請勾選「新對焦程序」。只想讓鏡頭停得準，可以改勾「精準停止，停住後位置固定」。'%'、'.join(names))
    def load(s):
        fn=filedialog.askopenfilename(title='選擇 BIN',filetypes=[('BIN','*.bin'),('All','*.*')])
        if not fn: return
        try:
            raw=open(fn,'rb').read(); p,_=c.parse(raw); old=c.drop_old_options(p)
        except Exception as e:
            messagebox.showerror('匯入失敗',str(e)); return
        s.raw=raw; s.p=p; s.path=fn; s.fill(p); s.lbl.config(text='%s（%s）'%(os.path.basename(fn),'版本 %d'%p['ver'] if p['ver'] else '原廠'))
        s.old_note(old)
        if p.get('foreign'): messagebox.showwarning('有不認得的修改','這個檔案的原廠程式區，和原廠 V1.03 有本工具不認得的差異（不是本工具產生的修改）。\n\n存檔時這些差異會原樣保留；如果不確定來源，請改匯入原廠 BIN。')
    def collect(s):
        """read all fields -> params; blank = keep original; raise ValueError on bad input"""
        if s.p is None: raise ValueError('請先匯入 BIN')
        p={k:(list(v) if isinstance(v,list) else v) for k,v in s.p.items()}
        ev=0.3 if s.ev.get()==0 else 0.5; p['ev']=ev; p['stop']=s.stop.get(); p['optfile']=s.optfile.get(); p['drivescan']=s.drivescan.get(); p['dsspeed']=s.dsspeed.get(); p['dsabsorb']=s.dsabsorb.get(); p['unit']=s.unit.get(); p['pid']=s.pid.get(); p['rechist']=s.rechist.get(); p['posfix']=s.posfix.get(); p['native']=s.decl.get()==2; p['ffa']=s.decl.get()==1; p['naf']=s.naf.get(); p['exact']=s.exact.get(); p['steady']=s.steady.get(); p['optea9']=s.optsel.get()==OPT_FILES[1]; p['len117']=bool(s.len5.get())
        for k in ('nafunit','x05A','x05B'): p[k]=[list(x) if isinstance(x,list) else x for x in p[k]]
        try: p['caps']=sorted(set(int(x,16) for x in s.caps.get().replace(' ','').split(',') if x))
        except Exception: raise ValueError('宣告的訊息 ID 必須是 hex，用逗號分隔（例如 01,02,05）')
        def num(txt,lo,hi,what,base=10):
            try: v=int(txt.strip(),base)
            except Exception: raise ValueError('%s 必須是整數%s'%(what,'（hex）' if base==16 else ''))
            if not lo<=v<=hi: raise ValueError('%s 超出範圍 %s–%s'%(what,hex(lo) if base==16 else lo,hex(hi) if base==16 else hi))
            return v
        def fval(txt,what,hi=22.6):
            import unicodedata,re
            t=unicodedata.normalize('NFKC',txt).strip().lower().replace(',','.').replace('。','.')
            t=re.sub(r'^(f/|f|f-|f\s*)','',t).strip()
            try: f=float(t)
            except Exception: raise ValueError('%s 必須是 f 值數字（例如 1.6、2.8 或 f/1.6），你輸入的是「%s」'%(what,txt))
            if not 1.0<=f<=hi+0.1: raise ValueError('%s 超出範圍 f/1.0–f/%g'%(what,hi))
            return f
        def put(w,key,fn,i=None):
            # a greyed-out field keeps its value; if that cannot be read, the old one stays (nobody could correct it there)
            try: x=fn()
            except ValueError:
                if str(w.cget('state'))!='disabled': raise
                return
            if i is None: p[key]=x
            else: p[key][i]=x
        for k,v,lo,hi,w in (('kick',s.kick,0,5040,'起步推力'),('creep',s.creep,0,5040,'維持推力'),('tol',s.tol,0,50,'到位容許'),('donems',s.donems,0,100,'完成回報時間'),('kd',s.kd,0,c.KD_MAX,'PID 微分增益'),('scanpwm',s.scanpwm,300,5040,'掃描推力上限')):
            if v.get().strip(): put(s.motor[k],k,lambda: num(v.get(),lo,hi,w))
        def easel(txt,hi,what):
            return 0 if txt.strip()==EA_TAB else min(hi,round(fval(txt,what,hi),1))
        for k,v,hi,w,e in (('eamax',s.eamax,22.6,'光學檔的最大光圈',s.weap[0]),('eamin',s.eamin,45,'光學檔的最小光圈',s.weap[1])):
            if v.get().strip(): put(e,k,lambda: easel(v.get(),hi,w))
        p['widen']=s.widen.get()
        def wide(t):
            try: x=float(t.replace(',','.'))
            except ValueError: raise ValueError('放寬後的停止容許必須是數字（mm，例如 0.04）')
            if not c.WIDE_MIN-1e-9<=x<=c.WIDE_MAX+1e-9: raise ValueError('放寬後的停止容許超出範圍 %g–%g mm'%(c.WIDE_MIN,c.WIDE_MAX))
            return round(c.wide_steps(x)*c.UNIT_MM,4)
        p['pd']=s.pd.get(); p['pdph']=s.pdph.get()==PD_WAYS[0]
        def dist(t):
            try: x=float(t.replace(',','.'))
            except ValueError: raise ValueError('「相位／對比優先」的範圍必須是數字（mm，例如 0.15）')
            if not c.PD_MIN-1e-9<=x<=c.PD_MAX+1e-9: raise ValueError('「相位／對比優先」的範圍超出 %g–%g mm'%(c.PD_MIN,c.PD_MAX))
            return round(x,2)
        if s.pdmm.get().strip(): put(s.wpdm,'pdmm',lambda: dist(s.pdmm.get().strip()))
        if s.pdsec.get().strip(): put(s.wpds,'pdsec',lambda: num(s.pdsec.get(),1,c.PD_SMAX,'「相位／對比優先」的秒數'))
        if s.wide.get().strip(): put(s.wwide,'wide',lambda: wide(s.wide.get().strip()))
        if s.nafnear.get().strip(): put(s.wnear,'nafnear',lambda: num(s.nafnear.get(),0,500,'最近對焦距離（cm）'))
        if p['native'] and p['naf']:
            if s.nafwait.get().strip(): p['nafwait']=num(s.nafwait.get(),0,255,'「停住後最久幾秒重新確認」的秒數')
            t=s.naffirst.get().strip().replace(',','.')
            if t:
                try: x=float(t)
                except Exception: raise ValueError('「第一次停住」必須是數字（秒）')
                if not 0.7<=x<=25: raise ValueError('「第一次停住」超出範圍 0.7–25 秒')
                p['naffirst']=round(x,1)
            p['nafkeep']=bool(s.nafkeep.get())
            t=s.naftol.get().strip().replace(',','.')
            if t:
                try: x=float(t)
                except Exception: raise ValueError('連續對焦容許必須是數字（單位 0.01 mm）')
                if not 2<=x<=20: raise ValueError('連續對焦容許超出範圍 2–20（單位 0.01 mm）')
                p['naftol']=round(x*4)/4.0
            t=s.nafap.get()
            if t.strip() and t!=s.orig.get(('nafap',0)): p['nafap']=c.code_from_grid(c.snap_grid(fval(t,'回報光圈'),ev),ev)
        for i in range(10):
            t=s.v['sel'][i].get()
            if t.strip() and t!=s.orig.get(('sel',i)): p['sel'][i]=round(fval(t,'索引%d 鏡頭選擇光圈'%i),2)
            elif t.strip()=='' : pass
            t=s.v['name'][i].get()
            if t!='' : p['name'][i]=t
            for k,lo,hi,w in (('focal',1,255,'焦距'),('defocus',0,255,'離焦比例')):
                t=s.v[k][i].get()
                if t.strip():
                    try: put(s.ent[k][i],k,lambda: num(t,lo,hi,'索引%d %s'%(i,w)),i)
                    except ValueError:
                        if not (k=='defocus' and p['native'] and p['naf']): raise          # not on the screen now
            t=s.v['nafunit'][i].get()
            if t.strip():
                try: p['nafunit'][i]=unit_of(t,'索引%d 離焦單位'%i)
                except ValueError:
                    if p['native'] and p['naf']: raise
            t=s.v['xpd'][i].get().strip()
            if t:
                try: x=float(t.replace(',','.'))
                except Exception: raise ValueError('索引%d 出瞳距離必須是數字（mm）'%i)
                if not 10.0<=x<=273.0: raise ValueError('索引%d 出瞳距離超出範圍 10–273 mm'%i)
                p['xpd'][i]=round(x,1)
            for k,w in (('maxap','最大光圈'),('minap','最小光圈')):
                t=s.v[k][i].get()
                if t.strip() and t!=s.orig.get((k,i)):
                    put(s.ent[k][i],k,lambda: c.code_from_grid(c.snap_grid(fval(t,'索引%d %s'%(i,w)),ev),ev),i)
        import re as _re
        for key,nm in zip(SLOT_KEYS,SLOT_NAMES):
            for i in range(10):
                t=s.slots[key][i].get()
                if not t.strip(): continue
                parts=[x for x in _re.split(r'[\s,]+',t.strip()) if x]
                n=len(parts); ext=EXT_KEYS.get(key)
                if n!=6 and not (ext and n==9): raise ValueError('索引%d %s 需要%s（hex，例如 26 E1 F6 F6 F6 F5），目前是 %d 個'%(i,nm,' 6 個或 9 個 byte' if ext else '剛好 6 個 byte',n))
                b=[num(x,0,255,'索引%d %s 的 byte'%(i,nm),16) for x in parts]; p[key][i]=b[:6]
                if ext: p[ext][i]=b[6:] or [0,0,0]
        t=s.lensid.get().split('=')[0].strip()
        if t: p['lensid']=num(t[2:] if t.lower().startswith('0x') else t,0,0xFFFF,'0x07 Lens ID',16)
        t=s.fam07.get().strip()
        def fam(t):
            parts=[x for x in _re.split(r'[\s,]+',t) if x]
            if len(parts)!=4: raise ValueError('0x07 pl[15..18] 需要剛好 4 個 byte（hex，例如 1A 3C 9C 79），目前是 %d 個'%len(parts))
            return [num(x,0,255,'0x07 pl[15..18] 的 byte',16) for x in parts]
        if t: put(s.wfam,'fam07',lambda: fam(t))
        t=s.proto.get().split('=')[0].strip()
        if t:
            parts=[x for x in _re.split(r'[\s,]+',t) if x]
            if len(parts)!=2: raise ValueError('0x07 pl[2..3] 需要剛好 2 個 byte（hex，低位元組在前，例如 20 01），目前是 %d 個'%len(parts))
            lo,hi=[num(x,0,255,'0x07 pl[2..3] 的 byte',16) for x in parts]; p['proto']=lo|hi<<8
        t=s.pl13.get().split('=')[0].strip()
        if t: put(s.w08[3],'pl13',lambda: num(t[2:] if t.lower().startswith('0x') else t,0,255,'0x08 pl[13]',16))
        p['subtype']=int(s.subtype.get()[0])
        for i in range(10):
            t=s.v['atype'][i].get().strip()
            if t: put(s.ent['atype'][i],'atype',lambda: num(t,0,65535,'索引%d A 接環 LensType'%i),i)
        for k,w,e in (('pl15','0x08 pl[15]',s.w08[0]),('pl22','0x08 pl[22]',s.w08[1])):
            t=getattr(s,k).get().strip()
            if t: put(e,k,lambda: num(t,0,255,w,16))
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
            a=c.tol_advice(p)
            if a and not messagebox.askyesno('容許的關係不對','\n\n'.join(t+'。' for t,_ in a)+'\n\n要改的話請按「否」，回到視窗按「照建議改」。\n仍要照現在的值存檔嗎？'): return
        except ValueError as e:
            messagebox.showwarning('欄位不合規定，未修改 BIN 檔',str(e)); return
        except Exception as e:
            messagebox.showerror('錯誤',repr(e)); return
        fn=filedialog.asksaveasfilename(title='另存新檔',defaultextension='.bin',filetypes=[('BIN','*.bin')])
        if not fn: return
        why=write_checked(fn,out); path=os.path.normpath(fn)
        if why:
            messagebox.showerror('存檔失敗','BIN 沒有存成功：\n%s\n\n原因：%s。\n\n請不要刷入這個檔案，內容可能是舊的或不完整。請換一個檔名或資料夾再存一次。'%(path,why)); return
        naf=p['native'] and p['naf']; d=DECL[2 if p['native'] else 1 if p['ffa'] else 0]
        if p['ffa']: d+='（LA-EA%d）'%(3 if p['lensid']==3 else 5)
        if naf: d+='（新對焦程序）'
        f='不送' if not (p['optfile'] or naf) else '原本的' if not p['optea9'] else '比照 EA9，最大光圈 %s，最小光圈 %s'%tuple(EA_TAB if x==0 else 'f/'+ea_text(x) for x in (p['eamax'],p['eamin']))
        messagebox.showinfo('完成','已另存，讀回比對正確：\n%s\n\n%d bytes，版本 %d，省電睡眠：%s\n宣告成：%s\n精準停止：%s\n光學檔：%s\n0x05：%s\n%s刷入前請先備份原廠韌體。'%(path,len(out),c.HDR_VER,'開' if p['stop'] else '關',d,'開（包含在新對焦程序）' if naf else '開，加強對焦穩定度（最近對焦 %s）'%('%d cm'%p['nafnear'] if p['nafnear'] else '0 = 整段行程') if p['steady'] and not p['native'] else '開' if p['exact'] else '關',f,('117 bytes'+('（A6300 等舊機身 105）' if naf else '') if p['len117'] else '105 bytes'),'' if same_file(fn,s.path) else '原檔沒有被修改。'))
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
            d.setdefault('native',False); d.setdefault('natspeed',True); d.setdefault('natnow',False); d.setdefault('ea9',False); d.setdefault('soft',False); d.setdefault('naf',False); d.setdefault('exact',False); d.setdefault('steady',False)        # files written before version 30
            old41='optea9' not in d; d.setdefault('optea9',bool(d['native'] and d['naf'])); d.setdefault('eamax',c.EA_MAX); d.setdefault('eamin',c.EA_MIN); d.setdefault('ffa',False); d.setdefault('naffirst',c.NAF_DEF['naffirst']); d.setdefault('nafkeep',c.NAF_DEF['nafkeep'])
            d.setdefault('widen',False); d.setdefault('wide',c.WIDE_DEF); d.setdefault('pdph',False); d.setdefault('pd',False); d.setdefault('pdmm',c.PD_MM); d.setdefault('pdsec',c.PD_SEC)          # files written before version 59 / 60
            d.setdefault('len117',bool(d['native'] and d['naf']))          # files written before version 58
            for k in ('x05A','x05B'): d.setdefault(k,[[0]*3 for _ in range(10)])
            p=dict(s.p); p.update({k:v for k,v in d.items() if k in p and k not in s.SKIP_KEYS}); p['ver']=c.HDR_VER
            if 'nafunit' not in d: p['nafunit']=[c.unit_default(x) for x in p['focal']]
            if old41 and not p['native']: p['ffa']=c.ff_fault(p) is None        # the old button "LA-EA3 + A-mount lens"
            old=c.drop_old_options(p); c.validate(dict(p))
        except Exception as e:
            messagebox.showerror('讀取失敗',str(e)); return
        s.p=p; s.fill(p)
        messagebox.showinfo('完成','已讀取設定：%s\n畫面上的值已換成設定檔的內容，按「另存新檔」才會產生 BIN。'%os.path.basename(fn))
        s.old_note(old)
if __name__=='__main__':
    App().mainloop()
