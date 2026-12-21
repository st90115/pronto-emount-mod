# PRONTO V1.03 firmware editor

Windows GUI that patches the **Fotodiox PRONTO (LM-SNE-PRN-MKII, Leica M → Sony E autofocus adapter) firmware V1.03** to change what the adapter reports to the camera and how it drives focus.

Fotodiox PRONTO（LM-SNE-PRN-MKII）V1.03 韌體編輯器：匯入原廠 BIN，修改轉接環回報給機身的鏡頭資料與對焦行為，另存新檔。

Made with [Claude](https://claude.ai) (Anthropic). 韌體分析、補丁程式與 GUI 由 st90115 與 Claude 合作完成，st90115 在 A6300、A7 IV 上實機測試。

> **不含原廠韌體。** 請自備 `Fotodiox_LM-SONYE_MkII_V103.bin`。修改韌體有讓轉接環無法使用的風險，使用後果自負。本專案與 Fotodiox、Sony 無關。

## 功能

- 每個鏡頭索引：Fn 選鏡頭用的光圈、名稱、焦距、最大／最小光圈、離焦比例、出瞳距離、0x05／0x28 的 slot A／B
- Fn 光圈範圍與回報方式、光圈刻度（1/3 或 1/2 檔）
- 省電睡眠：相機關機（0x16）或沒回應（剛裝上、換電池、握手中斷）時進 STOP，關 ADC，控制腳固定、其餘腳設類比
- PID 規則、起步／維持推力、到位容許、位置單位 1:1
- 0x01 能力宣告清單（移除未實作的 ID）
- 記錄歷史修正、位置回報修正
- 光學檔 0x3D／0x3A／0x3B（實驗）
- Drive 0x3C／掃描 0x1F（讓對比對焦能在行程兩端找焦）
- 設定檔儲存／讀取、GUI 以外修改的偵測

細節見 [README.txt](README.txt)。

## 實機結果（A6300、A7 IV）

| 項目 | 結果 |
|---|---|
| 省電睡眠 | A6300：睡 9 小時掉不到 1%，相機沒開機時也不再掉電（原本沒睡著約 20 mA）；A7 IV 關機後也進 STOP |
| Fn 選鏡頭 | A6300 需精簡宣告清單；A7 IV 不支援原廠的選鏡頭流程 |
| Drive／掃描 | A6300 對比對焦在最遠端可以找回焦點；掃描推力上限 5040 時多數半按一次即對焦 |
| 光學檔 | A6300、A7 IV 沒有看到效果 |
| 對比對焦 AF-C | 轉接環模式下機身只開放 AF-S（原廠韌體也一樣） |

## 使用

```
pip install keystone-engine
python pronto_gui.py
```

打包 exe：執行 `build_exe.bat`（PyInstaller，建議 Python 3.12、英文路徑）。

## 原理

韌體是 STM32F4 映像（基底 0x08020000，檔案 = 16 bytes 檔頭 + 映像）。`pronto_core.py` 用 keystone 組譯 Thumb 補丁，原廠位址以 `b.w` 跳到附加在 0x08023714 之後的程式，並寫入保存 GUI 設定的 PRNT 標頭；匯入時把掛鉤還原成原廠再重建，所以任何版本產生的檔案都能重新編輯。`pronto_gui.py` 是 tkinter 視窗。

## 機身通訊協定分析

在 PRONTO 與 A6300、A7 IV 上觀察到的機身通訊協定行為（關機與開機的線路序列、簡短握手、轉接環身分、宣告與對焦記錄的關係等），以 [weiziqian/E-mount-protocol-RE](https://github.com/weiziqian/E-mount-protocol-RE) 為基礎整理在 [PROTOCOL_NOTES.md](PROTOCOL_NOTES.md)。

## 參考

E 接環協定與 Techart EA9 的實作：

- [unclemate/E-mount-impl-on-Techart-EA9](https://github.com/unclemate/E-mount-impl-on-Techart-EA9)
- [weiziqian/E-mount-impl-on-Techart-EA9](https://github.com/weiziqian/E-mount-impl-on-Techart-EA9)
- [weiziqian/E-mount-protocol-RE](https://github.com/weiziqian/E-mount-protocol-RE)

這些專案的程式碼沒有包含在這裡。
