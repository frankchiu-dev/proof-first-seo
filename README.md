# SEO Agent Starter Kit

白話文商學院《超越通用 AI：打造真正有效的 SEO 工作流》實作工具包。

用 6 組 Agent Skills 做 22 項 SEO 檢測。從搜尋點擊、關鍵字排名到孤島頁面，每項都附可重算的練習資料與標準答案。支援 Codex、Claude Code，也有可個別上傳的 Claude Skill 壓縮檔。

**[下載整套 ZIP](https://github.com/frankchiu-dev/seo-agent-starter-kit/archive/refs/heads/main.zip)** · [22 組中文指令](22_檢測指令.txt) · [資料格式](資料欄位.md) · [安裝與連線](04_操作指令.md)

## 第一次練習

1. 完整解壓縮，開啟 `開始使用.html`。沒有 Python 也可以直接查看示範報表。
2. 要自己重算，請使用 Python 3.10 以上，在解壓縮後的資料夾中開啟終端機。離線練習只使用標準函式庫，無須 GSC 帳號、網站或付費 SEO 工具。
3. 執行下列指令，看到 `PASS 22 checks` 後，開啟新產生的 `report_…/report.html`。

**Windows**
```powershell
py -X utf8 run.py --verify
```

**macOS / Linux**
```bash
python3 run.py --verify
```

先試兩題。第 01 項能否驗出電腦少 40 次點擊、手機少 10 次？第 38 項找出的 3 個首頁無法抵達的網址，為什麼只有 1 個完全沒有連入？[查看答案](answers/核對表.txt)

## 選擇 Skill

| Skill | 檢測編號與內容 |
| --- | --- |
| [seo-traffic](skills/seo-traffic/SKILL.md) | 01 點擊下降、05 國家、06 品牌詞、07 分類、08 集中度、09 新舊文章 |
| [seo-keywords](skills/seo-keywords/SKILL.md) | 11 排名 11～20、12 排名 4～10、13 零點擊、15 新增查詢、16 曝光成長 |
| [seo-monitor](skills/seo-monitor/SKILL.md) | 03 點擊異常、27 核心詞、28 掉出前十、29 連續退步 |
| [seo-site](skills/seo-site/SKILL.md) | 31 失效連結、34 網站地圖、37 JS 渲染、38 孤島頁面、45 標題與摘要 |
| [seo-inspection](skills/seo-inspection/SKILL.md) | 33 Google 已保存的索引狀態 |
| [seo-ai](skills/seo-ai/SKILL.md) | 48 Google 生成式 AI 搜尋曝光、點擊與點擊率 |

只跑其中一組或指定項目，Windows 請將 `python3` 換成 `py -X utf8`。

```bash
python3 run.py --only site --verify
python3 run.py --only 11,13 --verify
```

## 安裝到自己的 AI 專案

選擇需要的一行。末尾的 `.` 表示目前資料夾，也可換成另一個現有專案的路徑。安裝器遇到同名資料夾會停止。

```bash
python3 install.py codex .
python3 install.py claude .
```

重開該專案的工作階段，輸入「用 seo-site 跑離線驗證，解釋哪些頁面從首頁走不到，附上 CSV。」

Claude 聊天版如已開放自訂 Skills 和程式執行，可從 [claude_uploads](claude_uploads) 下載並上傳單一 ZIP。一般聊天環境的網路與排程能力取決於帳號設定。

## 換成真實資料

參照[操作指令](04_操作指令.md)建立獨立資料夾、填寫 `config.json` 並放入真實報表。移除 `--verify`，例如 `python3 run.py --data my_data --only 11,12,13`。需要 Excel 時安裝 openpyxl 並加上 `--xlsx`。

- GSC 明細可能不完整，缺列不補零。流量變化無法單獨證明原因。
- 網站檢查只用於有權檢測的目標。報表只涵蓋實際取得的網頁。
- API、MCP、瀏覽器渲染與排程均為選用。請使用自己的授權，妥善保管憑證。不要提交客戶資料、金鑰或實際報表。

