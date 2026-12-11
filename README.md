<h1 align="center">gpu-queue</h1>

<p align="center">
  <b>一張顯卡、二十四顆核心，十幾個 AI agent 同時想開訓練 —— 讓它們排隊。</b><br>
  給單機共用工作站的 GPU／CPU 任務排程器：單一 Python 檔、不需安裝任何套件，附即時 dashboard。
</p>

<p align="center">
  <b>繁體中文</b> · <a href="README.en.md">English</a>
</p>

<p align="center">
  <a href="LICENSE"><img alt="license: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="Python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&amp;logoColor=white">
  <img alt="platform: Linux" src="https://img.shields.io/badge/platform-Linux-555555?logo=linux&amp;logoColor=white">
  <img alt="GPU: NVIDIA" src="https://img.shields.io/badge/GPU-NVIDIA-76B900?logo=nvidia&amp;logoColor=white">
  <img alt="dependencies: none" src="https://img.shields.io/badge/dependencies-none-brightgreen">
  <img alt="themes: 12" src="https://img.shields.io/badge/themes-12-d6409f">
</p>

<p align="center">
  <a href="#快速開始">快速開始</a> ·
  <a href="#特色">特色</a> ·
  <a href="#排程方式">排程方式</a> ·
  <a href="#dashboard">Dashboard</a> ·
  <a href="#主題與動畫">主題與動畫</a> ·
  <a href="#設定">設定</a> ·
  <a href="ABOUT.md">為什麼做這個</a>
</p>

<p align="center">
  <img src="docs/images/hero.gif" alt="gpu-queue 的 dashboard，預設外觀與十二種主題輪流換上">
</p>

<p align="center">
  <img src="docs/images/scenes/flap.gif" width="32%" alt="車站翻牌主題的通知動畫">
  <img src="docs/images/scenes/temple.gif" width="32%" alt="台灣廟宇主題的通知動畫">
  <img src="docs/images/scenes/cat.gif" width="32%" alt="貓咪日常主題的通知動畫">
</p>

<p align="center">
  <sub>有任務排進來、跑完或失敗，RAM 快滿、機器快撐不住時，頁面會播一段該主題自己的全螢幕動畫。<br>
  上面是車站翻牌、台灣廟宇與貓咪日常；<a href="#通知動畫全集">十三段全部在這裡</a>。</sub>
</p>

---

gpu-queue 就是讓這些訓練不相撞的那個東西：任務不直接啟動，而是交給它唯一的指令 `gq`，由 daemon 等到任務要的資源真的空出來才放行。機器上有好幾張顯卡時，逐張排程。

```bash
gq run    -g 8G -- python train.py --epochs 100   # 會等待並即時輸出，跟直接跑那行指令一樣
gq submit -g 12G -n sweep -p 5 -- bash sweep.sh   # 排進佇列，然後繼續做別的事
gq status          # GPU／CPU／RAM、佇列，以及每個任務在等什麼
gq projects        # 各專案的進度與剩下的工作
gq dash            # 即時 dashboard，預設 http://127.0.0.1:8787
```

`gq run` 可以直接取代你原本要打的那行指令：同樣的 stdout、同樣的 exit code、同樣的環境，只是會先等 VRAM 空出來。

## 特色

<table>
  <tr>
    <td width="50%" valign="top">🎯 <b>宣告只保護啟動期，之後看實測</b><br>任務宣告的 VRAM 與核心先照單全收；30／15 分鐘後，保留量會縮到實際用量加一點餘裕，佔著不用的資源自動還給佇列。</td>
    <td width="50%" valign="top">⚖️ <b>一個 daemon 決定所有事</b><br>有效優先權會隨等待時間增加，所以沒有任務會餓死；被卡住的大任務會預留它要的資源，其他任務照樣回填空檔。</td>
  </tr>
  <tr>
    <td valign="top">🛡️ <b>先保住機器</b><br>每個任務都以 nice 10、<code>oom_score_adj</code> 800 執行；watchdog 每兩秒量一次 RAM 與 VRAM，快撐不住時只終止超出自己宣告最多的那一個。</td>
    <td valign="top">⏱️ <b>看得到進度與 ETA</b><br>直接從任務自己的輸出解析 tqdm、<code>Epoch 12/50</code>、<code>[405/416]</code>，每個估計值都標明來源。</td>
  </tr>
  <tr>
    <td valign="top">📊 <b>即時 dashboard</b><br>時序監控、宣告與實際的落差、各專案完成度，以及每個任務執行過程的資源曲線與 log。</td>
    <td valign="top">🎨 <b>十二種主題</b><br>各有自己的字體、外框、儀表與游標，任務完成或失敗時還有該主題專屬的全螢幕動畫。</td>
  </tr>
  <tr>
    <td valign="top">🤖 <b>為 AI agent 而做</b><br>附 Claude Code 的 PreToolUse hook 與規則檔：session 想直接搶 GPU 時會被攔下來，改走佇列。</td>
    <td valign="top">🧩 <b>還有</b><br>多張 GPU 逐卡排程；整批任務可以一起等待、取消、調優先權；被重開機打斷的任務會自動重新排入。</td>
  </tr>
</table>

## 快速開始

需要 Linux 與 Python 3.8 以上，GPU 這一側靠 `nvidia-smi`。不需要 root，也不用 `pip install` 任何東西。

### 1. 安裝

```bash
git clone https://github.com/ChiShengChen/gpu-queue ~/gpu-queue && ~/gpu-queue/install.sh
```

這會把 `gq` 連結到 `~/.local/bin`（另外多一個同義的長名字 `gpu-queue`），並把 daemon 交給 `systemd --user`；如果有 `~/.claude`，還會裝上 Claude Code 的 guard hook，並印出啟用它要加進設定檔的那一段。狀態都放在 `~/.gq/`。（唯一的選配：`pip install --user python-xlib` 可以啟用「點專案名稱就跳到編輯器視窗」，見下文。）

### 2. 把指令交給 `gq`

在原本的指令前面加上 `gq run` 或 `gq submit`，並老實宣告它需要的資源：

```bash
gq run -g 8G -c 4 -m 16 -- python train.py          # 8 GB VRAM、4 核、16 GB RAM
gq submit --cpu-only -c 8 -t 2h -- python prep.py   # 完全不碰 GPU，預計跑兩小時
gq submit -x -n big-run -- python finetune.py       # 整張卡，峰值難以預測時用
```

| 選項 | 意義 | 預設 |
|---|---|---|
| `-g 8G`／`--vram 8192` | 要保留的 VRAM | 4G |
| `--cpu-only` | 完全不碰 GPU | — |
| `-x` | 需要整張卡，執行期間獨佔 | 關 |
| `-G 2` | 需要幾張 GPU；這時 `-g` 指的是每一張 | 1 |
| `-c 4` | 核心數 | 2 |
| `-m 16` | RAM，單位 GB | 8 |
| `-p 5` | 優先權，越高越先跑 | 0 |
| `-t 90m` | 預期要跑多久，供 ETA 使用 | 自動推估 |
| `-n sweep` | 任務的短名稱 | — |

接著用 `gq status` 看佇列，用 `gq log -f <id>` 跟著輸出，用 `gq dash` 取得 dashboard 的網址。

### 3. 讓 AI agent 也排隊

這個排程器原本就是為了一群同時工作的 agent 做的，分成三層（來龍去脈見 [ABOUT.md](ABOUT.md)，英文）：

| 層 | 檔案 | 作用 |
|---|---|---|
| 規則 | `docs/CLAUDE.md` | 每個 agent session 都會自動讀進去的使用規則 |
| 把關 | `hooks/gq_guard.py` | PreToolUse hook：session 想直接搶 GPU 時攔下來，導進佇列 |
| 工具 | `gq` | 模型改用的那個指令：送出、查看、取消、暫停 |

1. 把 `docs/CLAUDE.md` 複製（或併入）`~/.claude/CLAUDE.md`，並把裡面的機器規格改成你自己的。
2. 把 `install.sh` 印出來的那段 hook 設定加進 `~/.claude/settings.json`。

之後 agent 只要下了看起來會佔用 GPU 的指令（`python train.py`、`accelerate launch`、自己設 `CUDA_VISIBLE_DEVICES`……）卻沒有經過 `gq`，hook 就會攔下來要求確認，並附上改寫成 `gq run` 的版本。快速檢查（`python -c`、`pip`、`--help`）不受影響；真的要直接跑，在指令後面加上 `# nogq`。

## 最值得偷走的一個點子

**宣告只在任務啟動的那段時間保護它；之後，以實測為準。**

只看宣告值來決定放不放行，寫起來很容易，實際上卻敗得很慘，因為大家都會超額宣告。在催生這個工具的那台機器上，有任務宣告了 20 GB 的 VRAM 卻一點也沒用 —— 其中一個佔著 4 GB 整整十二小時，從頭到尾沒碰過顯卡 —— 而後面排著 67 個任務，GPU 使用率只有 18%。

所以 `gq` 兩個數字都留著。任務的宣告在最初 30 分鐘（VRAM）或 15 分鐘（核心）內照單全收；之後，保留量會縮到它**實際**用到的量，再加一點餘裕。這個改動上線的當下就收回了 12 GB，解開一個卡了十一小時的佇列。佇列以外的用量也會依 PID 逐一量測，所以手動跑起來的程式會被扣掉，而不是被當作不存在。

## 排程方式

順序依序看：**有效優先權**（`-p`，每排隊一小時再加一分，所以沒有任務會餓死）；顯卡閒著時 **GPU 任務優先**（只有一張卡的機器上，閒置的顯卡比閒置的核心更貴）；接著是執行中任務最少的專案；最後才是先來後到。

排在最前面卻被卡住的任務，兩分鐘後會**築起一道壩**：它需要的資源不再分給後面較小的任務，所以一個 20 GB 的任務不會被源源不絕的 4 GB 小任務餓死。只有最前面那個被卡住的任務能築壩；後面的任務仍然可以回填保留量以外的空檔，所以 GPU 任務佔著顯卡時，純 CPU 的任務照跑不誤。`gq status` 會指出哪個任務正在保留什麼。

**整張卡。** 用 `-x` 送出的任務獨佔一張卡：卡上沒有其他任務時才開始，執行期間也不會有別的任務被排上去。（跟所有保留一樣，如果半小時後它一點 VRAM 都沒佔，這份保留就會放掉。）

**多張 GPU。** 每張卡各是一個獨立的資源池。`nvidia-smi` 會說每個行程在哪張卡上，所以任務佔用的量、佇列外的用量、餘裕、回收、watchdog 的底線與 `max_gpu_jobs` 全都逐卡計算，任務會被排到空間最多的那張卡。`-G 2` 一次要兩張卡：這時 `-g` 指的是每張卡上的 VRAM，`-x -G 2` 則是兩張都整張拿走，任務看到的是 `CUDA_VISIBLE_DEVICES=0,1`。`gq status` 和 dashboard 會給每張卡各一行、一個方塊、自己的歷史曲線，以及時間軸上的一條軌道。

**批次。** 一次 sweep 就是幾十個任務，所以吃單一 id 的指令也都吃一整批：`gq wait 42 43 44` 會等到它們全部結束（只要有一個失敗就以 exit 1 結束），`gq wait --project X` 等到該專案沒有任何排隊或執行中的任務，`--session S`／`--match REGEX` 也是同樣的選法。`gq cancel --project X --queued` 只丟掉還沒開始的，執行中的不動；`gq prio 5 42 43` 調整排隊任務的優先權。`gq retry 42 --fit` 會把已結束的任務重新送出，宣告值改成它實際達到的峰值再加 20% —— 被 watchdog 終止之後這樣修，超額宣告也是這樣修。

## 當螢幕也靠這張卡

消費級顯卡沒有優先權控制：運算 kernel 和桌面自己的畫面合成搶的是同一批運算單元。所以用訓練把顯卡塞滿，X、compositor 和瀏覽器就會餓到 —— 機器看起來像當機，其實每個行程都好好的，只是永遠輪不到。

`max_gpu_jobs` 限制一張卡上同時跑幾個 GPU 任務。兼作桌機的工作站設成 2，螢幕還能用；沒接螢幕的機器維持 0 就好。

桌面已經動不了的時候，`gq pause` 可以把顯卡要回來而不損失任何東西 —— 它對整個 process group 送 SIGSTOP，任務的記憶體和進度都還在：

```bash
gq pause --gpu      # 所有執行中的 GPU 任務
gq resume --all     # 全部恢復
```

暫停中的任務仍然保有它的保留量，所以排程器不會趁機把別的任務塞進剛空出來的位置。

## 不讓機器倒下

催生這個工具的那台機器，一個月內發生了 46 次 OOM kill，犧牲者是 Chrome（31 次）和 VS Code（13 次）—— 幾乎從來不是失控的那個訓練任務。Electron 和 Chrome 會主動調高自己的 `oom_score_adj` 自願當犧牲者，所以 kernel 吃掉的是編輯器。`gq` 把這件事反過來：

- 每個任務都以 **nice 10、ionice idle、`oom_score_adj` 800** 執行，遠高於 Chrome 的 300，所以批次工作才是 kernel 的第一個目標，滿載時桌面依然順暢；
- **watchdog** 每兩秒量一次實際的 RAM 與 VRAM。還有餘裕的時候，它不會拿宣告值來管人。它只在這些時候出手：可用 RAM 低於 6 GB、可用 VRAM 低於 512 MiB，或是**可用 RAM 加上可用 swap** 低於 14 GB —— 最後一項很重要，因為 swap 一旦用光，`MemAvailable` 就會高估安全程度：後面已經沒有第二道防線了。這時它會終止一個任務：超出**自己宣告**最多的那一個。如果沒有任務超出，就挑用量最大的；如果沒有任何任務佔用超過 1 GB，它什麼都不殺，並回報壓力來自佇列之外；
- 設定 **`gq config crash_guard block`** 之後，記憶體、GPU 或磁碟出狀況時（見下面的〈通知〉）不會再啟動任何新任務；已經答應給還在載入中的任務的 RAM 也會先扣住，這樣同時送出的幾個大任務就不會都指望同一批空著的 GB。預設是關的。

這裡**沒有硬性上限**。cgroup v1 的主機不提供使用者層級的 memory controller，所以 `systemd-run -p MemoryMax=` 會被默默忽略（實際驗證過，不是猜的）。真正把關的是 watchdog，這也是為什麼 `-m` 要老實填。

## 進度與 ETA

估計值取自下列第一個行得通的來源，而且一定標明來源：

| 標籤 | 來源 |
|---|---|
| `log` | 從任務自己的輸出解析 —— tqdm、`Epoch 12/50`、`[405/416]`、`fold 3/5`；巢狀迴圈會合併計算 |
| `宣告` | 送出時用 `-t` 給的時間 |
| `同模型×n`／`同組×n`／`同腳本×n`／`同專案×n` | 過去成功執行的中位數：先找腳本、參數與模型（`--model`、`--encoder`、`--backbone`、`--arch` 或 `--net`）都相同的，再來是腳本＋參數、腳本、專案 |
| `無可比歷史` | 有歷史紀錄，但跟這次執行一點也不像（`--pilot` 的試跑無法預測完整的 sweep），所以不給數字 |

讓任務可以被估計的關鍵，就是印出計數器 —— `[{i}/{n}]` 就夠了。排隊中的任務也會由名額模擬算出一個開始時間；它不考慮每個任務的資源形狀，所以請把它當成下限。

## Dashboard

`gq dash`。預設只綁在 loopback。頁面是繁體中文（指令列與 log 是英文），下面引用的就是畫面上的字。

![dashboard](docs/images/dashboard.png)

*橘色那段是宣告了卻沒在用的 VRAM。這個示範畫面裡，八個執行名額全滿，還有 46 個任務在等。*

Dashboard 一打開是進行中的任務。上方的狀態按鈕可以切換：執行中的任務與名額、佇列，或過去 24 小時的失敗。搜尋與專案篩選作用在目前選的那個檢視上。時序圖與專案統計在**資源趨勢**裡。

**最上面是三張卡片**：GPU、CPU 與 RAM，各有一個顯示使用比例的圓餅。CPU 卡片另外為每個邏輯 CPU 畫一條長條，同一核心的兩個執行緒並排，P 核與 E 核分開；滑鼠移上去可以看到它的負載、時脈與溫度。晶片因為過熱而自己降頻時，卡片上會直接寫出來。

**用手機看。** 把 `http_bind` 設成 `0.0.0.0` 是可以，但所有任務名稱、指令與 log 就這樣沒有任何驗證地攤在區域網路上 —— token 只管取消／重試，不管讀取。如果主機在 [Tailscale](https://tailscale.com) 的 tailnet 裡，改用它來代理，`gq` 繼續留在 loopback：

```bash
gq config http_port 8790 && gq daemon restart
tailscale serve --bg --https=8445 http://127.0.0.1:8790
```

這樣會得到一個只有你自己的裝置連得到的 HTTPS 網址，不用改防火牆，也沒有任何埠暴露在區域網路上。`tailscale serve status` 會列出已經發佈的項目 —— 請挑一個那裡沒在用的埠，因為重複使用會不聲不響地蓋掉原本的對應。千萬不要對它用 `tailscale funnel`：那會把 dashboard 連同每個任務的 log 公開到整個網際網路上。

**八個面板共用一條時間軸**，十字游標在所有面板上同步移動：

- VRAM 依「實際使用／閒置保留／外部」堆疊，接著是 GPU 使用率與 CPU 使用率（從 `/proc/stat` 量，不用 loadavg，因為後者在 I/O 等待時會虛高）；
- 使用中的記憶體，旁邊對照任務宣告的量與已用掉的 swap，並以虛線標出 watchdog 開始終止任務的位置；
- I/O 與記憶體壓力（取自 `/proc/pressure` 的 PSI `some`）；
- CPU 與最熱那張顯卡的溫度，CPU 為了降溫而自己降頻的時段會在上緣標出來；
- 執行中與排隊中的任務數；
- 任務本身：每個任務一條從開始到結束的橫條，GPU 任務在上面的軌道、純 CPU 的在下面，失敗的是紅色，取消的是空心，還在跑的以 ▶ 結尾。滑鼠移到橫條上看是哪個任務，點下去看它的 log。

每個面板都標出自己的線和目前的讀數。之所以有壓力面板，是因為一個任務被別人狂操磁碟而餓到時，其他地方看起來都很健康：VRAM 佔著、log 還在動、CPU 也在宣告範圍內。只有 PSI，以及表格裡每個任務的 GPU 使用率，看得出來。

![時序監控](docs/images/timeseries.png)

**宣告 vs 實際**，分成三個面板：VRAM、RAM 與時間。每個點是一個任務，虛線代表宣告得剛剛好，點線是宣告值的一半。遠低於線的點，就是佇列這麼長的原因；高於線的點畫成紅色菱形，是有任務被終止或 ETA 不準的原因。每個面板下方的數字說明有多少任務在宣告內、超出宣告、用不到一半。點任何一個點可以看該任務的 log。專案下拉選單會篩選這裡的每一張圖，範圍按鈕（24h／7d／30d／全部）決定統計區間。

![宣告 vs 實際](docs/images/declared.png)

**這段期間發生了什麼**：同一個區間、同一個專案的六張圖：

- 各專案的 GPU 時數，附上各專案「宣告／峰值」的比值，長期超額宣告的專案一眼就看得出來；
- 每小時、每天或每週的 GPU 時數：全部一列，最忙的幾個專案各一列；
- 任務怎麼結束：完成的畫在線上方，失敗與取消的在下方；
- 失敗的原因（程式錯誤、啟動失敗、watchdog 中止、重開機中斷、程序消失），每一列都可以打開最近一次的 log；
- 任務開始前排了多久：依 VRAM 需求的大小各畫一張直方圖，附中位數，以及九成任務的等待時間上限；
- 一週的熱圖，逐小時顯示顯卡有多少被任務宣告佔用。

![統計圖表](docs/images/charts.png)

**各專案完成度。** 所選期間內已完成／執行中／已取消／失敗的數量，下方附失敗率與清空佇列的預估時間；按下 🔔，該專案的佇列清空時瀏覽器會跳出通知。

![各專案完成度](docs/images/completion.png)

**即時表格**：每個任務的進度與 ETA；失敗原因直接寫在列上，不用打開 log 才知道哪裡壞了；VRAM、核心與 GPU 使用率的「峰值 vs 宣告」；log 抽屜（搜尋、看更多行、開完整檔案；tqdm 用 `\r` 重寫的內容會收合成終端機上看到的樣子）；還有暫停／繼續／取消／重試按鈕。列是依 id 就地更新的，所以 300 列的佇列不會每兩秒整個重畫，選取中的文字也不會因為更新而消失。在手機上，每一列會變成一張卡片，上面有狀態、時間、**查看日誌**與操作選單。

一次 sweep 會以每批一列的方式呈現 —— 名稱只差在數字的任務會收成一列，附「展開批次」與「取消這批」—— 排隊中的列有調整優先權的 ▲▼。套用篩選（依指令、名稱、專案或送出任務的 session）之後會多出兩個按鈕：取消所有符合篩選的排隊任務，以及這些任務跑完時通知我。「載入更早的」會沿著資料庫往回翻，比最近清單更久以前的紀錄也看得到，篩選條件照樣適用。佇列會顯示排程器目前卡在哪一關、每個任務在等什麼，以及名額估算出的最早可能開始時間。已結束的任務有「以峰值重跑」，會以該次執行實際達到的量加 20% 重新宣告 VRAM 與 RAM —— 被 watchdog 終止之後該做的就是這一步。網址的 fragment 帶著篩選條件、區間與目前打開的任務，所以重新整理不會跑掉，而連到 `#id=123` 的連結會直接打開那個任務的 log。

**log 抽屜會畫出任務執行過程中佔用的資源**：RAM 與 VRAM，每 30 秒一個點，取的是那段時間內的最大值，所以兩點之間的尖峰也看得到；旁邊對照任務宣告的那條線。記憶體洩漏會是一條斜線，曲線越過宣告線之後的部分會變成紅色。這些點由 watchdog 寫入（`trace_every_sec`，保留 `trace_retain_days` 天），任務結束時會補寫最後一段，失控通常就出現在那裡。

![任務執行過程中佔用的資源](docs/images/curve.png)

執行中的任務如果照目前的速度會花上同一支腳本過去好幾倍的時間，ETA 旁邊會標出「比歷史慢 N×」；配合 IO 面板，通常這樣就診斷完了。有指明模型的任務，只會跟同一個模型過去的執行相比。

有兩個細節值得一提。每個執行中的列都會顯示**它的 log 多久沒動了** ——「是不是卡住了？」才是大家真正想問的，而一個停在 99%、已經一小時沒印任何東西的任務，跟一個停在 99%、一秒前才印過的任務，完全是兩回事。當 **GPU 滿載久到桌面可能受影響**時，頁面上方會出現橫幅；上面那顆在手機上也好按的按鈕會暫停 GPU 任務，降低運算負載，同時保留它們的 VRAM。

**通知。** 有任務排進來、完成或失敗，RAM 快滿，或是機器可能快要倒下的時候，頁面會以目前主題的風格播一段全螢幕的短動畫，並在角落留下一張卡片；daemon 也會用 `notify-send` 在它自己那台機器的桌面上跳出通知，在別台電腦上則由瀏覽器顯示（要先在 🔔 按鈕底下允許）。同一類的第一個任務會立刻通知，十秒內接著來的會合併成一則；同一類一直重複出現時，動畫會越播越少；按任何鍵或點一下就能跳過，而且那一下不會被動畫吃掉。

![通知動畫](docs/images/alerts.jpg)

上圖是每個主題各取一幕。每個主題的五幕全都錄在[通知動畫全集](#通知動畫全集)裡。

「快要倒下」指的是下列任何一種：記憶體離 watchdog 的底線只差一點、CPU 在五分鐘內大部分時間都在降頻散熱、某張 GPU 到了 90 °C 或不再回應、放 `~/.gq` 的磁碟或 `/` 剩不到 10 GB，或是上一次不是正常關機就重新啟動了。每一項都會留在頁面頂端的橫幅裡，直到狀況解除或你把它關掉。

🔔 按鈕會打開或收起頁面頂端的一條設定列：寬螢幕上一開始是打開的，之後就維持你上次留下的狀態。每一類通知在上面有一格，各有兩個開關 —— 要不要播動畫（每個瀏覽器各自記），以及要不要通知，也就是角落的卡片與桌面通知（對應 `notify` 設定）—— 外加一顆「試播」按鈕；最近的事件可以在下方展開。設定列打開時下面的頁面照常可用，所以可以換一個主題就試播一次。前面提到的批次與專案完成通知用的是瀏覽器自己的通知功能，重新整理之後依然有效。

透過區域網路連線時，操作需要 `http_token`：🔑 按鈕會把它存在瀏覽器裡，還沒有 token 之前頁面會顯示「唯讀」。

Dashboard 也會看請求是從哪裡來的。操作只接受 dashboard 自己的頁面送出的，所以同一個瀏覽器裡開著的其他網站沒辦法取消或重跑任務；而用 IP 位址、`localhost` 或這台機器自己的名稱以外的名字送來的請求一律不回應，這樣別處的網頁就不能把它自己的網域指到這個埠來讀佇列。如果前面有一個自有名稱的反向代理，把那個名稱列進 `http_hosts`。

**點專案名稱，就會把那個專案的編輯器視窗叫到最前面。** 同時開著三十個專案時，光是找到對的視窗就是一件苦差事；任務本來就知道自己屬於哪個專案，而編輯器會把專案名稱放在視窗標題裡，把兩者對起來，找視窗就變成點一下。Daemon 會送出 EWMH 的 `_NET_ACTIVE_WINDOW` 訊息（視窗停在別的工作區時會先切過去）。這需要 `python-xlib` 和連得到的 `DISPLAY`；缺任何一樣時它會明講，而不是默默地什麼都不做。

![即時表格](docs/images/tables.png)

## 主題與動畫

右上角的選單可以挑主題：預設配色、昭和科幻管制室、蒸氣龐克儀表、復古電腦之夜、萬博海報、藍染夜、EVA 風、中世紀奇幻、水墨、仙俠、車站翻牌、台灣廟宇、貓咪日常。除了預設之外，每一種都有自己的配色、中英文字體、外框、按鈕、分頁與佈景，自己的圓餅與核心長條，自己的滑鼠游標（頁面上是一種物件，移到可以按的東西上是另一種），以及自己的通知動畫。旁邊的按鈕在亮色、暗色與跟隨系統之間切換。兩者都是每個瀏覽器各自記住；網址加上 `#theme=steam&scheme=dark` 可以只在這一次造訪覆蓋它們（`control`、`steam`、`pc98`、`expo`、`indigo`、`eva`、`fantasy`、`ink`、`xianxia`、`flap`、`temple`、`cat`）。

![主題](docs/images/themes.jpg)

亮色模式是另外一套針對亮色底驗證過的色階，不是自動反相：

![亮色模式](docs/images/dashboard-light.png)

### 通知動畫全集

每段動畫在示範頁面上依序播放一個主題的五幕，中間穿插原本的頁面：新任務、任務完成、任務失敗、RAM 快滿了、當機風險。

<table>
  <tr>
    <td align="center"><img src="docs/images/scenes/default.gif" width="384" height="216" alt="預設配色的通知動畫"><br>預設配色</td>
    <td align="center"><img src="docs/images/scenes/control.gif" width="384" height="216" alt="昭和科幻管制室的通知動畫"><br>昭和科幻管制室 · <code>control</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/scenes/steam.gif" width="384" height="216" alt="蒸氣龐克儀表的通知動畫"><br>蒸氣龐克儀表 · <code>steam</code></td>
    <td align="center"><img src="docs/images/scenes/pc98.gif" width="384" height="216" alt="復古電腦之夜的通知動畫"><br>復古電腦之夜 · <code>pc98</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/scenes/expo.gif" width="384" height="216" alt="萬博海報的通知動畫"><br>萬博海報 · <code>expo</code></td>
    <td align="center"><img src="docs/images/scenes/indigo.gif" width="384" height="216" alt="藍染夜的通知動畫"><br>藍染夜 · <code>indigo</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/scenes/eva.gif" width="384" height="216" alt="EVA 風的通知動畫"><br>EVA 風 · <code>eva</code></td>
    <td align="center"><img src="docs/images/scenes/fantasy.gif" width="384" height="216" alt="中世紀奇幻的通知動畫"><br>中世紀奇幻 · <code>fantasy</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/scenes/ink.gif" width="384" height="216" alt="水墨的通知動畫"><br>水墨 · <code>ink</code></td>
    <td align="center"><img src="docs/images/scenes/xianxia.gif" width="384" height="216" alt="仙俠的通知動畫"><br>仙俠 · <code>xianxia</code></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/images/scenes/flap.gif" width="384" height="216" alt="車站翻牌的通知動畫"><br>車站翻牌 · <code>flap</code></td>
    <td align="center"><img src="docs/images/scenes/temple.gif" width="384" height="216" alt="台灣廟宇的通知動畫"><br>台灣廟宇 · <code>temple</code></td>
  </tr>
  <tr>
    <td align="center" colspan="2"><img src="docs/images/scenes/cat.gif" width="384" height="216" alt="貓咪日常的通知動畫"><br>貓咪日常 · <code>cat</code></td>
  </tr>
</table>

## 設定

`gq config` 列出所有設定；`gq config <key> <value>` 修改其中一項（`http_*` 開頭的改完要 `gq daemon restart`）。最值得認識的幾個：

| 設定 | 預設 | 意義 |
|---|---|---|
| `gpu_headroom_mb` | 768 | 永遠不把最後一小塊 VRAM 分出去 |
| `vram_reclaim_after_sec` | 1800 | 多久之後開始以實測取代宣告 |
| `cpu_reclaim_after_sec` | 900 | 同上，針對核心 |
| `reserve_after_sec` | 120 | 被卡住的任務等多久之後開始築壩 |
| `load_guard` | 3.0 | 負載高於 `核心數 × 這個值` 時暫停排程 |
| `watchdog_action` | `kill` | 設成 `warn` 就只觀察、不終止 |
| `mem_floor_gb` | 6 | 可用 RAM 低到多少時 watchdog 出手 |
| `crash_guard` | `warn` | 設成 `block`，機器有狀況時就不啟動新任務 |
| `notify` | `queued,done,failed,ram,danger` | 哪些通知會在頁面留下卡片並跳出桌面通知 |
| `max_running` | 8 | 同時執行的名額上限 |
| `dash_links` | 無 | dashboard 頂端的連結按鈕，例如 `"NAS=http://nas.local:8080"`；多個以 `;` 分隔 |
| `http_hosts` | 無 | dashboard 另外願意回應的名稱，也就是反向代理給它的那個；IP 位址、`localhost` 與機器自己的名稱一律可用 |
| `recent_limit` | 99 | `gq status` 與 dashboard 保留多少筆已結束的任務 |
| `max_gpu_jobs` | 0 | 每張卡同時執行的 GPU 任務上限（0 = 不限）；桌面會卡的話調低 |
| `requeue_on_reboot` | 1 | 機器倒下時正在跑的任務，重開機後重新排入 |
| `trace_every_sec` | 30 | 多久記一次每個任務自己的 RAM 與 VRAM，供 log 抽屜畫曲線（0 = 不記） |
| `trace_retain_days` | 14 | 這些曲線保留幾天 |

## 重開機之後

預設情況下，daemon 由第一個 `gq` 指令啟動，然後活到機器關機為止。重開機之後，在有人打 `gq` 之前什麼都不會跑，所以 dashboard 是黑的，佇列也停著。因此 `install.sh` 會把 daemon 交給 systemd：

```bash
gq daemon install     # ~/.config/systemd/user/gq-daemon.service + loginctl enable-linger
gq daemon status      # daemon running (pid …) / managed by systemd --user (enabled, active)
gq daemon uninstall   # 回到「第一個指令才啟動」
```

這個 unit 設了 `Restart=always`，所以 daemon 掛掉後三秒內就會回來；也設了 `KillMode=process`，所以 `gq daemon restart`（現在會走 `systemctl --user`）只換掉排程器本身：執行中的任務繼續跑，等它回來之後再依各任務留下的 exit code 標記對帳。Linger 則讓這個 unit 在開機時、任何人登入之前就啟動。

重開機後 daemon 重新起來時，會找出所有開始時間早於這次開機的任務。不管那個被重複使用的 pid 怎麼說，它們都不可能還在跑，所以每一個都會被標成 `failed`，附註 `killed by a reboot; resubmitted as #N`，並把一份設定與環境完全相同的新任務排進佇列。設定 `requeue_on_reboot 0` 可以回到舊的行為，只標記失敗、不重排。如果任務的目錄在開機後的頭十五分鐘內還不存在，它會先等著：它所在的磁碟可能還沒掛載上來。

## 檔案配置

```
gq                  整個排程器：CLI、daemon、watchdog、HTTP dashboard
hooks/gq_guard.py   Claude Code 的 PreToolUse hook：把 GPU 指令導進佇列
docs/CLAUDE.md      每個 agent session 都會讀的規則：複製到 ~/.claude/CLAUDE.md
docs/OFL.txt        gq 內嵌字型的授權與作者
install.sh          建立連結、接上 hook、啟動 daemon
ABOUT.md            為什麼做這個，以及一路上量到了什麼
~/.gq/              執行期狀態：SQLite、各任務的 log、設定（不會進版控）
```

`GQ_DIR` 可以把整套東西指到另一個狀態目錄 —— 想測試排程行為又不想動到正在運作的佇列時很好用。

## 重新產生截圖與動畫

上面的圖片都是真正的 UI 實際畫出來的，但背後的資料是虛構的 —— `docs/make_demo.py` 會在一個臨時的 `GQ_DIR` 裡塞進假的專案，把硬體偵測換成固定值讓數字可以重現，接著啟動 dashboard 並擷取畫面；每個區塊在哪裡，是直接問頁面自己。

```bash
python3 docs/make_demo.py --shoot     # 重新產生 docs/images 裡的截圖
python3 docs/make_demo.py --hero      # 重拍本頁開頭那段：dashboard 輪流換上每一種外觀
python3 docs/make_demo.py --gifs      # 把每個主題的通知動畫錄進 docs/images/scenes
python3 docs/make_demo.py --gifs cat eva   # ……或只錄指定的主題
python3 docs/make_demo.py             # 只啟動示範頁面，自己點點看
python3 docs/make_demo.py --cards 4   # ……當成一台有四張 GPU 的機器
```

錄動畫時會讓一個 headless Chrome 一直開著，透過 DevTools pipe 操控。每一幕開始後立刻暫停，之後每一格往前推十分之一秒，所以不管機器多忙，每一格拍到的都正好是那個瞬間。Pillow 負責縮小畫格並寫成 GIF，每一格只存有變化的部分。開頭那段也是同樣的道理：每種外觀只存一次，換場時的每一格只存剛被掀開的那一條。`--shoot`、`--hero` 與 `--gifs` 需要 Chrome 或 Chromium 以及 Pillow；gq 本身兩者都不需要。

它從頭到尾不會啟動排程迴圈，所以那些虛構的指令永遠不會被執行，同一台機器上正在運作的佇列也完全不受影響。

## 已知限制

- 只支援單機。沒有多節點，也沒有跨使用者的公平分配計算。
- 多張 GPU：任務可以要求幾張卡，但不能指定哪一張；桌面凍結的警告也分不出螢幕接在哪張卡上。這部分目前只在虛構的二到四卡機器上跑過（`docs/make_demo.py --cards 4`），還沒在真正的多 GPU 硬體上驗證。
- 回收是拿安全性換吞吐量：一個任務如果前 30 分鐘都在做前處理、之後才配置 12 GB，可能會發現空間已經被分走了。設定 `vram_reclaim_after_sec 0` 可以關掉。
- 除了 `http_token` 之外，dashboard 沒有其他驗證機制。
- Dashboard 的介面目前只有繁體中文。

## 維護這份 checkout

這個 repo 就是唯一的正本；安裝的路徑都是指回這裡的符號連結，所以在這裡改了 `gq`，下一次 `gq daemon restart` 之後 daemon 跑的就是新的。

```
~/.local/bin/gq              -> <repo>/gq
~/.local/bin/gpu-queue       -> <repo>/gq
~/.claude/hooks/gq_guard.py  -> <repo>/hooks/gq_guard.py
```

## 授權

MIT，見 [LICENSE](LICENSE)。`gq` 內嵌的字型採用 SIL Open Font License；作者與授權條文在 [docs/OFL.txt](docs/OFL.txt)。
