# 壓力測試、弱點掃描與滲透測試報告（2026-12）

範圍：本專案的本機私有鏈、合約、Python 與 shell 腳本。所有動態測試都在本機
Docker 容器內進行。「修正前」= commit `564fb4e`，使用舊 log 記錄的 geth 1.10.26
與原 `start.sh` 參數。

## 1. 滲透測試（`tests/pentest.py`）

| 風險 | 嚴重度 | 修正前 | 修正方式 | 修正後 |
|---|---|---|---|---|
| 任何 RPC 用戶端可花用節點上所有帳戶（全部解鎖 + HTTP） | Critical | 3/3 帳戶可盜 | RPC 節點不持有金鑰；使用者交易在本地簽名 | 通過 |
| `unsafeTransferFrom` 讓任何人無授權轉走他人代幣 | Critical | 可利用 | 自 `MyToken` 移除，移到僅供教學的 `VulnerableToken` | 通過 |
| RPC 開放 `personal` 命名空間 | High | 開放 | 僅開 `eth,net,web3` | 通過 |
| 遠端以節點帳戶簽署任意訊息 | High | 3 個帳戶 | 同上，RPC 節點沒有帳戶 | 通過 |
| CORS `*`（任何網頁可呼叫本機節點） | High | 開放 | 不送 CORS 標頭 | 通過 |
| `--http.vhosts *`（DNS rebinding） | High | 接受偽造 Host | 僅 `localhost` 與 IP | 通過（403） |
| RPC 監聽 `0.0.0.0` | High | 是（設定審查） | 預設 `127.0.0.1`；compose 只發佈到 loopback | 已修正 |
| 批次請求無上限 | Medium | 2000/2000 執行 | 上限 100，限制回應大小與 gas cap | 通過 |

修正過程中滲透測試另外抓到一個設計缺陷：單一節點即使解鎖「零餘額」出塊帳號，
出塊手續費仍會進入該帳號，之後可被任何 RPC 用戶端花掉。因此改為雙節點架構。

## 2. 程式碼弱掃與人工審查

| 風險 | 嚴重度 | 處理 |
|---|---|---|
| git 歷史含私鑰、密碼檔與寫死的密碼（repo 為公開） | High | **未清除歷史**（需改寫歷史並 force push）。這些金鑰應視為已洩漏、不得再用 |
| `chmod 777` 用於資料目錄與腳本 | High | 改為 700 / `umask 077` |
| 全部帳戶密碼集中於 `password.txt`，以行號對應帳戶（刪帳號可能刪錯行） | Medium | 每帳戶一個 600 權限密碼檔，可選擇不儲存 |
| 建立帳號時密碼回顯、可為空 | Medium | 不回顯、需確認、至少 8 字元 |
| `decrypt_keystore.py` 預設印出私鑰、以一般權限寫檔；輸入 0 會選到最後一個檔 | Medium | 需 `--show` / `--output`；新檔 600 且不覆寫；驗證輸入 |
| `transferFrom` 自製鎖：無實際作用（EVM 交易依序執行），且無限授權會被扣減 | Medium | 移除覆寫，採 OpenZeppelin 實作 |
| ERC20 `approve` 搶跑競態 | Medium | 新增 `approveIfUnchanged`（原 `approve` 依標準保留） |
| 備份檔含金鑰與密碼但權限未限制；還原直接覆蓋 | Medium | 600 權限；拒絕連結與異常路徑；舊資料改名保留 |
| `web3` 6.x：CVE-2026-40072（SSRF） | Medium | 升級 7.16.0 |
| Solidity 依賴未宣告版本、`pragma ^0.8.0`、Truffle 已停止維護 | Medium | 鎖定版本，改用 `python/deploy.py` |
| 節點映像 CVE | Critical/High | 以 Go 1.26 與修補後模組重建 geth 1.13.15 |

掃描工具（修正後）：Slither 0 項、Bandit 中高 0 項、ShellCheck（warning 以上）0 項、
pip-audit 0 項、npm audit 0 項、Trivy（repo：secret / misconfig / vuln）中高 0 項。
修正前 Slither 與 pip-audit 同樣是 0 項，`unsafeTransferFrom` 是靠人工審查與滲透
測試發現的。

### 殘餘風險（未能修正）

Trivy 掃描重建後的映像：OS 套件 0 項；geth 執行檔仍有 **4 High、2 Medium**。
原版 1.10.26 映像光是 geth 執行檔就有 4 Critical、72 High。

| 項目 | 說明與緩解 |
|---|---|
| CVE-2026-22862 / 22868 / 26314（High）、26313 / 26315（Medium） | geth p2p 層問題，1.13 分支沒有修補版。p2p 僅限 loopback（`--netrestrict 127.0.0.1/32 --nodiscover`），compose 不發佈 p2p port |
| GHSA-fj2x-735w-74vq `gnark-crypto`（High） | 升級會讓 geth 1.13.15 無法編譯。未驗證本鏈是否能觸及該程式路徑 |

要徹底消除，需離開 Clique（改用新版 geth 加共識層客戶端，或換其他客戶端）。

## 3. 壓力測試

硬體：Docker Desktop，20 vCPU / 31 GiB。寫入：`tests/stress_test.py`
（ERC20 transfer 到全新地址）；讀取：`tests/read_load.js`（k6，最高 500 VU）。

| 指標 | 修正前（PoW） | 修正後（Clique 1s） |
|---|---|---|
| 逐筆送出並確認，平均 / p95 | 3.18s / 7.89s | 1.98s / 2.08s |
| 爆量 3000 筆吞吐 | 198 tx/s | 516–530 tx/s |
| 爆量 3000 筆確認延遲 p95 | 15.2s | 5.7s |
| 爆量 10000 / 20000 筆 | 未測 | 629 / 503 tx/s，全部成功 |
| 讀取 | 約 109k req/s，p95 5.0ms | 約 119k req/s，p95 4.4ms |
| 閒置 CPU | 持續挖礦（測試中約 1 核） | 約 0.08 核 |

修正前只跑一輪、鏈剛啟動（難度仍低）；PoW 難度會調升，長時間執行的延遲預期更差。
兩版用戶端送法不同（節點簽名併發 vs 本地簽名批次），比較的是整體設計。
各數字會隨機器與回合波動（20000 筆曾測得 503–686 tx/s）。

### 限制

- **逐筆延遲約 2 秒**是 Clique `period=1` 的特性。試過 `period=0`：逐筆降到
  0.03s，但爆量時出現 6–17 秒停頓，且同一高度重複出塊（已確認交易可能被重組），
  因此不採用。需要低延遲時應批次送出，而非逐筆等待。
- 爆量吞吐未再細分瓶頸（用戶端簽名並送出約 1.3–1.4k tx/s，鏈上確認約 500–700 tx/s）。

## 4. 時間複雜度與效能重構

| 項目 | 修正前 | 修正後 |
|---|---|---|
| 送出 N 筆交易 | 每筆一次往返；示範程式逐筆等待 | 批次 100 筆，往返 N/100 |
| 確認 N 筆交易 | 每筆各自輪詢 receipt，O(N × 輪詢次數) | 每個區塊讀一次，O(N + 區塊數) |
| 建立 n 個帳號 | 每次重跑 `init.sh` 掃全部 keystore，合計 O(n²) | 建帳號不重跑，`init.sh` 一次完成，O(n) |
| `init.sh` 讀 keystore | n 個 `jq` 行程 | 1 個 |
| 節點啟動解鎖 | n 個帳號各做一次 scrypt，O(n) | 只解鎖 1 個，O(1) |
| `transferFrom` gas | 65,569 | 57,656（約省 12%） |
| 部署 gas | 677,895 | 587,734（約省 13%） |

合約的轉帳本身原本就是 O(1)；gas 差異包含移除鎖，以及編譯器與 OpenZeppelin 升版。
`transfer` gas 大致不變（34,298 → 34,460）。
