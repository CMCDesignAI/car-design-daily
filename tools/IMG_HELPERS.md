# 圖片候選與拼圖

```sh
python3 tools/img_fetch.py news --page 'https://example.com/article'
python3 tools/img_fetch.py news --list /tmp/cdd/news.txt --reuse /tmp/cdd/img
python3 tools/img_fetch.py news --urls 'https://example.com/photo.jpg' --max 12 --sheet /tmp/news.jpg
python3 tools/img_fetch.py local --files /tmp/photos/*.jpg
python3 tools/sheet.py --out /tmp/review.jpg --cols 4 --thumb 320 --check-edges /tmp/selected1.jpg /tmp/selected2.jpg
```

預設台北日期、快取根目錄 `/tmp/cdd/<日期>/`，每來源去重後保留前 24 張；`--max 0` 取消上限，`--cache` 與 `--date` 可另指定。已下載的圖（包括超額和重複圖）保留在快取，manifest 的 `kept` 是審圖清單；不要用萬用字元把所有快取圖視為已選圖片。`--refresh` 強制重新下載。`--reuse` 可重複指定：優先讀取其他 manifest 的網址對應，或使用唯一同名檔；無法可靠對應的舊數字檔不會猜測。拼圖命中時輸出快取路徑，`--out` 只在建立時寫入副本；分頁及原工具的格式不變。

`--list`、`--urls` 和 `--page` 擷取的網址會移除結尾的 srcset 尺寸標記（例如 `213w`、`2x`）與逗號，也會拆開同一行的 srcset 項目；Motor1 的 `/s1/`、`/s5/` 等尺寸版本會歸為同一群組。

Autoimg 的 HTTP 會改用 HTTPS，並先嘗試去掉尺寸前綴的原圖；失敗時退回原網址。下載會送來源 Referer。下載失敗的網址、時間與錯誤會記錄在來源 manifest，當次失敗也會列在 `failures` 並逐筆輸出；若至少四分之一的網址群組失敗會明確警示。同一快取日期再次執行時，預設跳過已失敗的網址，以及下載後因寬度小於 300 或無法解碼而被判為雜圖（manifest 狀態 junk）的網址，摘要中的 `skipped_failed` 顯示跳過的群組數；使用 `--retry-failed` 或 `--refresh` 可重新嘗試。只有本次出現新的下載失敗才會回傳非零，僅跳過先前失敗不會。例行作業可在失敗時退回舊方法（`dl.py` 或手動 curl，再用 `tools/contact_sheet.py`）。網址規格化與感知雜湊可能合併不同裁切，請檢查 manifest 與審圖結果；需要更多圖片時可調高 `--max`。

例行提示可加一行：圖片下載與審圖請依 `tools/IMG_HELPERS.md` 使用快取與拼圖重用，失敗時沿用舊方法。
