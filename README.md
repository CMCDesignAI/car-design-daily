# Car Design Daily

每日一期的靜態網頁：全球汽車設計新聞＋色彩與材質（含年度色／內裝配色示例）＋汽車新知（zh-TW）。

- 線上（永久）：https://cmcdesignai.github.io/car-design-daily/ （GitHub Pages，repo `CMCDesignAI/car-design-daily`，branch `main`、root）
- 每期固定網址：`/issues/YYYY-MM-DD/`；首頁 `/` = 最新一期；`/archive/` = 往期列表
- **AI Model Daily**（同一個 repo／網站）：`/ai/` = 最新一期、`/ai/issues/YYYY-MM-DD/`、`/ai/archive/`
- **站名只用英文**：「Car Design Daily」與「AI Model Daily」。**不要**再使用任何中文站名（例如「汽車設計日報」「AI 模型日報」「AI 模型每日快報」——前者已被其他汽車媒體使用）。這適用於 masthead `<h1>`（不加中文副標）、`<title>`、og:title、meta description、往期頁、頁尾、左上角 wordmark，以及每日通知訊息裡對網站的稱呼。分頁標題格式：`Car Design Daily · YYYY.MM.DD`、`AI Model Daily · YYYY.MM.DD`。文章內容仍為繁體中文；切換器的分類標籤（CAR DESIGN 汽車設計／AI MODELS AI 模型）是分類名稱，保留不變。
- 每頁頂端都有切換器「CAR DESIGN 汽車設計｜AI MODELS AI 模型」（kicker 字體樣式，手機版在第二列、全寬）。外框（`.mind`）會滑到目標再換頁（0.38s；`prefers-reduced-motion` 時直接換頁），沒有 JS 時就是一般連結。程式在 `tools/build.py` 的 `switcher()` 和 `SWITCH_JS`。每頁都有 Screen Wake Lock（開啟時螢幕不會休眠）。兩個區塊共用 `assets/style.css` 的設計系統與 RWD 格線（<768 一欄、768–1199 兩欄、≥1200 三欄）；AI 區塊用 `body.mode-ai` 套上科技感深色配色（預設深色，深淺色偏好與汽車區分開記憶）。

## ⚠️ 不可移除：Screen Wake Lock
- 程式在 `assets/wakelock.js`。**所有頁面一律用 `tools/build.py` 的 `write_page()` 寫出**，它會自動在 `</head>` 前插入 `<script src="…assets/wakelock.js" defer>`（依頁面深度算相對路徑），所以改版 header／footer 也不會掉。
- 兩個 build 結尾都會跑 `check_wakelock()`：本次寫出的任何頁面缺 wake lock、或 `assets/wakelock.js` 不存在，就以 exit 2 失敗並列出頁面。**不要繞過 `write_page()`、不要刪這個檢查**；發布後也要抽查線上頁面含 `wakelock.js`。

## 結構
```
index.html                  ← build.py 產生（最新一期）
archive/index.html          ← build.py 產生
assets/style.css            ← 共用樣式（深淺色、RWD、CJK 字體）
issues/YYYY-MM-DD/
  data.json                 ← 手寫的內容檔
  term.svg                  ← 今日設計名詞的示意圖（每期製作，build 會內嵌）
  img/*.webp                ← 情緒板圖像（≤1400px WebP）
  index.html                ← build.py 產生
ai/
  index.html                ← build_ai.py 產生（AI 最新一期）
  archive/index.html        ← build_ai.py 產生
  issues/YYYY-MM-DD/
    data.json               ← AI 每日內容（唯一需要手寫的檔案）
    img/*.webp              ← 來源 og:image（≤1600px WebP，<300KB）
    index.html              ← build_ai.py 產生
tools/
  build.py                  ← data.json → HTML（汽車；也提供共用的 topbar／切換器）
  build_ai.py               ← ai/issues/*/data.json → AI 頁面
  publish.sh                ← build + git commit + push main（GitHub Pages 自動重新部署）
  publish-flypod.sh         ← 已棄用的 flypod 備案
  pick_themes.py, themes.json ← 隨機主題（避開近 10 期）
  moodart.py                ← 程式生成情緒板插畫／材質（無 AI 生圖工具時的備案）
  genimg.py                 ← AI 生圖腳本（Pollinations；目前匿名呼叫回 402 需付費，已停用）
```

## 產生下一期（每日流程）

**頁首重點節錄（`lede`）**。完稿後回看全刊，選出 3–5 則重要新車消息，每則寫出車名與新進展。接著交代設計專欄的主角及具體手法，並擇要納入色彩材質、介面或汽車新知。通常約 160–220 字，可依當期素材調整。掃一眼就應該能知道這期有哪幾件事值得往下看。可參考 12/16 至 12/18 的往期頁首。

> **圖片下載與審圖（2026-12-16 起）**：請依 `tools/IMG_HELPERS.md` 使用快取（`tools/img_fetch.py`：每來源上限、去重、同日重跑不重抓）與拼圖重用（`tools/sheet.py`）；腳本失敗時沿用舊方法（`page_digest.py` + `contact_sheet.py`）並在回報註明 fallback。
1. **蒐集設計新聞（5–8 則，近 24–72 小時）**：用 WebSearch/WebFetch 實際讀過原文才收錄；不得杜撰日期、引言。
   - **固定 7 則（自 2026-10-13 起；10-12 已補到 7 則）**：第 1 則是全寬 feature 卡，其後 6 則在 ≥1200px 三欄格線排成 3＋3，剛好填滿；build.py／CSS 不需改動（卡片數不寫死）。
     **排序純粹依新聞重磅程度**：最大條的（通常是全新車型全球首發）當第 1 則（首則圖也會成為 og:image 與往期列表標題）。**Mitsubishi 追蹤**：每天專門搜尋 Mitsubishi（合作夥伴）消息；有新鮮且重要的消息就保底佔 7 則中的一則，位置依它的重要程度排，不硬放第一或最後。未經官方證實的報導要在標題／摘要寫明「報導」並附雙方回應。沒有重要消息就不硬塞、也不必提沒有消息，改用下一則最好的備選（日系車廠是不錯的後備）補滿 7 則。
   每則：品牌、標籤、日期、中文標題、原文標題、2–3 句摘要、3–5 點設計解析（比例／燈號／面處理／CMF／室內 UX／品牌方向）、來源連結。
   - 補圖／CMF 候選照片先用 `python3 tools/contact_sheet.py --out /tmp/candidates.jpg [--cols 4] [--thumb 320] [--check-edges] <img_or_url...>` 製成縮圖表，再用 Read 確認車款與構圖。超過 16 張會自動分頁為 `_p2.jpg` 等。
   - **每則設計新聞都必須有 1 張代表圖（必要步驟）**：
     1. 優先用車廠官方新聞室／press kit 圖片（BMW PressClub、JLR Media、VW Newsroom、Renault/Alpine Media、Hyundai Newsroom、Porsche Newsroom…）；找不到才用來源報導的 `og:image`。
        取得方式：`curl -sL -A "<瀏覽器 UA>" <URL> | grep -o -i -E '<meta[^>]*og:image[^>]*>'`，必要時在頁面 HTML 中找較大尺寸的圖。
     2. 必須確認圖片就是該車款（開圖檢查）；**不可用不相符的圖，也不可用 AI 生成圖代表真實車款**。若找不到合適圖片，該則不放圖，並在回報中註明。
     3. 裁成 16:9、縮成 1600×900 WebP（q≈82，<300KB），存成 `issues/<date>/img/news-<id>.webp`。
     4. 在 data.json 該則加入 `"image": {"file": "news-<id>.webp", "alt": "<中文描述>", "credit": "<來源名稱，如 BMW Group PressClub>", "credit_url": "<來源頁面>"}`。
        build.py 會把圖片放在卡片最上方（object-fit: cover、lazy loading、alt），並顯示「圖片來源：…」連結；首則卡片的圖也會用作 og:image。
1a. **設計專欄 · Design Columns（02 區塊，2026-11-05 起；01 標題同日改為「新車快訊 / New Car Brief」，分界日在 build.py 的 `CARNEWS_FROM`）**：選完 01 的 7 則後執行：
   - 選封面／內文圖或檢查緊裁時，先跑 `python3 tools/page_digest.py <url_or_file> [--chars 3000] [--images-only] [--json]` 讀候選文章文字與圖片網址（需登入來源跳過）；只下載選定文章的候選圖，再跑 `python3 tools/contact_sheet.py --out /tmp/column.jpg --check-edges <img_or_url...>`，用 Read 看縮圖表，不逐張開大圖。粉紅框是保守裁切建議，座標右／下界不包含在內。
   - **每日固定 1 篇＋展開全文（zley 11/5，取代下方「每個來源 1 張／自動 1 或 2 則」的數量規則）**：02 每天**正好 1 篇**，從所有候選中挑最有料的（設計師專訪、草圖／製程、具體造型手法優先）。收合狀態＝`design_tag`＋3–4 條 `points`；**必須填 `detail`**：`{"sections":[{"h":"設計背景","p":["…"]}, …], "images":[{"file","alt","credit","credit_url","section":<段落索引>}], "note":"本文為依原文重點整理改寫的精簡筆記，完整內容請見原文。"}`。`sections` 4–5 段，合計約 600–900 字繁中，精簡改寫、不可整篇翻譯；`images` 3–6 張（約 960px JPG，存 `issues/<日期>/img/`，只提交實際用到的圖；**緊貼照片本體，不要白邊／雜誌文字**），每張以 `section` 指定插在哪段；`credit` 照填，頁面文末自動合併成一行「圖文來源」。付費／計次來源（Auto&Design、OverDrive、ADP）只用摘要、小裁圖與連結。側邊「展開／收合」標籤由 build.py 產生。
   - **次佳備援（`design_fallback`）**：當天沒有最佳級來源而用次佳文章時，在 data.json **頂層**加 `"design_fallback": {"reason": "<為何用次佳，例：今日無設計師專訪／草圖類文章，改用 Motor-Fan 造型解說>"}`；最佳篇時不要有這個鍵。不會顯示在頁面上；build.py 會印 INFO，8:30 上線通知要把 reason 一併告知 zley。
   - **內容範圍（zley 11/4）**：02 寫的是每一台車／載具**量產前的設計故事與設計手法**，不是新車新聞。要講：設計流程、草圖主題、想傳達的感覺、量產前的開發故事；造型手法（比例、面、線條、站姿、DLO／圖像）；人因工程（Packaging、H-point、坐姿／騎姿、視野、內裝配置、人因標準制定）；空力與工程經驗（空力問題怎麼解、冷卻、輕量化取捨）。範圍包含所有載具：汽車、機車、自行車、火車、飛機、船、電動微型載具。**每張卡都要以一台具體車款／載具為例**。純發表、規格、售價、上市日、續航里程的文章即使來自設計網站也不用；OverDrive 試閱同樣從設計角度寫，只有產品新聞的段落不做卡。
   - **來源分散（zley 11/4）**：每個來源每天最多 1 張（Automotive Design Planet、Auto&Design〔新刊＋舊刊＋網站合計〕都一樣），其他名額由別的設計來源補；昨天用過的來源，同級有其他合格來源時排後面，避免連續幾天同一來源。不要集中在 ADP。
   - **ADP（Automotive Design Planet，zley 11/26 改為先收集）**：全文要登入（zley 免費帳號，已登入 box 瀏覽器）。**腳本不登入、也不拿帳密**；`columns.py fetch` 只抓公開列表的標題／網址／日期／導言，標 `needs_browser: true`。全文改由每週二、週五 07:20（8:10 汽車日報之前）的收集 run，由 parent 派 computerUse 在已登入瀏覽器讀取：先跑 `python3 tools/adp_cache.py next`（quota 有餘額才讀，每次最多 1 篇、分數最高且尚未入快取的 `needs_browser` 項），把全文與文內圖（≤3 張，轉成約 960px JPG）用 `python3 tools/adp_cache.py add` 存進 `/workspace/ai-digest/source_cache/adp/`（repo 外；`reads.json` 滾動 7 天、含當日，最多 2 次全文瀏覽器讀取）。**每日 02 只讀快取、當天不開瀏覽器**：`columns.py pick` 若快取有 pending 全文就填入 `body`／圖並設 `from_cache: true`（`browser_task` 為 null）；沒有就不選 ADP，改用其他來源，也不在上線後二次更新。署名「品牌 (via Automotive Design Planet)」。不得繞過付費牆或清除 cookies；若要求重新登入或驗證，停手並通知 zley。工具另有 `quota`／`pick --date`／`mark-used`／`status`／`export`。發布若採用該篇，記得 `adp_cache.py mark-used <id> --date <日期>`（與 `columns.py commit` 一起）。
   - **門檻（以 ADP Ford Capri 設計師專訪為範本）**：所有來源，尤其 Auto&Design 網站與 OverDrive 試閱，只收「設計故事／流程／草圖／設計師專訪」型內容；產品介紹、車展巡禮、獎項報導、趨勢綜述不做卡。A&D 文章另需正文有足夠的設計故事、草圖流程或設計師說法（pick 自動判斷）。2026-11-04 重審舊刊卡後保留 4 張：No.276 Hyundai THREE ×2、No.279 Mazda CX-6e、No.280 Geely Galaxy；其餘標 `removed`。
   - **卡片結構**：1 個 `design_tag`（設計故事／設計師專訪／草圖與流程／造型手法／人因工程／空力與工程；pick 依正文給建議值，可改）＋ `title`（點出設計主題＋範例車款，例：「Ford Capri：不做復古，想像每 10 年改款一次的演化」）＋ 3–4 條 `points`，說明手法是什麼、為什麼有效（不寫規格／新聞）。
   - **篩選**：pick 讀完整公開正文後計算設計手法分數（比例、面、草圖、clay、ergonomics、packaging、H-point、設計流程、設計師說明、空力等），分數不足或規格／價格／上市字眼多於設計字眼的文章自動跳過（`skipped_reason=not_design_craft`）；`python3 tools/columns.py rescore --fetch-body` 會重讀整個佇列並更新 `craft_ok`。來源另含 Automotive Design Planet（只用正文公開可讀的設計師專訪／設計拆解，需登入就跳過）、CAR STYLING 第 1–2 頁（汽車＋機車設計解說）、Motor-Fan TECH（工程經驗）、The Autopian car-design 標籤、Formtrends（排除徵才）。
   1. `python3 tools/od_sample.py check`（偵測 OverDrive 新刊；有新一期會自動擷取試閱頁到 `data/od_samples/<期數>/page_XX.png`（不進 git），記在 `data/od_state.json` 的 `pending_sections`，**不再自動產生固定 3 張卡**）。新刊當天：用 Read 逐頁讀試閱跨頁（必要時裁切放大看文字），**每一篇／每一個獨立段落做一張卡**（例：No.280 p.3–5「Quadricycle Planet」英文主文 1 張＋義大利文「Pianeta quadriciclo」1 張；純科技／非汽車內容（如 No.277 的 CES 單元）不做）。每張卡先裁 1–3 張該段的**車輛照片**（不可裁文字區）：`python3 tools/od_sample.py crop --issue N --page XX --box x,y,w,h --out NAME`（單張 ≤ 頁面 45%）。**裁圖規則（zley 11/6）**：裁切必須**緊貼照片本體**（車／主體），去掉試閱頁白邊、頁碼、圖說、欄位正文與任何雜誌排版；不要留大片空白。若裁出來幾乎全是文字／示意而無實車照片，該張不要放進 `detail.images`（盡量保留 ≥3 張實車圖）。設計專欄摘要卡的封面 `image` 優先改用同色高解析官方／媒體棚拍（credit 例：`Citroën (via Autocar India)`），雜誌裁圖只放 `detail.images`（與必要時的 image2／more_images）。，再 `python3 tools/od_sample.py add-section --issue N --title "<段落標題>" --pages 3,4 --notes "<從頁面讀到的重點，≥200 字元：論點、比例、靈感、過程、材料、設計師引言>" --crops <裁圖1>,<裁圖2>[,<裁圖3>] [--lang it] [--due YYYY-MM-DD] [--gap 3]`。同期各卡預設間隔 3 天到期。新刊（`last_issue`）卡優先級最高；過去 12 個月的舊刊（No.275–279，2026-11-04 已灌入佇列）自動標 `back_issue`，與其他來源穿插。
   2. `python3 tools/columns.py fetch --days 14`（Auto&Design RSS、Dezeen /tag/cars/feed/、Car Design News 首頁＋文章 meta、Car Body Design /feed/、Core77 /transportation 備援；`tools/autodesign.py` 為同一程式的別名）
   3. `python3 tools/columns.py pick --date <日期> --exclude "<01 各則品牌/車型關鍵字>" --img-dir issues/<日期>/img`（不給 `--n` 自動 1 或 2 則；優先順序：新刊 issue_sample > Auto&Design interview/column > CAR STYLING analysis/interview、Honda interviews > Autopian / Car Design TV analysis、舊刊 issue_sample > Auto&Design concept/analysis > Car Body Design making_of/concept / Car Design TV concept / CAR STYLING concept > Dezeen interview/concept / Wallpaper* / Disegno > Auto&Design news > Core77 > CDN（paywalled，通常跳過）；同級最舊先；**Auto&Design（新刊卡＋舊刊卡＋網站文章合計）每天最多 1 則**，A&D 素材少時可隔幾天才出現；其他名額由其他來源補；沒有好素材就少放或不放（02 可隱藏），不硬湊）
   4. 把輸出陣列放進 data.json 的 `"autodesign"`。每則補 `title`、`points`（**3–4 條重點，每條一句短句、約 25–40 字繁中**，總字數與 01 新車快訊卡相當；只寫事實，不可整段翻譯／照抄；舊期的 `summary` 仍可顯示，新期不要再寫 `summary`）。**語言規則（zley 11/4）**：`title`、`points` 全部寫繁體中文；只有特殊名詞（車名、品牌、專有設計術語）可保留原文，日文／義大利文若必須保留要在括號加中文註解（例：「Pianeta quadriciclo（四輪微型車星球）」）；日文片假名車名改寫成英文原名（「ダチア・スプリング」→ Dacia Spring），摘要不可留整句日文／義大利文。`orig`（原文標題）只有英文且 ≤60 字元時才顯示在中文標題下；非英文原標題 build.py 自動隱藏，必要時可填 `orig_title_zh`（帶中文註解的寫法）取代。圖片 `alt`（image／image2／more_images）只能是中文或英文；含假名或其他語言時 build.py 自動改成「<中文標題> 圖 N」。build.py 遇到 title/summary 含假名會印 WARNING，pick 遇到非英文 orig 會印 NOTE。重點必須根據 `body` 的實際重點撰寫：設計論點、比例、靈感、設計過程、材料與設計師引言；不可只描述連結或導言。pick 只讀公開 HTML，跳過付費牆（所有 CDN 均視為付費）與正文少於 800 字元的 teaser-only 文章；`body` 最多保留 12000 字元。圖片只取文章正文，保留來源署名，`image`、`image2`、`more_images` 合計最多 3 張。刪 `excerpt`、`image_url`、`sample_pages`。`issue_sample` 的 `body` 是 add-section 寫下的頁面重點（`notes`），摘要依此撰寫（需要時再 Read `sample_pages` 對照）；圖片為該段裁切的車輛照片（最多 3 張），圖說為「Auto&Design No.N, via OverDrive sample」連到 OverDrive 頁。
   5. `python3 tools/columns.py commit --date <日期> --ids <id1,id2>`（寫入 `data/columns_log.json`，永不重複）。輸出空陣列 → 不放 `autodesign`，02 自動隱藏。
1b. **色彩與材質 CMF（排程自 2026-10-17 起：每日 4–7 張卡，數量彈性）**：放在設計新聞之後。中間的「色彩・材質・介面動態」模組，**每個類別一列**：A 列車型內裝（`cmf[]` kind=car）、B 列色彩／塗料／材質（`cmf[]` kind=trend|paint|material）、C 列介面與 HMI（`hmi[]`）。每列 1 張＝全寬（桌機圖左文右）、2 張＝各半、3 張＝三等分；手機一欄。
   - **每日數量依素材量、重要性與適合度決定，不硬湊**：car 1–2、trend+paint+material 合計 2–3、hmi 0–2，`cmf`＋`hmi` 合計 4–7。欄位：`cmf[]`：`{id, kind(car|trend|paint|material), car（品牌／車型或機構名）, tag, title（≤24 字）, points[3–4 句，每句 ≤30 字], image{file, alt, credit, credit_url}（車型必填；其他有圖就放）, swatch?{label, hex}（最後手段：色彩卡優先用來源的真實圖——報告／新聞稿裡的色盤、色樣或材質圖；整張是封面或含大量 logo／文字的宣傳圖時，裁到只剩色盤／材質區並去掉邊緣留白，轉 JPG 放 img/。真的找不到圖才用 swatch 示意色）, sources[[名稱, url]], note?（備援說明，顯示 ⚠）}`。`kind` 決定所在列與標籤（車型／趨勢／塗料／材質）。發布前跑 `python3 tools/check_cmf.py <日期>`（會檢查上述數量，舊期無 kind 不檢查）。
   - **規則 1：不與當日設計新聞重疊**：**同車＋同一篇來源文章禁止**；也避免同車重複講設計新聞已寫過的內裝重點（例：Mission S 已在設計新聞講五圓儀表，就不要再用同一角度當 CMF 車型則）。優先選設計新聞以外的車；素材夠好且有**另一篇**專門內裝／CMF 來源時才用同車。
   - **規則 2：車型則照片必須是內裝或材質特寫**（座艙、座椅、儀表板、飾板、縫線、布料／皮革、漆面近拍）。**禁止外觀 3/4 或全車照**。找不到合格照片就換車。
   - **材質卡範圍：以「已用於汽車」的表面材質／表面處理為優先**：量產或概念車上看得到、摸得到的內外飾材質，或車用供應商為汽車內外飾提供的材料（皮革與替代皮革、車用面料如 Kvadrat／Dinamica／Alcantara、木飾、裝飾膜、烤漆／塗層效果、電鍍／鍍鉻、紋理／皮紋、發光飾件與燈光材質、指名車款的永續飾材）。**家具相關材質可以收**，前提是能對應到車內（座椅包覆、皮革、紡織、軟質飾面、可轉用到車上的木飾），並在 points 寫出與車內的關聯。**展覽作品要嚴選**：只收有明確車用潛力的材料，純藝術作品不收（例：設計週天然染色作品）。**不收**：結構件、底盤件、引擎／變速箱、隱藏零件或純工程材料新聞（例：回收 PA6 穩定桿連桿）。
   - **來源**：國際車廠原廠新聞稿／內裝圖集、zley 提供的 CMF 部門網站（色彩趨勢 WGSN／Coloro／Pantone／NCS；車用塗料 PPG／Axalta／BASF；材質 MaterialDistrict、Automotive Interiors World /news/materials 等；空間／生活設計 Dezeen／designboom 僅備援）、網路搜尋（Auto&Design、Interior Motives、Car Design News 等），以及相關時的中國車廠（NIO、Li Auto、Xpeng、BYD 等原廠發布）。每一句 point 都要能在來源找到；色名／材質名保留原廠英文；不可從照片推測。
   - **新鮮度（zley 10/27 規則，check_cmf.py 會擋）**：CMF／HMI 卡的最新來源須在 3 天內，且來源網址不可在近 30 天任何一期的設計新聞／CMF／HMI 出現過。舊聞只有做成**詳細 CMF 報告**才可用：要有該色／材質的真實照片（色樣、實車、材質特寫），寫出色名（原廠英文）、塗裝／材質工法、靈感來源、用在哪些部位，並在卡上加 `"deep": true`（不得用 swatch／⚠ note，points ≥4）。只寫「發表了 X 款新色」而沒有實圖的文字卡沒有意義，直接換一則新的。
   - **去重（30 天）**：寫入 `cmf-log.json`（`{date, kind?, car_key, angle, url, image?}`）。30 天內同 `car_key` 或同 `url` 不再放。車型湊不到 2 則就少放，不硬湊；0 則車型時仍盡量保留趨勢／塗料／材質。
1c. **介面與 HMI 卡（`hmi[]`，0–2 張；有好案例時 1 張，強案例日 2 張）**：在上面卡片模組的 C 列，和其他卡片同樣式，標籤「介面與 HMI」（kind=case）或「靈感參考」（kind=inspiration）。給 GUI 設計師看的「以圖為主」設計案例。
   - 欄位：`hmi[]`：`{id, kind(case|inspiration), brand, tag, title（≤26 字）, date（YYYY-MM-DD，來源真實發布日）, points[3–5 句 zh-TW，寫這個介面設計做得好的地方], image{file（本機 .jpg，存 issues/<日期>/img/）, alt, credit, credit_url}, sources[[名稱, url]]}`。`hmi` 空或缺 → C 列不顯示。
   - 圖片：必須是真實介面截圖或設計圖（中控／儀表 UI、HMI 概念、Android Auto／CarPlay／Tesla 畫面、OEM HMI 案例），下載後轉 JPG（長邊 ≤1600）。credit 格式只能是「Brand (via site)」（例：`GM (via Automotive Interiors World)`）或「site 示意圖」（例：`Not a Tesla App 示意圖`）。沒有可用圖片的消息不放。
   - 來源：Automotive Interiors World /news/hmi（curl 403，用 WebFetch 讀；圖片檔可 curl）、Not a Tesla App（/rss；軟體更新頁附介面圖）、9to5Google Android Auto、9to5Mac CarPlay、Elektrobit newsroom。沒有新案例時改放 `kind: inspiration`，標「靈感參考」：MOMOHMI、Muzli、Apple HIG／design videos、Google Design。
   - 日期照抄來源，不可推測；舊於 30 天的案例只有在當天沒有新案例時才用，並照實標日期。
   - 去重（30 天）：寫入 `hmi-log.json`（`{date, key(=id), url, image}`），30 天內同 key 或同 url 不再放。發布前跑 `python3 tools/check_hmi.py <日期>`。
2. **汽車新知（3–5 則）**：EV、電池、自駕、法規、製造、市場；摘要＋連結。
   **今日設計名詞（必要步驟，每期製作新圖）**。寫一則和當期新聞呼應的名詞（`term.name / zh / body / source`），搭配 GPT 生成的概念示意圖。
   - **版型（第 75 期起）**。在 `term` 設定 `"layout": "compact"`。中英文名詞同列，桌機版說明與圖片頂端對齊。說明置中於圖片右緣與卡片右緣之間，維持兩側留白等寬。窄螢幕採圖上文下。
   - **斷行**。`body` 可填字串陣列，每項放一個完整句子或意思完整的短段。桌機寬度足夠時，讓前兩項各占一行、長度盡量接近。保留英文單字，不用空格或強制換行硬對齊。來源放在說明下方。
   - **GPT 插圖**。以清楚的車輛視角和強調色標出名詞所指的位置，在內文註明「GPT 生成的概念示意」。**第 76 期起，設計名詞示意圖一律用 GPT 生成透明背景 PNG（RGBA）。** 車身外圍與透空處須能透出卡片底色，不加白底、色塊或模擬透明的棋盤格。保留 PNG 的透明通道，建置前檢查四角與背景透明度，並以深淺底色檢視輪廓。將 PNG 原檔以 `data:image/png;base64,…` 嵌入下述 `term.svg` 的 `<image>`，沿用 `class="diagram"`、`viewBox` 和中文 `aria-label`。以下線稿規格供沿用 SVG 手繪流程時參考。
   - **選詞**：只用汽車設計圈公認、查得到用法的術語（例：lighting signature、DRG／down-the-road graphic、dash-to-axle、greenhouse、DLO、shoulder line、C-pillar、heritage cue）。來源以 Car Design News、Interior Motives、車廠設計新聞稿或設計師訪談為準；**不可自創名詞**，也不要用某位設計師的一次性口語（例如 Jaguar 的「strike-through graphic」）當主詞條，必要時改用它所屬的通用術語。
   - **內文寫法（約 100–150 字，白話繁體中文）**：① 第一句直接定義「它是什麼」；② 接著舉一台**本期新聞裡的真實車款**，具體說是哪個部位、長什麼樣子；③ 最多再一句說設計師為什麼這樣做。不用比喻（如「劃破」「同一筆簽名」）、不堆砌術語（如「面處理」「母題」「顯影」）；寫完自己讀一遍，一般讀者一次看得懂才算數。
   - **出處**：`"source": [["來源名稱：簡述", "URL"], ...]`（1–2 個，實際讀過的頁面），頁面會在內文下方顯示一行「出處：…」。
   - **示意圖**：存成 `issues/<date>/term.svg`，在 data.json 加 `"diagram": "term.svg"`。
     - 必須畫出**一眼看得出是車**的線稿：正面／背面／側面擇一或並排，要有車身輪廓、輪胎、擋風玻璃（或車窗），以及水箱護罩或車燈；不可只畫抽象方框或線條。
     - 名詞指的部位用強調色 `#f08a5d` 標出，並加 **2–3 個簡短中文標註**（如「① 四條細長頭燈」）用虛線指到該部位；最下方可加一行白話說明。
     - 格式：單一 `<svg class="diagram" viewBox="0 0 520 …" width="100%" role="img" aria-label="…">`；線條用 `stroke="currentColor"`（自動適應深淺色），文字要在頁面上縮小後仍看得清楚（viewBox 520 寬時，標註 font-size 15–16、次要文字 ≥12）。風格參考 `issues/2026-10-11/term.svg`（lighting signature：Type 01 正面＋背面）與 `issues/2026-10-09/term.svg`（Heritage cue）。
     - 圖的內容必須對應當天名詞與內文舉的例子；**不可沿用前一期的圖**。build.py 會內嵌這個 SVG，缺檔、缺 `diagram` 欄位，或與其他期（不同名詞）內容相同時，**build 會直接失敗**。
3. **年度色與每日內裝配色（`color_data`，自 2026-10-16 起取代獨立情緒板）**：有 `color_data` 的期數不再做獨立「情緒板」區塊。
   - `color_data.hues/pop/dirs/mat`：年度色／市佔／方向／材質數據（只寫實際讀過的報告）。
   - `color_data.interior`：每日一組儀表板＋門板配色示例；以當期引用的年度色／趨勢色**新組**組合（不要直接複製年度色盤），含 `parts`（色票＋來源小字／連結）、`mood`／`mood_text`、`vars`（上色用 CSS 變數）。插圖用固定模板 `assets/door-template.svg`＋`assets/ip-template.svg`，只換顏色。
   - 舊期（無 `color_data`）仍可保留 `moodboards`；新期不要再加虛構主題情緒板。
4. 複製前一期（有 `color_data` 的）`data.json` 為模板，填入新內容（`issue_no` +1、`date`、`weekday`、`lede`）；清掉過期 CMF／新聞，保留結構。
5. 發佈：在 `/workspace/car-design-daily` 執行 `./tools/publish.sh "Issue 00N · YYYY-MM-DD"`
   （= `build.py` + `build_ai.py`（--site-url "$(cat .site-url)"） → `git add -A` → `git commit` → `git push origin main`）。
   GitHub Pages 約 1–2 分鐘重新部署（可用 `gh api repos/CMCDesignAI/car-design-daily/pages/builds/latest` 查狀態）。
   之後用 WebFetch／curl 驗證 `https://cmcdesignai.github.io/car-design-daily/`、`/issues/<date>/`、`/archive/` 以及新聞圖與 CMF／內裝插圖都回 200。
   - 所有站內連結必須是相對路徑（站點位於子路徑 `/car-design-daily/`）；og:image／canonical 用 `.site-url` 產生絕對網址。
6. 預覽圖：`google-chrome --headless=new --no-sandbox --window-size=1280,2400 --screenshot=preview.png <URL>`

## AI Model Daily：每日流程
**版面順序（2026-10-13 起，v4：新手友善）**：≡ 本週榜單（每天都顯示、永遠在最上方，不編號；無變化標「榜單無重大變化」）→ 01 AI 新聞 → 02 追蹤清單 →（名家專欄，有內容才顯示）→ 教學區 → 推薦影片 → 注意事項 → 往期（編號依實際顯示的區塊自動遞增）。`data.json` 有 `ainews` 就是 v4（不再輸出閉源／開源／其他新聞）；舊期（v3 的 `closed`／`open`／`news`）照原樣顯示。

**v4 共通短格式（每一則都要）**：`short_title`（短標題）＋ `one`（一句白話：這是什麼、對讀者有什麼用）＋ `gloss`（`[[名詞, 一句白話解釋]]`，**該名詞在當期第一次出現時才加**）；細節（`orig`、`summary`、來源）自動收進「看更多」。`lede` 1–2 句、`caveats` 最多 2 行、榜單 `analysis_short` 1–2 句（只有 changed 時）。

1. **來源資料**：`/workspace/ai-digest/reported.json`，取 `run_date` = 當天的項目；**先比對所有舊 `run_date` 的標題／網址，已報過的不再當主新聞**。
   - `ainews` → 「AI 新聞」：**約 5–6 則**，依重要性排序，沒有就少放、不湊數。範圍：
     - 大廠的模型與產品新聞：Google（Gemini、Gemini App、Nano Banana 各版本、Flow 影片平台的服務異動）、OpenAI（GPT、ChatGPT）、Anthropic（Claude）、xAI（Grok、Grok App、Grok Bot，以及 Musk 在 X 上的產品宣布）、Meta，及同級公司（Mistral、DeepSeek、Qwen 等）。
     - **平台／服務異動也算新聞**（Flow、Gemini App、ChatGPT、Grok App 的功能、方案、價格、下架）。
     - 圖像／影片生成模型的**世代升級**；大型文字／圖像／影片模型的**重磅開源**。
     - **不收**一般人用不到的小眾、領域專用或純論文模型。
     - **X 帳號**（用 x 工具 `get_users_posts`，exclude replies,retweets，只取近 36 小時）：@elonmusk、@xai、@grok、@OpenAI、@AnthropicAI、@GoogleDeepMind、@GeminiApp、@NanoBanana。**只收產品宣布**，政治、迷因、轉推閒聊一律不收；引用時附 x.com 貼文連結。
     - **版本升級（例：Nano Banana 2.0 → 2.1）**：看更多裡必寫【比上一版進步在哪】（官方說法）、新限制或價格變化、在哪裡能用；再附 **2–4 則真實使用者／評測者的實測比較（含連結）**，註明樣本小、屬初步實測。
     - **延伸規則**：已在 reported.json 的主題，只有出現新實質內容（新實測、新平台／地區上線、價格變動、下架日）才可再放，`tag` 前加「延伸 · 」；否則不放。
   - `watch:<model>` → 「追蹤清單」（MiniMax H3、Qwen Image 2.1、Krea 2；每個模型一張卡，同樣短格式，每則更新一句 `one`）。**沒有消息的模型**：`updates: []`、`status` 寫「今天沒有新消息。」（卡片顯示「今日無更新」）。
   - `tutorial` → 「教學區」：每天 **2–3 篇**新手部署／操作教學（圖像或影片生成：安裝 ComfyUI、本地跑 Qwen Image／影片模型、LoRA、放大、img2img／inpaint、量化省顯存…）。欄位 `{id, title, learn（一句：學到什麼）, level（入門／中階／進階）, vram, kind（常青教學／本週新教學／追蹤模型教學）, gloss, steps[], links}`。
     - 來源只用官方文件、GitHub README、Hugging Face 模型卡或知名教學；**每個連結發布前 curl 確認 200**（被擋 403 的改用其他可信來源）。VRAM 寫官方數字，沒有就標「約／依原頁為準」，**不得編造**。
     - 組合：至少 1 篇和本週新聞或追蹤模型相關（有好的才放），其餘從常青主題輪替。
     - **去重**：每篇寫進 reported.json（`category: "tutorial"`、`url`、`topic` 例如 `install-comfyui`、`qwen-image-2.1-run`、`lora-basics`）；**30 天內同 URL 或同 topic 不重複**；常青主題 30 天後只有換來源或新版本（如 ComfyUI Desktop 新版）才可再上；同一模型每週最多 1 篇；沒有合格的就只放 2 篇，不重複湊數。
   - **forge-classic**（https://github.com/Haoming02/sd-webui-forge-classic，分支 `neo`）：每天用 `gh api repos/Haoming02/sd-webui-forge-classic/commits?sha=neo` 與 `/releases` 對照 reported.json 的 `forge_classic.last_seen_commit`；**只有正式 release 或重大功能**才放（放 AI 新聞，或做成教學區一篇），零星 commit 不放、不提；都要更新 `forge_classic`。
   - `youtube` → 「推薦影片」1 支（和當期新聞相關才放）。`seen-not-reported` 不當主新聞。
2. **核對原文**：每則都讀過主連結，讀不到再讀 `alt_urls`，摘要只寫原文有的內容；官方頁擋抓取時要在 caveats 註明依哪個轉載來源整理。抓取一律 15 秒逾時。
3. **代表圖（有就放，沒有就不放）**：抓主連結或 alt 的 `og:image`（curl 加瀏覽器 UA），轉成 ≤1600px WebP、<300KB，存到 `ai/issues/DATE/img/`，在 data.json 的 `image` 填 `file / alt / credit / credit_url`。
   - **`image.file` 只填檔名**（例 `gpt61-terra.webp`），**不要加 `img/` 前綴**——build_ai 會自己加，重複會變成 `img/img/…` 導致破圖（2026-10-27 事故）。`publish.sh` 會跑 `python3 tools/check_ai_img.py`：任何 AI 頁 `<img src>` 指向不存在的檔案、或 data.json 的 file 含路徑，就失敗、不發布；手動重建後也要跑。
   - 只用官方或來源頁自己的圖（官方宣傳圖、HF／GitHub 分享卡、專案示例、官方貼文影片縮圖）。
   - **絕不用 AI 生成圖代表真實產品**；第三方部落格的 AI 插畫封面也不用。
   - 沒有專屬圖（只有網站通用圖）就設 `"image": null`，頁面會註明「來源頁沒有可用的官方圖片」。
   - YouTube 縮圖：`https://i.ytimg.com/vi/<id>/maxresdefault.jpg`。頁面先顯示縮圖，點擊才載入 youtube-nocookie 內嵌播放。
4. **本週榜單（leaderboard 模組）——每天都顯示，固定在頁面最上方**（masthead／導言之後、01 閉源模型之前）：
   - **三張圖**（桌機一排 3 張、平板 2 欄、手機直排）：(a) 文字 LLM 總榜：LMArena Text Arena Overall 前 10（`curl -sL -m 15 -A "Mozilla/5.0" https://lmarena.ai/leaderboard/text`，HTML 內有名次／模型／廠商／分數／±／Preliminary／資料更新日）；(b) 文生圖：Artificial Analysis AA-Image-T2I 前 10（`https://artificialanalysis.ai/image/leaderboard/text-to-image`，HTML 內有 Elo／±；沒有廠商欄位，org 依模型名對應）；(c) 文生影片：Artificial Analysis Video Arena AA-Video-T2V v2.1 Overall 前 10（盲測 Elo；`python3 tools/lb_fetch_aa_video.py --date YYYY-MM-DD > /tmp/lb_video_YYYY-MM-DD.json`，約 2 秒，失敗重試最多 3 次；頁面沒有資料更新日，`as_of` = 抓取日；org 用頁面上的廠商 logo 名稱）。**只用當天實際抓到的數字，絕不編造或估算**。
   - **每天的步驟**：
     1. 抓三個榜，寫成 `/tmp/lb_fresh_YYYY-MM-DD.json`：`{"boards":[{id,title,en,source,source_url,as_of,fetched,metric,rows:[{rank,model,org,score,ci?,note?}]}]}`。`id` 固定 `text`／`image`／`video`（video 直接放腳本輸出的 board 物件，排第三），`title`／`en`／`source` 沿用前一天的寫法；`as_of` = 榜單頁標示的資料更新日，`fetched` = 今天；`note` 只填 `"Preliminary"`；模型名稱每天用同一種寫法（diff 是用名稱比對）。
     2. 執行 `python3 tools/lb_diff.py --date YYYY-MM-DD --fresh /tmp/lb_fresh_YYYY-MM-DD.json`。它會找 `/workspace/ai-digest/leaderboards/` 裡**日期早於今天的最新一份快照**來比對，每個榜給一個 `status`：
        - `baseline`：沒有前一份快照 → 顯示今天的圖，標「首份快照（Baseline）」。
        - `unchanged`：沒有重大變化 → **沿用前一份快照的圖與 as_of**，標「榜單無重大變化 · 資料更新 <as_of>」，來源列註明沿用哪天的資料與最新檢查日。
        - `changed`：有重大變化 → 顯示今天的圖，變動的列標 ↑n／↓n、NEW、分數差，並列出跌出前 10 的模型。
        - **重大變化的定義**：第 1 名換人，或前 10 名單有進出，或任一模型名次變動 ≥ 2，或任一分數變動 ≥ 5。小於這些的微幅波動視為無變化（沿用舊圖，誤差累積到門檻才會觸發）。
     3. 它會寫入今天的快照 `/workspace/ai-digest/leaderboards/YYYY-MM-DD.json`（存的是**實際顯示的資料**，含 `status`、`diff.summary`、`carried_from`），並把 `leaderboards` 寫進當天 `data.json`，再把 diff 摘要印出來。
     4. **`status` = `changed` 的榜，一定要填 `leaderboards.boards[i].analysis`**：繁中 3–5 句，只根據抓到的數字（加上相關的真實發布新聞）：誰上升／下滑、幅度多少；哪些模型新進前 10；有沒有突破（新的第 1 名、分數大跳、開源模型擠進前段）；代表什麼意義。`unchanged`／`baseline` 不用寫分析。
     5. 某個榜抓不到（JS 渲染、被擋）時，先試公開 API／資料檔或其他可信彙整站（如 BenchLeader）；仍失敗就**不要放進 fresh.json**（該榜那天不顯示），並在 caveats 註明。不要拿舊資料假裝是當天抓的。
   - 同一天重跑 `lb_diff.py` 沒問題：它永遠和「今天以前」的最新快照比較，並覆寫今天的快照；已寫好的 `analysis` 只要該榜仍是 `changed` 就會保留。
5. **寫 `ai/issues/YYYY-MM-DD/data.json`**（可複製上一期再改）：
   - `date`、`weekday`、`issue_no`、`lede`。AI 版頁首先節錄 2–4 則主要消息，再擇要點出有變動的榜單、名家專欄或教學。每則寫出具體更新或讀者能學到的做法。
   - `ainews[]`：`{id, org, tag, date, title, orig, summary, links[[名稱, url]], image|null, short_title, one, gloss?}`；`closed`／`open`／`news` 留空陣列
   - `tutorials[]`：見上方教學區欄位
   - `leaderboards`：由 `tools/lb_diff.py` 產生，**不要手寫**；status = changed 時補 `analysis`（3–5 句）與 `analysis_short`（1–2 句，頁面顯示這個）
   - `watch[]`：`{id, model, kind, status, updates[]}`；update 是 `{title, date, summary, links, image|null, short_title, one, gloss?}`
   - `video`：`{title, orig, channel, youtube_id, url, date, thumb{file, alt, credit}, one}`
   - `caveats[]`：最多 2 行
6. **更新** `reported.json`（`category`：`ainews`／`watch:*`／`tutorial`／`youtube`／`seen-not-reported`；教學加 `topic`）與 `/workspace/ai-digest/today_summary.md`（3–5 行：AI 新聞、榜單、追蹤清單、教學重點）。
7. **發布**：`./tools/publish.sh "AI 00N · YYYY-MM-DD"`（內含 `--site-url`，會同時重建汽車與 AI 兩區；注意它用 `git add -A`，根目錄不要留預覽截圖），約 1 分鐘後檢查 `/ai/`、`/ai/issues/DATE/`、`/ai/archive/`。手動重建時一定要加 `--site-url "$(cat .site-url)"`，否則 og:image／canonical 會消失。

## AI Model Daily：名家專欄（`columns[]`，zley 10/28 指示）
長篇創作者頁／FB dump 先跑 `python3 tools/page_digest.py <url_or_file> [--chars 3000] [--images-only] [--json]`（也擷取 pfbid 貼文連結）；只抓當天實際採用的頁面與圖片。

節錄知名 AI 創作者**近 7 天**的影片／貼文裡的**實用應用**（工作流、工具、節點、提示詞技巧、本地部署實測），放在「追蹤清單」之後、「教學區」之前；當期 `columns` 空或缺 → 整區不顯示（導覽也不出現）。程式：`tools/build_ai.py` 的 `column()`；樣式 `.cpts`／`.colthumb`。
- **追蹤名單與抓法**：`tools/ai_creators.json`（`core` = zley 指定／已同意：松音、T8star-Aix、Work-Fisher、AI超元域、零度解說；`suggested` = 建議名單，zley 同意後才可上）。
  - 松音（Facebook `facebook.com/dseditorlab`）：**不在每日 AI 日報裡抓**（zley 11/26 起）。改由每週兩次（建議週一、週四 07:15，在 8:10 日報之前）的「收集 run」用已登入 box 瀏覽器（computerUse，**唯讀**：不按讚／追蹤／留言／分享／私訊、不改設定；要求重新登入或驗證就停手通知 zley）往下滑看前幾天的貼文，合格的先存進候選快取（見下「候選快取」）；每天的 AI 日報只從快取挑。未登入的 headless 抓法（只看得到置頂＋最新 1–2 篇）僅作備援／驗證用。補充：Threads `@dseditor`（最新約 4 則）、Medium RSS、dslab.tw。不要用任何登入繞過。
  - T8star-Aix（YouTube `UCCQ8NwZBxQlpE7nQD4i1Viw`；B 站 385085361 未登入被風控擋，B 站影片以 YouTube 同步版為準）、Work-Fisher（YouTube `UCy0mkx9-gcXWbiPcXeAnL7w`）：YouTube RSS 目前回 404，改用 `yt-dlp --flat-playlist --playlist-end 8 --extractor-args youtube:lang=zh-CN https://www.youtube.com/@<handle>/videos` 列新片，再 `yt-dlp --skip-download --write-info-json <url>` 取 `upload_date`、說明欄。字幕常被 429／「確認不是機器人」擋，**不要硬抓、不要用 cookie**；事實以標題、說明欄，以及說明欄連到的 GitHub／Hugging Face README 為準。
- **選題**：只收實用應用（怎麼做、用什麼工具／節點、硬體需求、實測數字）；純閒聊、帶貨／邀請碼、社群八卦、轉載新聞不收。每期 1–3 則為佳（桌機一列），最多 6 則、每位創作者最多 2 則；都沒有合格的就整區不放。
- **欄位**：`{id, creator, creator_key（= ai_creators.json key）, platform（YouTube|Bilibili|Facebook|Threads|Medium|X|Web）, date（來源真實發布日，FB 用 creation_time 換成台北日期）, title（繁中標題）, short_title, orig（原標題／貼文首句，原文照抄）, one（一句白話：這是什麼、對讀者有什麼用）, points[2–4 句繁中，每句只寫來源有的事實；作者主觀說法要標「作者說／作者實測」], url（原片／原貼文）, image{file, alt, credit, credit_url}, links[[名稱, url]]（GitHub／HF／官方頁，發布前 curl 200）, gloss?}`。
- **圖片**：YouTube 用 `https://i.ytimg.com/vi/<id>/maxresdefault.jpg`（credit「<創作者>（YouTube 縮圖）」）；FB 用貼文本身的附圖（credit「松音（Facebook 貼文附圖）」）。轉 WebP 存 `ai/issues/DATE/img/col-*.webp`，`file` 只填檔名。不用 AI 生成圖。
- **去重（30 天）**：發布後把每則寫進 `ai-columns-log.json`（`{date, key(=id), creator_key, url, topic}`）；`build_ai.py` 每次建置會自動刪掉比最新一期早 30 天以上的紀錄；30 天內同 url／同 key 不再上。和當期 AI 新聞／追蹤清單同主題可以，但卡片要寫創作者的**做法**，不是重複新聞。
- **檢查**：`publish.sh` 會跑 `python3 tools/check_ai_columns.py`（最新一期：欄位、7 天內、2–4 點、≤6 則、每人 ≤2、圖檔存在、30 天去重、creator 需為 core/approved），失敗就不發布。

### 候選快取（zley 11/26：幾天才查一次的來源 → 先收集、日報一條龍）
**原則**：每幾天才能查一次、或需要登入瀏覽器的來源，一律**先收集進快取，日報只讀快取**。日報 run 不碰這些來源、不開瀏覽器；快取沒有合格的就**整區不放**，不等待、**不在上線後二次更新**。
- **快取位置**：`/workspace/ai-digest/column_cache/`（**不在 repo 內**：站點是公開的，貼文全文與原圖不進 git）。`cache.json`（候選清單）、`img/<id>.webp`（收集時就轉好 ≤1600px、<300KB 的 WebP）、`raw/<id>.json`（原始收集記錄，永久保留）。用過、被拒、過期的條目都留著，因此快取同時是**資料備份**。
- **工具**：`python3 tools/column_cache.py <子命令>`（環境變數 `COLUMN_CACHE_DIR` 可改位置）。
  - `status [--creator dseditor]`：各狀態數量、待用清單、上次收集時間、`suggested_since`（下次收集要往下滑到哪一天）。
  - `add FILE.json`：收集 run 把 computerUse 取得的貼文寫成 JSON（`source, creator_key, platform, permalink, date（台北日期）, orig, full_text, topic_hint?, qualified_note?, image_path?（已下載的本機圖）, image{alt, credit, credit_url}`）後匯入；以 permalink 去重、重複匯入只更新原始欄位、**不會重設 status**。
  - `pick --date YYYY-MM-DD [--window 7] [--max 6] [--per-creator 2] [--copy-images ai/issues/DATE/img]`：唯讀；回傳**發文日在 DATE 前 7 天內**、尚未用過、且通過 30 天去重（對 `ai-columns-log.json` 與近 30 天各期 `columns[]` 的 url／key）的條目（新到舊，每人 ≤2、總數 ≤6）；`--copy-images` 把圖複製成 `col-*.webp` 到該期 `img/`。沒有合格就輸出 `picked: []`。
  - `mark-used ID… --date DATE`（發布成功後）、`reject ID… --reason …`、`export --out FILE.tgz`（備份）。
- **日報怎麼用**：AI 日報步驟「名家專欄」→ `pick --date <今天> --copy-images ai/issues/<今天>/img` → 照上面「欄位」「圖片」規則把 `full_text` 改寫成卡片（`points` 事實＋「作者說／作者實測」、`credit` 用快取的 credit）、寫進 `columns[]` → 一次 `publish.sh` → 發布成功後 `mark-used`、並照舊寫 `ai-columns-log.json`。`pick` 為空就不放 松音 的卡（其他 YouTube 創作者照舊每天抓）。
- **收集 run（每週兩次，日報之前）**：由 parent 派 computerUse 開 `facebook.com/dseditorlab`，從上次收集（`status` 的 `suggested_since`）往下滑看到約前 4–5 天，用「選題」規則（只收實用應用、不收閒聊／帶貨／轉載新聞）挑出候選，點進貼文取 permalink、發文日（台北）、全文、貼文附圖（下載到本機）→ `add` 進快取。**不改任何期、不 push 站點**；只有遇到登入／驗證要求時才通知 zley。
- **新鮮度**：貼文要在**該期日期前 7 天內**才能上（與 `check_ai_columns.py` 一致）；收集間隔最長 4 天（週一→週四 3 天、週四→週一 4 天），貼文被收集後仍有約 3–7 天可上線。
- **其他來源套用同樣模式**：Automotive Design Planet（ADP）已實作相同的候選快取模式，快取位於 `/workspace/ai-digest/source_cache/adp`，工具為 `tools/adp_cache.py`。Routine prompt 文字仍放在 `/workspace/notify/proposed_routines_1126/`，由 parent 套用。


## 新聞來源清單
- 設計專業：Car Design News、Interior Motives、Auto&Design（義）、Dezeen、Designboom、Design Week、Wallpaper*、Yanko Design
- 綜合車媒：Autocar、Top Gear、Motor1、Carscoops、Car and Driver、Road & Track、CAR Magazine、Octane、autoevolution
- 科技／EV：The Verge、Electrek、InsideEVs、electrive、WIRED
- 亞洲：Chosun Biz、Digital Today（韓）、Car Watch／Response（日）、汽车之家／懂车帝（中）、Yahoo 汽車／U-CAR／8891（台）
- 原廠新聞室：JLR、BMW PressClub、Renault、Stellantis、Alpine、Porsche Newsroom、Hyundai Newsroom 等
- 產業：Reuters、Automotive News、just-auto、Insurance Journal

## 主題池
見 `tools/themes.json`（Brutalist off-roader、Japanese retro-futurism 1980s、Scandinavian calm interior、Desert rally pastel、Art Deco streamliner、Kyoto craft & washi interior…），可自由增補。

## 託管
- **正式**：GitHub Pages（`main` / root，含 `.nojekyll`），push 即更新，網址永久。gh CLI 已在本機以 `CMCDesignAI` 登入（active，git 經 gh auth setup-git）。
- **已棄用備案**：flypod 匿名部署 https://2b80368e7d1741c6.flypod.page（2026-10-22 到期；`tools/publish-flypod.sh`）。更新權杖在本機 `~/.config/flypod/`，絕不可 commit。

## 新車特報（`breaking`，選填）
重大新車消息可在當期 `data.json` 加 `breaking`，會以紅框卡片顯示在設計新聞上方（沒有此欄位的期數不受影響）。欄位：`label`（預設「新車特報」）、`brand`、`date`、`title`、`points`（4–6 則重點，標明哪些是廠商說法）、`image`（`file`/`alt`/`credit`/`credit_url`）、`video`（`{"type":"youtube","id":…}` 嵌入 iframe，或 `{"type":"x","url":…,"title":…}` 嵌入 X 貼文並附連結）、`sources`（`[名稱, 網址]`）。只放已有官方來源查證的消息。


## 內裝配色模板（door／IP）
**2026-10-19 起**：改用單張一點透視車室圖 `assets/ip-combined-template.svg`（全寬置中，圖說「車室透視（…）」），由 `tools/gen_ip_combined.py` 產生（改幾何才需重跑；它會讀 `ip-template.svg` 的儀表板正面）。分界日在 `tools/build.py` 的 `COMBINED_FROM`；10/18 以前的期數仍用舊的兩張並排圖。同一組變數照樣上色；透視圖額外對應：`headliner`→車頂＋A/B 柱＋側窗周邊飾板、`door-lower`→地毯／腳踏區側板、`door-upper`→後門段＋門與儀表板交界、`ip-upper`→儀表板上表面、`seat-*`→座墊。黑色陶瓷印刷、後視鏡／照後鏡、方向盤柱與下輻、踏板、螢幕、出風口葉片為固定色。**每日流程不用改**：照常填 `color_data.interior`。

**車室透視圖配色規則（10/19 起）**
- 地毯（地板＋腳踏區側板）固定深黑 `#141516`＋織紋，不吃色盤。
- 車頂襯（車頂、A/B 柱、側窗周邊飾板、握把）只有兩種：`vars.headliner` 填 `"light"`（淺灰 `#C8CBD0`）或 `"dark"`（深灰 `#4A4E55`），預設 light；握把自動用同色系略淺一階。填 HEX 或其他值，`check_cmf.py` 會擋下（build 只會依明暗自動歸類並警告）；`parts` 裡不要放 headliner。
- 互動標示：點色票或「部位與材質」項目，插圖中用到該變數（含 build 對應，例如 door-upper＝ip-upper）的部位維持原色，其餘變暗；再點一次／點空白處／Esc 取消。樣式由 `tools/build.py` 的 `IP_HL_MODE`（`"dark"` 變暗其餘｜`"glow"` 光暈描邊）切換。插圖上緣裁切為約 2:1、全寬顯示。
- 門板主色（`door-upper`：門上飾板、後門段、門與儀表板交界）一律等於儀表板主色 `ip-upper`，build 會強制套用；門板嵌飾 `door-insert`、扶手 `armrest`、下門板 `door-lower` 仍各自配色。

舊版：`assets/door-template.svg`（實用型前門板）與 `assets/ip-template.svg`（正視方正儀表板＋中控塔＋座椅）是兩張固定插圖，並排顯示。每天只換顏色：build.py 讀 `data.json → color_data.interior`，把色值注入成 CSS 變數。
- `parts`：`[部位說明, 色名, HEX, 是否官方, 變數名]`，會顯示成色票與材質清單。
- `vars`：不顯示色票但要上色的部位。
- 變數名：`ip-upper`（上儀表板軟質）、`ip-decor`（儀表板／門板飾條、出風口框、門把）、`ip-lower`（下儀表板）、`door-upper`（門上飾板）、`door-insert`（門板嵌飾）、`armrest`（門扶手、中央扶手）、`door-lower`（下門板、喇叭網）、`stitch`（縫線）、`console`（中央通道）、`seat`（座椅）、`steering`（方向盤）、`headliner`（車頂襯）、`seat-bolster`（座椅側翼／頭枕，預設←seat）、`seat-center`（座椅中央，預設←seat）、`console-arm`（中央扶手，預設←armrest）、`accent-pod`（左杯架點綴，預設←ip-decor）、`accent-pod2`（右杯架點綴，預設←accent-pod）。
- 沒給的變數會套預設（如 ip-lower←door-lower、seat←door-insert）。材質紋理（皮紋、織紋、拉絲）是半透明疊層，跟顏色無關。

## 色彩與材質（CMF）每日 4–7 張卡
- 一類一列：A 車型（`cmf` kind=car，1–2）、B 色彩／塗料／材質（`cmf` kind=trend|paint|material，2–3）、C 介面與 HMI（`hmi[]`，0–2）。每列 1 張全寬／2 張各半／3 張三等分。
- 替代內容留在原欄位並加 `note`（顯示為 ⚠）。發布前跑 `python3 tools/check_cmf.py <日期>`。

## 色彩與材質 合併版（2026-10-16 起）
有 `color_data` 的期數不再有獨立「情緒板」區塊與導覽；全部併入「色彩與材質」，順序（三個模組都用同一種小標題樣式；導覽列只有 設計新聞／色彩與材質／汽車新知）：
1. 新色彩發布（`color_data.release`，**只在當天有新年度色或新色彩報告發布時才填**；沒有就不顯示）：
   `{"date":"YYYY-MM-DD","title":"…","points":[…],"hues":[[機構, 色名, 色號, HEX, 是否官方, url],…],"pop":{"title","rows":[[色,HEX,%],…],"note","src":[名,url]},"dirs":{"title","items":[…],"src":[名,url]},"mat":{…},"sources":[[名,url],…]}`，各欄皆可省略
2. 「色彩・材質・介面動態」卡片模組（4–7 張，一類一列，見上）
3. 每日內裝配色示例（`color_data.interior`：門板＋儀表板插圖、色票、情緒、部位）
- 色票即佐證：`parts` 每項可加第 6 欄 `{"src":"來源短名","url":"..."}`；沒填時用 `evidence` 中「色名：來源」比對同名色。有來源的色票整塊可點、下方顯示來源小字；沒有來源只顯示「示意色」。
- 舊期數（無 `color_data`）照舊顯示獨立情緒板。

## 小工具 · 內裝配色（tool/）
- 頁面：`tool/index.html`（由 `tools/build.py` 的 `tool_page()` 產生，內嵌 `assets/ip-combined-template.svg`）；互動邏輯 `tool/interior.js`、樣式 `tool/tool.css`（手寫、純前端、離線可用、不連伺服器、不用 AI）。
- `tool/palettes.js` 由 build 產生：所有有 `color_data.interior` 的期數配色（套用合併插圖規則後的變數），最新一期＝開啟時的預設。
- `TOOL_FROM`（2026-10-19）起，期刊頁與首頁不再放「內裝配色」模組，改由頂部導覽「小工具」連到工具頁；更早的期刊保留原本模組不動。每日 routine 仍照常寫 `color_data.interior`（工具的資料來源）。
- 規則同合併插圖：地毯固定 `#141516`、頂棚只有淺灰／深灰兩種、門板主色 `door-upper` 永遠＝`ip-upper`。
- 情緒字典來源 `tools/moods.txt`（約 524 組、2,495 個中英文／簡體同義詞），改完執行 `python3 tools/gen_moods.py` 產生 `tool/moods.js`（需 opencc 才會自動補簡體）。找不到的詞會依子字串、共同漢字、英文編輯距離改用最相近的一組並顯示提示；完全沒有才列熱門關鍵字。原本約 196 組，以色相／飽和度／明度範圍描述；依 6 種配色規則（類比、互補點綴、分裂互補、單色、三角、中性＋亮點）決定性產生組合（同樣關鍵字永遠得到同樣結果）。
- 材質為 SVG pattern／gradient 疊層（織布、皮紋、咬花、金屬髮絲紋、鋼琴烤漆、碳纖維、打孔皮、無紋理、預設）。分享連結把配色、材質、頂棚寫在 URL hash。

## 小工具 · 零件造型圖庫（tool/parts/）：zley 換圖／回報一律記教訓
- 選圖程式在 box 的 `/workspace/parts`（不在本 repo），詳見那裡的 `README.md`。
- **每次** zley 主動換圖或按「回報」，修完都要在 `/workspace/parts/pick_lessons.md` 加一條（日期、車款／分頁、錯在哪、zley 選的、通用規則），也要在 `pick_lessons.json` 加 bad／cover／rules。每日選圖（`b2/nightly_add.py`）會自動套用這些規則。
- 掃現有圖庫：`python3 b2/pick_audit.py`，結果在 `nightly/lesson_suspects.json`。只列出來，等 zley 同意才改 live 圖。

## 圖片取景（自 2026-10-25 起，自動）
- 卡片／輪播的 16:9 框用 object-fit:cover，圖不裁切；`build.py` 的 `apply_focus()` 會在每個 `.ratio`/`.gs` 的 `<img>` 加 `object-position`，讓車在框內置中、能整台放下就整台放下。
- 偵測在 `tools/focus.py`：ultralytics YOLOv8n（COCO car/motorcycle/bus/truck，沒有車才用 person），合併主要框（≥最大框 25% 面積）後算位置。權重放 `~/.cache/focus/yolov8n.pt`（可用 `FOCUS_MODEL` 改）。結果快取在 `tools/focus_cache.json`（依檔案大小＋mtime），新圖才會重算；偵測器不能用時就維持置中，build 不會失敗。
- 手動覆寫：data.json 的 `image.focus` 或 `more_images[].focus` 填 `"50% 80%"` 這種格式，優先於自動偵測。
- `FOCUS_FROM = "2026-10-25"`：更早的期數維持原樣，不回補（zley 指示）。
- 每天照常跑 `tools/publish.sh`（`build.py --site-url …`）就會自動套用；需要 `pip install ultralytics`（CPU torch 即可）。
