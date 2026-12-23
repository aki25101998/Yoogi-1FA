# Lưu trữ tổng hợp toàn bộ kết quả Backtest & Nghiên cứu Yoogi (cập nhật 22/12/2026)

Tệp nhẹ này lưu lại toàn bộ số liệu quan trọng của các lượt nghiên cứu, backtest và kiểm định độc lập (kể cả của Codex) trước khi dọn dẹp ổ cứng để chuẩn bị chạy Demo / tiền thật nhỏ. Sau này chỉ cần đọc tệp này để đối chiếu, không cần chạy lại backtest nặng.

> **Lưu ý an toàn**: Kết quả mô phỏng quá khứ **không bảo đảm lợi nhuận tương lai**. Cả hai EA hoàn thiện đều khóa tiền thật mặc định (`InpAllowLive = false`). Chỉ giao dịch 28 cặp tiền tệ chính và phụ G8 (nhóm được miễn phí qua đêm trên tài khoản Exness của bạn), không DCA/Martingale/Grid.

---

## 1. Bảng tổng hợp nhanh các EA đã giữ lại

| EA | Vị trí file | SHA-256 (`.ex5`) | Lãi TB/năm (`$100k`, 2015–2026) | Sụt giảm equity nặng nhất | Năm lỗ nặng nhất | Trạng thái |
| --- | --- | --- | ---: | ---: | ---: | --- |
| **`Yoogi 1FA` (gốc đối chứng)** | `D:\Project\yoogi 1fa\Yoogi 1FA.ex5` | `A65E957188DF8B155886152E66B7357F8529E3EAAC846EF78E6104B1A58389ED` | `−15,18%/năm` *(2021–26)* | `91,69%` | `2026: −231.102 USD` | Chỉ giữ đối chứng, **không chạy** |
| **`YoogiGotobiAuto v1.00`** *(EA #1)* | `research\Yoogi Gotobi Final\YoogiGotobiAuto.ex5` + `MQL5\Experts\` | `3387B19D5463BF2EB25F9B6849096976F019214A6A26BE2C0554165D0D678D0D` | **`+22,73%/năm`** *(BALANCED)* | **`12,24%`** | `2026: −5,80%` | **Sẵn sàng Demo** |
| **`YoogiECBAuto_v2`** *(EA #2)* | `research\Yoogi ECB Final\YoogiECBAuto_v2.ex5` + `MQL5\Experts\` | `C892B2112AB6E2E93A9B410E4A08AB9C25D359C835F5611E550F6B27B3FCBE4A` | **`+18,40%/năm`** *(BALANCED)* | **`17,55%`** | `2024: −3,99%` | **Sẵn sàng Demo** |

*(Ghi chú: trong `MQL5\Experts\` còn giữ nguyên 3 EA cũ có sẵn từ trước là `Liquidity_Sweep_Yoogi.ex5`, `NY_Breakout_Yoogi.ex5`, `Yoogi Yin Yang.ex5` cùng các mẫu mặc định của MT5. `MQL5\Experts\Yoogi 1FA.ex5` là bản cũ dựng ngày `20/10/2026`, SHA-256 `C803A46AA506AC1173FB375DE12A462E8A08F82B1F329153A873BCE85E417437`.)*

---

## 2. `Yoogi 1FA` gốc (đối chứng)

### 2.1. Kiểm thử 5 cặp (EURUSD, AUDUSD, USDCAD, EURGBP, NZDUSD + DXY)
- **Bản dựng**: Commit chiến lược `6cfd929`, ghi bản dựng `73efee8` (`353.792 byte`).
- **Điều kiện**: `01/04/2021 → 18/12/2026 23:59:57`, Exness Standard **100% tick thực** (432.368.886 tick nguồn), vốn `100.000 USD`, đòn bẩy `1:100`, `InpRiskPercent=1.0`, `InpSetBalance=0`, Model 4.
- **Kết quả**: Cuối kỳ **`39.025,87 USD`** (`−60.974,13 USD`, **`−15,18%/năm`**), sụt giảm equity **`91,69%`** (`301.270,01 USD`), PF `0,94`, margin thấp nhất `62,05%`, `1.092` lệnh đóng, lot lớn nhất `200,00` (NZDUSD CT DCA 19 ngày 02/04/2024).
- **Theo năm (USD)**: `2021: −32.860,52` | `2022: +18.059,53` | `2023: +25.873,92` | `2024: +87.198,30` | `2025: +71.856,15` | `2026: −231.101,51`.
- **Theo cặp (USD)**: `AUDUSD: +19.863,30` | `EURGBP: +13.952,42` | `NZDUSD: +14.635,05` | `EURUSD: −52.056,12` | `USDCAD: −57.368,78`.
- **Cảnh báo kỹ thuật**: 14 lần đóng rổ thiếu margin (`NZDUSD 5, USDCAD 5, EURUSD 4`), 90 yêu cầu `No money`, 1.175 lỗi `Market closed` vào 4 ngày Chủ Nhật.

### 2.2. So sánh 3 cấu hình `Yoogi 1FA` (5 cặp, 100% tick thực, 2021–2026, `100.000 USD`)

| Chỉ số | Bản gốc | Một lệnh (không DCA) | DCA giới hạn (DCA6 + cắt 2% + margin ≥50%) |
| --- | ---: | ---: | ---: |
| Số dư cuối (USD) | 39.025,87 | 76.167,80 | 29.471,97 |
| Lãi TB/năm | −15,18% | −4,65% | −19,24% |
| Sụt giảm equity lớn nhất | 91,69% | 25,48% | 71,62% |
| Profit Factor | 0,94 | 0,81 | 0,79 |
| Giao dịch đóng | 1.092 | 891 | 1.122 |
| Lot max / DCA max | 200,00 / 19 | 2,28 / 1 | 8,06 / 174 |

- Phân tích 440 tín hiệu vào lệnh Yoogi gốc (1 lệnh, trước 2025): thoát tốt nhất chiều gốc đạt `−0,187 R/lệnh`; chiều đảo đạt `−0,065 R/lệnh`.

### 2.3. Bản cũ 6 cặp (có GBPUSD, `f74a7b0`, `01/01/2022 → 18/12/2026` — độ tin cậy thấp)
- Chỉ **19% tick thực** (2022–2025 sinh từ M1).
- `10.000 USD` → `35.146,15 USD` (`+251,46%`), DD equity `58,97%`, PF `1,21`, 4 lần thiếu margin (`GBPUSDm`).
- `100.000 USD` → `351.330,03 USD` (`+251,33%`), DD equity `58,85%`, PF `1,21`, lot max `156,89`.

---

## 3. EA #1 — `YoogiGotobiAuto v1.00` (Tokyo Gotobi Fix: `USDJPY + EURJPY`)

- **Cơ chế**: Giao dịch theo lịch trả tiền cuối kỳ của doanh nghiệp Nhật (ngày `5, 10, 15, 20, 25`, bỏ ngày 30 cho L1):
  - `L1` (Thứ 3–6): giữ từ `00:00 → 09:54:45 JST`.
  - `L2` (Thứ 2–6, cả ngày 30, khi trước `08:00 JST` giảm): `09:54:45 → 10:30 JST`.
  - Nghỉ lễ `24–26/12, 31/12, 01–03/01`. Cắt lỗ cứng `SL 1,5%`, khóa dừng nếu equity giảm `25%`, `TailBudget 28%`, `ShortGap 3%`, `Magic 202612240..44`.
- **Chỉ 3 thông số mặc định**: `InpMode = MODE_BALANCED`, `InpAllowDemo = true`, `InpAllowLive = false`.
- **Điều kiện test**: MT5 `Model=4`, `100% real ticks`, `10/08/2015 → 18/12/2026`, vốn `$100.000`, `swap = 0`, đối soát lệch `$0,00`, `0` lần chạm SL.

| Chế độ | Vốn cuối (`$100k`) | Lãi TB/năm | Sụt giảm equity | PF / Sharpe | 2021–2026 (OOS) | Nếu cộng phí `+0,5 / +1,0 / +1,5 bp` | Số lệnh / Win rate |
| --- | ---: | ---: | ---: | :---: | ---: | :---: | :---: |
| `MODE_SAFE` (`U4+E4 / L2 6/0`) | `$778.826,74` | `+19,81%` | `9,22%` | `1,80 / +1,68` | `+19,16%` | `+17,77% / +15,77% / +13,80%` | `997` / `61,18%` |
| **`MODE_BALANCED`** (`U5+E5 / L2 5/0`) | **`$1.024.132,40`** | **`+22,73%`** | **`12,24%`** | **`1,74 / +1,58`** | **`+21,77%`** | **`+20,47% / +18,25% / +16,07%`** | `997` / `61,18%` |
| `MODE_GROWTH` (`U6+E6 / L2 4/0`) | `$1.309.828,36` | `+25,42%` | `14,89%` | `1,70 / +1,51` | `+24,18%` | `+22,95% / +20,53% / +18,15%` | `1.008` / `60,91%` |

- **Lợi nhuận từng năm (%)**:
  - `SAFE`: `2015:+4,01 | 2016:+50,45 | 2017:+29,93 | 2018:+4,40 | 2019:+9,27 | 2020:+18,19 | 2021:+10,11 | 2022:+35,56 | 2023:+31,17 | 2024:+26,38 | 2025:+20,13 | 2026:−4,41`
  - `BALANCED`: `2015:+4,51 | 2016:+60,80 | 2017:+35,60 | 2018:+4,77 | 2019:+9,48 | 2020:+21,39 | 2021:+11,80 | 2022:+41,83 | 2023:+38,25 | 2024:+30,84 | 2025:+19,45 | 2026:−5,80`
  - `GROWTH`: `2015:+4,92 | 2016:+71,00 | 2017:+41,21 | 2018:+4,98 | 2019:+9,34 | 2020:+24,52 | 2021:+13,35 | 2022:+47,86 | 2023:+45,48 | 2024:+35,05 | 2025:+18,02 | 2026:−6,92`
- **Kiểm chứng chéo Exness Trial7 gốc năm 2026** *(từ báo cáo Codex `Cross14`, `Model=4`, `250 ms`, `100% real ticks`)*: **`−6,32%`**, DD equity `11,63%`, `91` lệnh, swap `$0,00`.

### 3.1. Thử nghiệm mở rộng `GBPJPY` & 7 cặp JPY (đã loại vì thua bộ `USDJPY + EURJPY`)
- Sàng lọc M15 trên 7 cặp JPY (`L1` bỏ ngày 30, `00:00→09:45 JST`): `USDJPYm +6,24bp (t=+3,95)`, `EURJPYm +5,76bp (t=+4,50)`, `GBPJPYm +4,89bp (t=+3,12)`, `AUDJPYm +3,45bp (t=+1,64, SL=2)`, `CADJPYm +3,29bp (t=+1,75, SL=1)`, `CHFJPYm +3,54bp (t=+3,26, bắt đầu 2017-04-04, DEV +0,61)`, `NZDJPYm +0,05bp (t=+0,02, SL=6)`.
- Test tick thực `GBPJPYm` (`201.761.111` tick, 8 lượt MT5 `Model=4`, đối soát `$0,00`): **tất cả 7 cấu hình có `GBPJPY` đều kém hơn `UJ5+EJ5`** và đều dính 1 lệnh cắt lỗ `SERVER_SL` ngày `20/03/2020` (COVID panic, trượt giá `1,026 bp`).
  - `GJ_Only_10_L2_5`: `$394.550,09` (`+12,85%`, DD `21,29%`, `+1bp +9,48%`, `2026: −4,95%`).
  - `UJ5_GJ5_L2_5`: `$752.084,38` (`+19,44%`, DD `16,33%`).
  - `UJ33_EJ33_GJ33_L2_5`: `$849.040,72` (`+20,72%`, DD `14,59%`).
  - `UJ4_EJ4_GJ2_L2_5`: `$919.334,59` (`+21,57%`, DD `13,64%`).
  - `UJ38_EJ38_GJ38_L2_5`: `$918.888,71` (`+21,57%`, DD `15,42%`).
  - `UJ33_EJ33_GJ33_L2_25_25`: `$778.691,61` (`+19,81%`, DD `14,53%`).
  - `UJ5_EJ5_L2_25_25`: `$938.202,55` (`+21,79%`, DD `12,34%`).

---

## 4. EA #2 — `YoogiECBAuto_v2` (Bán `EURUSD` phiên châu Âu `10:00 → 13:59:45 CET/CEST`)

- **Phát hiện gốc**: Trên `170.516.152` tick thực Exness `EURUSDm` (`2015–2026`), cả `7/7` cặp USD chính giảm giá so với USD khung `10:00–14:00 CET/CEST` (giờ châu Âu có chuyển đổi mùa hè/mùa đông, thoát trước 15 giây lúc `13:59:45 CET` theo *Krohn, Mueller & Whelan, JF 2024*). Mạnh nhất `EUR/USD −2,18bp (t=−5,91)` và `CHF/USD −1,68bp (t=−4,37)`. `DSR(N=200)=0,9351` thô.
- **Bản nâng cấp `v2.00`** (loại bỏ `v1.00`, vẫn giữ đúng 3 thông số `InpMode`, `InpAllowDemo=true`, `InpAllowLive=false`):
  - **Lọc biến động `vol20 > vol60`** (tính từ `61` nến D1 đã đóng trước hôm nay, không nhìn tương lai; `p=0,0006`, đúng chiều trên `6/6` cặp EUR/USD chính): cắt `58%` lệnh khi thị trường đi ngang.
  - **Bỏ Thứ 6 đầu tháng (`NFP`)** (`DEV −1,80 bp / OOS −2,02 bp, p=0,0252`).
  - Không giữ qua đêm (`swap = 0` trên mọi tài khoản!), `SL 1,0%`, `MaxSpread 2,0 pip`, `DD_HALT 25%`, nghỉ lễ `24–26/12, 31/12, 01–03/01`, `Magic 202612320`.

### 4.1. So sánh `v1.00` (cũ) vs `v2.00` (chốt) — MT5 `Model=4`, `100% real ticks`, `2015-08-10 → 2026-12-18`, `$100k`

| Bản / Chế độ | Vốn cuối | Lãi TB/năm | Sụt giảm equity | PF / Sharpe | OOS `2021–26` | `+0,5 / +1,0 / +1,5 bp` | Số lệnh |
| --- | ---: | ---: | ---: | :---: | ---: | :---: | :---: |
| `v1.00 SAFE` (`3×`, cũ) | `$332.711,44` | `+11,17%` | `14,82%` | `1,24 / +1,24` | `+9,95%` | `+7,83% / +4,60% / +1,47%` | `2.307` |
| `v1.00 BALANCED` (`4×`, cũ) | `$486.905,92` | `+14,96%` | `19,36%` | `1,23 / +1,24` | `+13,28%` | `+10,39% / +6,00% / +1,78%` | `2.307` |
| `v1.00 GROWTH` (`5×`, cũ) | `$654.295,24` | `+17,99%` | `22,88%` | `1,22 / +1,22` | `+15,12%` | `+12,40% / +7,07% / +1,99%` | `2.307` |
| **`v2.00 SAFE`** (`5,5×`) | `$481.843,32` | `+14,85%` | `14,50%` | `1,44 / +1,29` | `+13,51%` | `+12,18% / +9,56% / +7,01%` | `975` |
| **`v2.00 BALANCED`** (`7,0×`) | **`$680.688,06`** | **`+18,40%`** | **`17,55%`** | **`1,43 / +1,27`** | **`+16,42%`** | **`+15,05% / +11,79% / +8,62%`** | `975` |
| **`v2.00 GROWTH`** (`8,0×`) | `$778.226,68` | `+19,80%` | `18,55%` | `1,42 / +1,25` | `+17,13%` | `+16,16% / +12,62% / +9,19%` | `975` |

- **Lợi nhuận từng năm `v2.00` (%)**:
  - `SAFE`: `2015:+1,06 | 2016:+30,85 | 2017:+8,20 | 2018:+15,16 | 2019:+6,51 | 2020:+29,02 | 2021:+14,97 | 2022:+34,62 | 2023:+12,02 | 2024:−3,29 | 2025:+14,99 | 2026:+10,38`
  - `BALANCED`: `2015:+1,31 | 2016:+39,85 | 2017:+10,35 | 2018:+18,22 | 2019:+8,27 | 2020:+37,41 | 2021:+19,03 | 2022:+44,06 | 2023:+14,69 | 2024:−3,99 | 2025:+15,82 | 2026:+13,20`
  - `GROWTH`: `2015:+1,47 | 2016:+44,68 | 2017:+10,65 | 2018:+19,83 | 2019:+8,84 | 2020:+43,10 | 2021:+20,45 | 2022:+44,78 | 2023:+16,99 | 2024:−3,65 | 2025:+14,67 | 2026:+13,88`

### 4.2. Kiểm định độc lập cuối của Codex (`ECB-v2-Final-Audit-20261222-124059`, 22/12/2026)
- **Kết luận**: **Đạt điều kiện chạy Demo với `MODE_BALANCED`, giữ khóa tiền thật (`InpAllowLive=false`).** Khớp SHA-256, đối soát tiền đến từng cent, 0 lỗi/cảnh báo khi biên dịch lại độc lập, bản biên dịch lại khớp tuyệt đối bản bàn giao.
- **Lượt kiểm tra bổ sung `Model=4, 100% real ticks`**:
  - `Balanced · 2021–2026`: `+148,14%` (`+16,46%/năm`, DD `17,55%`, `537` lệnh); có trễ `250 ms`: `+148,00%` (`+16,45%/năm`, DD `17,80%`).
  - `Growth · 2021–2026`: `+160,54%` (`+17,42%/năm`, DD `18,55%`, `537` lệnh); có trễ `250 ms`: `+160,13%` (`+17,39%/năm`, DD `18,77%`).
  - `Balanced · kho tick 2026 · 250 ms`: **`+13,23%`** (DD `9,53%`, `96` lệnh).
  - `Balanced · EURUSDm Exness Trial7 2026 · 250 ms`: **`+11,36%`** (DD `9,50%`, `97` lệnh).
  - `Balanced · EURUSDm 2026 · vốn $1.000 · 250 ms`: **`+10,81%`** (DD `8,50%`, `97` lệnh).
- **Điểm cần lưu ý khi chạy thật/Demo (rất quan trọng!)**:
  1. **Nhạy với trượt giá**: ở giai đoạn `2021–2026`, chỉ cần cộng thêm **`+0,5 bp`** thì `Balanced` giảm từ `16,46% → 13,10%/năm` và `Growth` giảm từ `17,42% → 13,84%/năm`. Mức trượt giá cộng thêm tối đa để giữ `≥15%/năm`: `Balanced` toàn kỳ `+0,506 bp` (`2021–26: +0,216 bp`), `Growth` toàn kỳ `+0,661 bp` (`2021–26: +0,336 bp`).
  2. **Lưu kết quả bộ lọc D1 trong ngày**: khi cài mới EA trên VPS/MT5, cần chắc chắn biểu đồ `EURUSDm` đã tải xong đủ **`61` nến D1 đã đóng** trước giờ giao dịch (mã hiện lưu tạm kết quả bộ lọc theo ngày kể cả khi D1 chưa tải đủ).
  3. Lệnh ngày `26/11/2021` đóng trễ 68 phút 50 giây do kho giá lưu trữ thiếu tick đúng giờ thoát; ngoài đời chưa từng chạm SL hay ngưỡng dừng `25%` trong lịch sử nên cần theo dõi hành vi đóng lệnh trên Demo.

---

## 5. Phối hợp danh mục `YoogiGotobiAuto + YoogiECBAuto_v2` (tương quan ngày chỉ `+0,0467`)

### 5.1. Tách 2 tài khoản con riêng (khuyến nghị an toàn, `2015–2026`)
| Phân bổ | Vốn cuối (`$100k`) | Lãi TB/năm | Sụt giảm balance | Sharpe | `+0,5 / +1,0 bp` | Năm `2026` |
| --- | ---: | ---: | ---: | :---: | :---: | ---: |
| `Gotobi BALANCED 100%` | `$1.024.132` | `+22,73%` | `9,89%` | `+1,58` | `+20,47% / +18,25%` | `−5,80%` |
| **`Gotobi 60% + ECB v2 40%`** | **`$911.101`** | **`+21,48%`** | **`7,17%`** | **`+1,98`** | **`+18,75% / +16,09%`** | **`+1,56%`** *(12/12 năm dương)* |
| **`Gotobi 50% + ECB v2 50%`** | **`$876.338`** | **`+21,06%`** | **`8,33%`** | **`+1,97`** | **`+18,23% / +15,46%`** | **`+3,45%`** *(12/12 năm dương)* |
| `ECB v2 BALANCED 100%` | `$680.688` | `+18,40%` | `15,24%` | `+1,27` | `+15,05% / +11,79%` | `+13,20%` |

*(Đối chiếu native Exness Trial7 `01/01–18/12/2026`, `250 ms` từ báo cáo Codex: `50% Gotobi + 50% ECB v2` = **`+2,52%`**, DD mẫu 5 phút **`6,92%`**.)*

### 5.2. Chạy chung 1 tài khoản / nâng đòn bẩy (`EA #3 Option 3`, lý thuyết không giới hạn lot trần)
*(Dùng chuỗi lãi ngày thật của `Gotobi BALANCED + ECB v2 BALANCED`; lưu ý rủi ro cú sốc đột ngột BoJ `5%` không kịp cắt SL!)*

| Cấu hình | Lãi TB/năm | Sụt giảm balance | `+1 bp` | TB/tháng (Trung vị) | % tháng dương | Tháng lỗ nhất | `2026` | Cú sốc `5%` |
| --- | ---: | ---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `1,0× Got + 1,0× ECB v2` (chung TK) | `+45,2%` | `16,2%` | `+32,1%` | `+3,36%` (`+1,51%`) | `67,2%` | `−9,8%` | `+6,6%` | `−23,1%` |
| `1,5× Got + 1,0× ECB v2` | `+59,8%` | `17,3%` | `+42,7%` | `+4,28%` (`+2,42%`) | `67,9%` | `−9,9%` | `+3,3%` | `−34,6%` |
| `1,5× Got + 1,5× ECB v2` | `+72,6%` | `23,5%` | `+49,8%` | `+5,12%` (`+2,25%`) | `67,2%` | `−14,5%` | `+9,3%` | `−34,6%` |
| `2,0× Got + 1,5× ECB v2` | `+89,2%` | `24,6%` | `+61,2%` | `+6,06%` (`+3,16%`) | `67,9%` | `−14,4%` | `+5,8%` | `−46,1%` |
| `2,0× Got + 2,0× ECB v2` | `+103,4%` | `30,4%` | `+68,4%` | `+6,95%` (`+2,98%`) | `66,4%` | `−19,0%` | `+11,7%` | `−46,1%` |

---

## 6. Nghiên cứu `CROSS14` của Codex (`Cross14-Research-20261222-135623`, 22/12/2026) — **KHÔNG TRIỂN KHAI**

- **Chiến lược**: Hồi quy trung bình trên 14 cặp chéo (`AUDCAD, AUDCHF, CADCHF, EURAUD, EURCAD, EURCHF, EURGBP, EURNZD, GBPAUD, GBPCAD, GBPCHF, GBPNZD, NZDCAD, NZDCHF`), cửa sổ `60` phiên, `20` nhóm vị thế thay phiên (`14:00/14:15 UTC`). Đủ 14 cặp từ `01/07/2021` (vì `NZDCHF` bắt đầu `15/02/2021`).
- **Kết luận của Codex**: **Giữ ở giai đoạn nghiên cứu, không đưa vào chạy.**
  - Hiệu suất `01/07/2021 → 18/12/2026`: `Swap 0`: **`+8,27%/năm`**, DD `12,18%`, `2026: −1,53%` | `50% swap Exness Trial7`: `+6,17%`, DD `12,63%`, `2026: −5,25%` | `100% swap`: **`+4,10%`**, DD `13,78%`, `2026: −8,82%` | `100% swap + 1bp`: `+3,83%`, DD `14,21%`, `2026: −9,09%` | `2× swap + 1bp`: `−0,18%`, DD `22,19%`, `2026: −15,82%`.
  - **MT5 `Model=4` Exness Trial7 năm 2026 (`100% real ticks`)**: **`−9,04%`**, DD equity `11,33%`, swap **`−$7.172,50`**, `1.336` deal mở / `2.142` deal đóng.
  - **Ghép danh mục (`01/07/2021–18/12/2026`)**: `2 EA 50/50` đạt `+19,04%/năm` (DD `6,28%`) vs `2 EA + 10% tiền mặt` `+17,67%` (DD `6,02%`) vs `2 EA + 10% CROSS14 (swap 0)` `+18,15%` (DD `5,66%`) vs `2 EA + 10% CROSS14 (có swap)` `+17,89%` (DD `5,77%`). Năm `2026` native: `50/50` `+2,52%` (DD `6,92%`), `+10% tiền mặt` `+2,27%` (DD `6,24%`), `+10% CROSS14` `+1,36%` (DD `6,00%`). Phần giảm DD quá nhỏ so với tiền mặt, trong khi phơi nhiễm CHF từng đạt `3,10×` equity.
  - **Vốn nhỏ (`lot min 0,01` năm 2026)**: `$1.000` trung vị mở được **`0/14` cặp**; `$5.000` mở `9/14` cặp (`65%` vị thế mục tiêu); `$10.000` mở `12/14` cặp (`81%`); `$100.000` mở `14/14` (`98%`).
  - **Fed H.10 (`60/20`, swap 0, `2,5 bp RT`)**: `2000–07: +1,55%/năm` | `2008–14: −0,15%/năm` | `2015–20: +2,05%/năm` | `2021–26: +1,75%/năm`.
  - Độ nhạy tham số (cả 5 biến thể `40/20, 60/10, 60/20, 60/30, 90/20` đều lỗ năm 2026 từ `−9,05%` đến `−11,21%` sau phí).

---

## 7. Danh sách toàn bộ hướng nghiên cứu ĐÃ THẤT BẠI (không lặp lại!)

- **Wave 1–4 (`EA #2 Research`)**: `Asian H1 MR`, `G8 Daily XSREV/XSMOM`, `London ORB` (mọi biến thể lọc SMA20/50/vol), `Daily Donchian`, `1h/4h Shock Rev/Cont`, `WMR 16:00 Month-End`, `DOW × Session` (0 hit), `ECB Month-End`, `PULLBACK200`, `TSMOM 63/126/252d` (26 năm), **`AUDNZD` Daily MR** (âm cả 4 kỷ nguyên `−0,34`), `Gao 2018 Intraday Momentum`, `Night Scalper M15` (`23:00–04:00 UTC`), `KMW` fixing baskets (chỉ `ECB 10:00–14:00 CET` sống sót), `Session-to-Session Handoff`, quét ngày trong tháng `DOM 1..31` (0/806 hit), `Post-ECB 14:00–18:00`, `Month-End DOM 30 / First Bday`.
- **Option 2 (`EA #3 Research` — lọc `vol20 > vol60`)**: `LDN ORB (−0,20)`, `NY ORB (+0,33; DEV −0,55 / OOS +0,96)`, `1h/4h Shock (−0,02..−0,39)`, `WMR/NY/LDN fixes (−0,11..−1,15)`, `Non-Gotobi Tokyo (−0,24..+0,05)`, `BB Squeeze (−0,73/−0,20)`, `DayShock Fade (−0,66) / Follow (+0,28)` — **đều thất bại**.
- **Nghiên cứu phi-FX trước đó của Codex (20/12/2026 — ngoài phạm vi FX)**:
  - `Yoogi Portfolio v1.002` (`XAUUSD/US500/USTEC/BTCUSD`): Dev `19,71%` → OOS tick thực `2025–2026`: `6,33%/năm`, DD `18,95%`.
  - `Crypto H4` (`BTC-ETH-SOL`): Dev `27,64%` → OOS `4,85%` (Binance) / Exness `2025–26: 0,30%`.
  - `Carry FX có exotic/haircut`: `−0,84%`, DD `56,99%`.
  - `VIX CFD`: `3,43%` (DD `39,48%`), short VX `−7,62%`, `CFTC COT`: `−5,56%`, `ETF tiền mặt SPY/QQQ/GLD/IEF`: `11,35%` (DD `21,97%`).
  - `Yoogi Credit Guard v1.002` (ETF Mỹ `SPY/QQQ/GLD` + lọc `HYG/LQD → SHV`): `2020–26: 15,15%` (DD `24,47%`), toàn kỳ `2008–26: 12,02%`.

---

## 8. Tài sản còn giữ lại trên ổ đĩa (sau đợt dọn dẹp 22/12/2026)
- `D:\Yoogi Backtest\ARCHIVE_BACKTEST_NOTES.md` — tệp lưu trữ nhẹ này.
- `D:\Yoogi Backtest\FX28-20261220\m15\` (`197 MB`) + `h10\` (`1,1 MB`) + `fx28_specs.csv` — giữ lại bộ dữ liệu lịch sử nén nhẹ đề phòng sau này cần nghiên cứu tiếp mà không phải tải lại.
- `D:\Project\yoogi 1fa\research\Yoogi Gotobi Final\` (`~9 MB`) — EA #1 hoàn thiện + hướng dẫn + báo cáo HTML gốc.
- `D:\Project\yoogi 1fa\research\Yoogi ECB Final\` — EA #2 `v2.00` hoàn thiện + hướng dẫn + báo cáo HTML `v2` + preset Demo.
- `D:\Project\yoogi 1fa\Yoogi 1FA.ex5` & toàn bộ mã nguồn gốc nhánh `master`.

---

## 9. Nghiên cứu chuyên sâu & khả năng cứu `Yoogi 1FA` (23/12/2026) — **KHÔNG NÊN DÙNG**
*(Chi tiết đầy đủ: `D:\Project\yoogi 1fa\research\Yoogi 1FA Study\BAO_CAO_NGHIEN_CUU_YOOGI_1FA.md`)*
- **Nguyên nhân thất bại trong mã nguồn gốc**: (1) Gấp thếp ẩn (`system_dca_sequence` không reset sau chuỗi lỗ → `1,3^18 ≈ 112,5×` lot gốc, `DCA 19 = 200 lot`, `SL=0`), (2) nới TP lên tới `90 pip` khi đang nợ nhưng TP thường chỉ `15–20 pip`, (3) spread ăn `10–14%` TP trên `NZDUSD (2,0p)` / `USDCAD (2,1p)`, (4) lỗi đóng băng `Range Filter` trong `UpdateIndicatorsState()` khi không có setup, (5) tín hiệu `CT/TF/RF/CCI/Rejection/Displacement/MSS` không có lợi thế sau phí.
- **Kết quả thử cải tiến (bỏ DCA, cắt lỗ cứng, `M15/H1/H4/D1`, 28 cặp, lọc phiên/biến động, đảo chiều, 26,9 năm Fed H.10)**:
  - **Sửa trực tiếp trên 5 cặp gốc**: lỗ cả 5/5 cặp trên `H1`, lỗ mọi phiên (Á/Âu/Mỹ), `EURGBP` Asian MR lỗ `−1,70..−3,03 bp`.
  - **Khung `D1` `14:00 UTC` (loại ảo giác `00:00 UTC`)**: `ORIG_Rejection` trung tính (`+0,09 bp` trước phí); `ORIG_TF_PB_Touch` âm nặng (`−10,38 bp` sau phí); `ORIG_Displacement` âm nặng (`−18,67 bp` sau phí).
  - **Mảnh duy nhất dương nhẹ (`CT Layer A`: `D1` lệch `≥1,5σ` khỏi `EMA50` → hồi về `EMA50`)**:
    - Trên `YOOGI5`: `2000–2026` H.10 **`−1,3%/năm`**, DD `−65,4%`, chỉ `1/4` kỷ nguyên dương → **loại**.
    - Trên `CROSS14` (14 cặp chéo `swap=0`): `2000–2026` H.10 dương `4/4` kỷ nguyên (`13/14` cặp), `Sh=+0,32`, `+4,23%/năm`, DD `−46,10%`; Exness `2016–2026`: `+2,97%/năm` (bản mượt 10 ngày `+5,91%/năm`), DD `−24,3%..−28,3%`, `2026: −2,1%..−5,2%`, ngày tệ nhất H.10 `−10,3%..−20,3%`.
  - **Kết luận**: Quá yếu so với `YoogiGotobiAuto` (`+22,73%`, DD `12,24%`) và `YoogiECBAuto_v2` (`+18,40%`, DD `17,55%`). **Không dựng `Yoogi 1FA v2`.** Mã gốc vẫn giữ nguyên vẹn (`git status`: chỉ `?? research/`).
