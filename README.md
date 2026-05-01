# Local Telegram Paper Reader

這是一個本機優先、用 Docker 啟動的 Telegram 論文閱讀機器人。

它會把 PDF 論文匯入本機資料夾與 SQLite 資料庫，擷取原始文字、段落、章節、圖片/表格頁面與 caption，然後透過 Telegram 一小段一小段送給你閱讀。

這個專案不是 AI 摘要、翻譯或解釋工具。機器人顯示的論文內容會盡量保留 PDF 原文，不會改寫成中文說明。

## 你需要準備

- Docker Desktop，或已安裝 Docker CLI 與 Docker Compose。
- 一個 Telegram 帳號。
- 一個用 BotFather 建立的 Telegram bot token。
- 文字型 PDF 論文。掃描影像型 PDF 在 MVP 版本不支援 OCR，會被標記為 `unsupported_scanned`。

## 1. 建立 Telegram 機器人

1. 打開 Telegram，搜尋 `@BotFather`。
2. 傳送 `/start`。
3. 傳送 `/newbot`。
4. 依照 BotFather 指示輸入：
   - Bot 顯示名稱，例如 `Paper Reader Local`。
   - Bot username，必須以 `bot` 結尾，例如 `my_paper_reader_bot`。
5. BotFather 會回傳一段 token，格式大約像：

```text
1234567890:AAExampleTokenExampleTokenExample
```

請保存這段 token。不要把 token 上傳到 Git，也不要貼給其他人。

## 2. 設定專案環境變數

在專案根目錄建立 `.env`：

```powershell
Copy-Item .env.example .env
```

用文字編輯器打開 `.env`，至少填入：

```env
TELEGRAM_BOT_TOKEN=你的_BotFather_token
ALLOWED_TELEGRAM_USER_IDS=你的_Telegram_user_id
APP_ENV=local
TZ=Asia/Taipei
DATABASE_PATH=/app/data/db/app.sqlite3
CONFIG_PATH=/app/config/config.yaml
LOG_LEVEL=INFO
```

`TELEGRAM_BOT_TOKEN` 是 BotFather 給你的 token。

`ALLOWED_TELEGRAM_USER_IDS` 建議一定要設定，避免知道 bot username 的其他人也能使用你的本機 bot。多個使用者可以用逗號分隔：

```env
ALLOWED_TELEGRAM_USER_IDS=111111111,222222222
```

如果你不知道自己的 Telegram user ID，可以先填：

```env
ALLOWED_TELEGRAM_USER_IDS=0
```

啟動 bot 後，在 Telegram 對你的 bot 傳送 `/start`。它會拒絕你，並顯示你的 Telegram user ID。把那個數字填回 `.env` 後重新啟動即可。

如果 `ALLOWED_TELEGRAM_USER_IDS` 留空，這個專案目前會允許任何能找到你的 bot 的 Telegram 使用者操作它；不建議長期這樣使用。

## 3. 用 Docker 啟動

第一次啟動請在專案根目錄執行：

```powershell
docker compose build
docker compose up -d
```

查看 bot 啟動狀態：

```powershell
docker compose logs -f
```

看到類似 `Starting Telegram long polling.` 就代表 Docker 裡的 bot 已經開始向 Telegram 收訊息。

停止服務：

```powershell
docker compose down
```

重新啟動：

```powershell
docker compose up -d
```

## 4. Telegram 與 Docker 是怎麼串起來的

這個專案不需要公開網址，也不需要設定 webhook。

流程是：

1. 你用 BotFather 建立 Telegram bot，拿到 token。
2. 你把 token 寫進本機 `.env`。
3. Docker Compose 啟動 Python bot 容器。
4. 容器讀取 `.env` 裡的 `TELEGRAM_BOT_TOKEN`。
5. bot 使用 Telegram long polling 主動連到 Telegram。
6. 你在 Telegram 傳 `/start`、PDF 或按按鈕時，容器會收到更新並寫入本機 SQLite。

也就是說，Telegram 負責傳訊息，Docker 容器負責處理 PDF 與保存閱讀進度。本機資料會留在 `data/` 底下。

## 5. 匯入 PDF 的兩種方式

### 方法 A：直接傳 PDF 給 Telegram bot

1. 在 Telegram 打開你建立的 bot。
2. 傳送 `/start`。
3. 直接把 PDF 以「文件」形式傳給 bot。
4. bot 會匯入 PDF、解析文字、建立閱讀 chunks。
5. 匯入成功後，用 `/papers` 選擇論文開始閱讀。

### 方法 B：把 PDF 放進本機 inbox

把 PDF 複製到：

```text
data/inbox/
```

然後在 Telegram 對 bot 傳：

```text
/scan
```

`/scan` 會掃描 `data/inbox/`，計算 PDF 的 SHA-256 hash，並把檔案記錄到 SQLite。

接著傳：

```text
/import
```

選擇要匯入的 PDF。匯入後，用：

```text
/papers
```

選擇論文並開始閱讀。

## 6. 常用 Telegram 指令

- `/start`：註冊目前 Telegram 使用者，顯示主選單。
- `/help`：顯示指令與產品邊界。
- `/scan`：掃描本機 `data/inbox/` 裡的 PDF。
- `/import`：列出可匯入的本機 PDF。
- `/papers`：列出已匯入的論文與閱讀狀態。
- `/read`：繼續目前正在閱讀的論文。
- `/progress`：查看目前閱讀進度。
- `/settings`：查看閱讀設定。

閱讀時主要使用 inline button：

- `Mark read and next`：標記目前 chunk 已讀，並送出下一段。
- Previous：回到前一段。
- Bookmark：切換書籤。
- Progress：查看目前論文進度。
- Stop：暫停目前閱讀 session。

## 7. 本機資料位置

Docker Compose 會把容器資料掛載到專案的 `data/`：

- `data/inbox/`：你手動放入 PDF 的地方。
- `data/papers/`：匯入後的 canonical PDF 儲存位置。
- `data/extracted/`：渲染出的 figure/table/page 圖片。
- `data/db/`：SQLite 資料庫，包含論文、chunks、閱讀進度與書籤。
- `data/logs/`：應用程式 log。
- `data/manifests/`：掃描報告快照，只給人類查看，不是正式資料來源。

正式狀態以 SQLite 為準，不要手動修改 `data/db/app.sqlite3`，除非你知道自己在做什麼。

## 8. 可選設定

預設設定在：

```text
config/config.example.yaml
```

你可以建立自己的：

```text
config/config.yaml
```

常見可調整項目包含：

- `reading.default_target_words`：每段目標字數。
- `reading.default_paragraphs_per_chunk`：每段包含幾個段落。
- `telegram.default_image_delivery`：圖片用 `document` 或 `photo` 傳送。
- `pdf.render_dpi`：頁面/圖片渲染解析度。

Docker Compose 預設會把 `config/` 以唯讀方式掛進容器。

## 9. 疑難排解

### Docker logs 顯示缺少 token

請確認 `.env` 存在，而且有填：

```env
TELEGRAM_BOT_TOKEN=...
```

修改 `.env` 後重新啟動：

```powershell
docker compose down
docker compose up -d
```

### Telegram bot 沒有回應

請檢查：

- `docker compose logs -f` 是否有啟動成功。
- token 是否來自同一個 BotFather bot。
- 同一個 token 是否正在其他地方同時執行。Telegram long polling 通常同一時間只能有一個主要接收端。
- 你是否傳訊息給正確的 bot username。

### 顯示 This local bot is restricted

代表你的 Telegram user ID 不在 `ALLOWED_TELEGRAM_USER_IDS` 裡。

bot 訊息會顯示你的 user ID。把它填入 `.env` 後重新啟動 Docker。

### `/scan` 找不到 PDF

確認 PDF 放在專案根目錄下的：

```text
data/inbox/
```

如果你是用 Docker Desktop，請確認目前專案所在磁碟可以被 Docker 存取。

### PDF 被標記為 `unsupported_scanned`

這通常代表 PDF 主要是掃描圖片，沒有足夠可擷取文字。MVP 版本不做 OCR，請改用文字型 PDF。

### 匯入失敗或沒有 chunks

請查看：

```powershell
docker compose logs -f
```

也可以嘗試換一份文字型 PDF。某些 PDF 的版面、字型或權限設定可能讓 PyMuPDF 難以擷取文字。

## 10. 本機開發

如果你要不透過 Docker 執行測試：

```powershell
python -m pip install -r requirements.txt
pytest
```

初始化 SQLite：

```powershell
python -m scripts.init_db
```

正式使用仍建議透過 Docker 啟動，因為此專案以 Docker-first 為主要執行方式。
