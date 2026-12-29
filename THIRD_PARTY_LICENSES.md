# 用到的其他專案的授權

本專案用 MIT 授權（見 [LICENSE](LICENSE)）。下面列出取自或改寫自其他專案的部分，以及它們的授權聲明。

## unclemate/E-mount-impl-on-Techart-EA9

https://github.com/unclemate/E-mount-impl-on-Techart-EA9 （Techart LM-EA9 的開源韌體）

| 本專案的位置 | 內容 | 來源 |
| --- | --- | --- |
| `pronto_core.py`：`EA9_08` | 訊息 0x08 的內容 | EA9 韌體的 0x08 範本 |
| `pronto_core.py`：`naf_file()`、`optical_file()`、`auto_xpd()` | 光學檔（0x3B）的版面與數值、依焦距的預設出瞳距離 | `tools/gen_optical.py` |
| `pronto_core.py`：`_dist_code()`；`native_af/naf.c`：`lg()`、`dmm()`、`dcode()`、`dcoarse()` | 對焦距離的換算 | `src/focus_dist.c` |
| `native_af/naf.c`：0x05、0x06 的送出時機、畫面內的位置與預測位置 | 做法參考，程式另外寫 | `src/emount.c`、`src/main.c` |

```
MIT License

Copyright (c) 2026 Aylwin Wei

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## weiziqian/E-mount-protocol-RE

https://github.com/weiziqian/E-mount-protocol-RE （Sony E 接環協定的逆向文件）

訊息格式、欄位與規則依據這份文件；[PROTOCOL_NOTES.md](PROTOCOL_NOTES.md) 是在它的基礎上補充的實測筆記。

```
MIT License

Copyright (c) 2026 weiziqian

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 沒有放在這個專案裡的套件

執行時用 pip 安裝 [keystone-engine](https://www.keystone-engine.org)（組譯器；GPLv2 加上給開源專案的例外，或商業授權，Python 綁定是 BSD），打包時另外用 [PyInstaller](https://pyinstaller.org)。`build_exe.bat` 做出來的 exe 裡面含有 Keystone，散布 exe 時要依 Keystone 的授權。

量測工具 PRONTO_Measure 另外用 [NumPy](https://numpy.org)（BSD 3-Clause）和 [opencv-python-headless](https://github.com/opencv/opencv-python)（套件是 MIT，OpenCV 是 Apache 2.0，內附的 FFmpeg 是 LGPL 2.1）。它的 exe 裡面含有這些套件和 Keystone，散布時一樣要依它們的授權。
