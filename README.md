# PRONTO V1.03 firmware editor

Windows GUI that patches the **Fotodiox PRONTO (LM-SNE-PRN-MKII, Leica M → Sony E autofocus adapter) firmware V1.03** to change what the adapter reports to the camera and how it drives focus.

Fotodiox PRONTO（LM-SNE-PRN-MKII）V1.03 韌體編輯器：匯入原廠 BIN，修改轉接環回報給機身的鏡頭資料與對焦行為，另存新檔。

Made with [Claude](https://claude.ai) (Anthropic). 韌體分析、補丁程式與 GUI 由 st90115 與 Claude 合作完成，st90115 在 A6300、A7 IV 上實機測試。

> **不含原廠韌體。** 請自備 `Fotodiox_LM-SONYE_MkII_V103.bin`。修改韌體有讓轉接環無法使用的風險，使用後果自負。本專案與 Fotodiox、Sony 無關。

## 功能

- 每個鏡頭索引：Fn 選鏡頭用的光圈、名稱、焦距、最大／最小光圈、離焦比例、出瞳距離、0x05／0x28 的 slot A／B
- Fn 光圈範圍與回報方式、光圈刻度（1/3 或 1/2 檔）
- 省電睡眠：相機關機（0x16）或沒回應（剛裝上、換電池、握手中斷）時進 STOP，關 ADC，控制腳固定、其餘腳設類比
- PID 規則、起步／維持推力、微分增益、到位容許、位置單位 1:1
- 完成回報時間：到位並停穩幾 ms 就回報，不必等原廠每 100 ms 一次的檢查（0 = 原廠方式）
- 0x01 能力宣告清單（移除未實作的 ID）
- 記錄歷史修正、位置回報修正
- 固定套用的修正：PID 累積推力方向相反時清掉、移動途中目標已到位時先煞車、過長或不完整的移動指令、損壞的鏡頭編號記錄、醒來後的 Fn 狀態
- 依出瞳距離計算 0x05 slot B（64 ÷ 出瞳距離 mm，和焦距無關）；光學檔的出瞳用同一個換算。出瞳距離可以[用兩張照片估算](#用兩張照片估算出瞳距離)
- 轉接環身分欄位（實驗）：0x07 Lens ID、特徵碼、協議版本、subtype；0x08 的 A 接環 LensType、各旗標與 pl[13]
- 光學檔 0x3D／0x3A／0x3B（實驗）
- Drive 0x3C／掃描 0x1F（讓對比對焦能在行程兩端找焦）
- 設定檔儲存／讀取、存檔後讀回比對、GUI 以外修改的偵測
- 視窗內建每個欄位的說明

每個欄位的意義寫在視窗右側的「說明」，其他見 [README.txt](README.txt)。

## 實機結果（A6300、A7 IV）

| 項目 | 結果 |
|---|---|
| 省電睡眠 | A6300：睡 9 小時掉不到 1%，相機沒開機時也不再掉電（原本沒睡著約 20 mA）；A7 IV 關機後也進 STOP |
| Fn 選鏡頭 | A6300 需精簡宣告清單，關機再開後 EXIF 是新鏡頭，名稱沒有殘字；A7 IV 不支援原廠的選鏡頭流程 |
| Drive／掃描 | A6300 對比對焦在最遠端可以找回焦點；掃描推力上限 5040 時多數半按一次即對焦；掃描中短按 Fn 可以取消 |
| 完成回報時間 | 設定後對焦變快 |
| 到位先煞車、醒來後的 Fn 狀態、存檔檢查（版本 25） | 測試正常 |
| 光學檔 | A6300、A7 IV 沒有看到效果 |
| 0x05 slot B | A6300 對比對焦：值正確時畫面邊緣到中心都能對焦。目前的公式（64 ÷ 出瞳距離）是從韌體與鏡頭資料推得的，還沒有實機比較 |
| 轉接環身分欄位 | A6300：改 Lens ID、特徵碼、A 接環欄位，相位對焦範圍沒有變大；subtype 2 會被當成手動鏡頭 |
| 對比對焦 AF-C | 轉接環模式下機身只開放 AF-S（原廠韌體也一樣） |

## 使用

```
pip install keystone-engine
python pronto_gui.py
```

打包 exe：執行 `build_exe.bat`（PyInstaller，建議 Python 3.12、英文路徑）。

## 用兩張照片估算出瞳距離

轉接環把鏡頭往前推時畫面會放大；出瞳離感光元件越近，放大越多。所以「不伸出」和「最伸出」各拍一張，比較大小就能估算出瞳距離。

1. 相機固定，對著 3 m 以外、細節多的景物。光圈 f/16，鏡頭的對焦環轉到無限遠，之後都不要動。
2. 在自動對焦時短按 Fn：轉接環縮到最近端（不伸出），拍第 1 張。
3. 再短按一次 Fn：伸到最遠端（最伸出），拍第 2 張。這張會模糊，不影響量測。拍完長按 Fn 2 秒回到自動對焦。
4. 在兩張照片量同樣兩個點的距離（選左右各一個、離中心遠的點），放大率 r = 第 2 張 ÷ 第 1 張。
5. 出瞳距離（mm）≈ 4.4 ÷ (r − 1)。例如 4000 px 變成 4456 px，r = 1.114，出瞳約 39 mm。
6. 把結果填進 GUI 的「出瞳距離」，再按「依出瞳距離算 0x05 slot B」。

| 第 2 張放大 | 出瞳距離 |
|---|---|
| 8% | 約 55 mm |
| 10% | 約 44 mm |
| 13% | 約 34 mm |
| 15% | 約 29 mm |

- 4.4 mm 是實測的那一支轉接環的行程；韌體的上限是 5.0 mm，每支可能不同。誤差約 ±10%。
- 景物比 3 m 近時改用：1 ÷ ((r − 1) ÷ 4.4 − 1 ÷ 景物距離)，距離單位 mm。
- 實測 Voigtländer VM 15mm f/4.5 III 約 40 mm。

## 原理

韌體是 STM32F4 映像（基底 0x08020000，檔案 = 16 bytes 檔頭 + 映像）。`pronto_core.py` 用 keystone 組譯 Thumb 補丁，原廠位址以 `b.w` 跳到附加在 0x08023714 之後的程式，並寫入保存 GUI 設定的標頭（標記 PRN2，版本 24 以前是 PRNT）；匯入時把掛鉤還原成原廠再重建，所以本工具產生的檔案（標頭版本 17 以上）可以再匯入編輯；更早的測試版輸出檔不支援，請改匯入原廠 BIN。`pronto_gui.py` 是 tkinter 視窗。

## 機身通訊協定分析

在 PRONTO 與 A6300、A7 IV 上觀察到的機身通訊協定行為（關機與開機的線路序列、簡短握手、轉接環身分、宣告與對焦記錄的關係等），以 [weiziqian/E-mount-protocol-RE](https://github.com/weiziqian/E-mount-protocol-RE) 為基礎整理在 [PROTOCOL_NOTES.md](PROTOCOL_NOTES.md)。

## 參考

E 接環協定與 Techart EA9 的實作：

- [unclemate/E-mount-impl-on-Techart-EA9](https://github.com/unclemate/E-mount-impl-on-Techart-EA9)
- [weiziqian/E-mount-impl-on-Techart-EA9](https://github.com/weiziqian/E-mount-impl-on-Techart-EA9)
- [weiziqian/E-mount-protocol-RE](https://github.com/weiziqian/E-mount-protocol-RE)

這些專案的程式碼沒有包含在這裡。
