# Hướng dẫn sử dụng & nguyên lý hoạt động — Yoogi ECB Auto v2.00 (EA #2)

**Bản nâng cấp hoàn thiện theo yêu cầu `≥ 18%/năm`**, vẫn chỉ **`3` thông số**, độc lập hoàn toàn với `YoogiGotobiAuto` (tương quan ngày chỉ **`+0,0467`**) — kiểm chứng trên **`170.516.152` tick thực Exness `EURUSDm`** (`Model=4, 100% real ticks, 2015-08-10 → 2026-12-18`, `ReconDiff = \$0,00`, `Swap = \$0,00`).

File EA: **[YoogiECBAuto_v2.ex5](YoogiECBAuto_v2.ex5)** *(đã chép sẵn vào `MQL5\Experts\`, bản `v1.00` cũ đã gỡ khỏi `MQL5\Experts\` để khỏi nhầm).*

> **Lưu ý rủi ro**: Kết quả mô phỏng **không bảo đảm lợi nhuận tương lai**. Dù `v2.00` đã giảm mạnh độ nhạy trượt giá so với `v1.00` (`+1,0 bp` tăng gần gấp đôi từ `+6,00%` lên **`+11,79%/năm`**), bạn vẫn **bắt buộc chạy Demo `2–3` tháng** trước khi cân nhắc tiền thật (`InpAllowLive = false`).

---

## 1. Cách đưa vào MT5 và bấm chạy (30 giây)
1. Mở biểu đồ **`EURUSDm`** (hoặc `EURUSD` / `EURUSDc`, khung `M1` hoặc `M15`), tài khoản Exness `UTC+0`, đơn vị **`USD`**, kiểu **`Hedging`** (**`swap = 0` trên mọi loại tài khoản** vì không giữ qua đêm!).
2. Kéo **`YoogiECBAuto_v2`** từ *Navigator → Expert Advisors* vào chart.
3. Giữ nguyên mặc định, tích *Allow Algo Trading*, bật nút **`Algo Trading`** và kiểm tra dòng trạng thái tiếng Việt: **`DANG CHAY BINH THUONG`**, trạng thái bộ lọc biến động **`vol20/vol60`**, đúng giờ châu Âu (`CET`/`CEST`).

---

## 2. Chỉ `3` thông số duy nhất

| Thông số | Mặc định | Ý nghĩa |
| --- | :---: | --- |
| **`InpMode`** | **`MODE_BALANCED`** (`7,0×`) | Chọn 1 trong 3 mức rủi ro đã kiểm chứng bên dưới. |
| **`InpAllowDemo`** | **`true`** | Cho phép chạy ngay trên **Demo**. |
| **`InpAllowLive`** | **`false`** | **Khóa an toàn tiền thật** — giữ `false` cho đến khi Demo đạt. |

### So sánh `v2.00` vs `v1.00` vs `YoogiGotobiAuto` (`Model=4, 100% real ticks`, vốn gốc `$100.000`, `2015–2026`)

| Bản / Chế độ | Vốn cuối (`CAGR`) | `EqDD` | `PF / Sharpe` | `OOS 2021–26` | `+0,5 bp` / `+1,0 bp` / `+1,5 bp` | Số lệnh | `2024` / `2026` |
| --- | ---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `YoogiECBAuto v1` (`4×`, *cũ*) | `\$486.906` (`+14,96%`) | `19,36%` | `1,23 / +1,24` | `+13,28%` | `+10,39% / +6,00% / +1,78%` | `2.307` | `−6,0% / +3,7%` |
| **`v2 MODE_SAFE` (`5,5×`)** | `\$481.843` (`+14,85%`) | **`14,50%`** | **`1,44 / +1,29`** | `+13,51%` | `+12,18% / +9,56% / +7,01%` | `975` | `−3,3% / +10,4%` |
| **`v2 MODE_BALANCED` (`7,0×`, *mặc định*)** | **`\$680.688` (`+18,40%`)** | **`17,55%`** | **`1,43 / +1,27`** | **`+16,42%`** | **`+15,05% / +11,79% / +8,62%`** | **`975`** | **`−4,0% / +13,2%`** |
| **`v2 MODE_GROWTH` (`8,0×`)** | **`\$778.227` (`+19,80%`)** | `18,55%` | `1,42 / +1,25` | **`+17,13%`** | `+16,16% / +12,62% / +9,19%` | `975` | `−3,6% / +13,9%` |
| *Đối chứng: `Gotobi BALANCED`* | `\$1.024.132` (`+22,73%`) | `12,24%` | `1,74 / +1,58` | `+21,72%` | `+20,47% / +18,25% / +16,07%` | `997` | `+30,8% / −5,8%` |

**Lợi nhuận từng năm của `v2.00` (%):**

| Chế độ | 2015* | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026* |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`MODE_SAFE`** | +1,1 | +30,9 | +8,2 | +15,2 | +6,5 | +29,0 | +15,0 | +34,6 | +12,0 | −3,3 | +15,0 | **+10,4** |
| **`MODE_BALANCED`** | +1,3 | +39,9 | +10,3 | +18,2 | +8,3 | +37,4 | +19,0 | +44,1 | +14,7 | −4,0 | +15,8 | **+13,2** |
| **`MODE_GROWTH`** | +1,5 | +44,7 | +10,7 | +19,8 | +8,8 | +43,1 | +20,4 | +44,8 | +17,0 | −3,6 | +14,7 | **+13,9** |

---

## 3. Hai nâng cấp cốt lõi từ `v1.00` lên `v2.00` (không có tham số tối ưu quá khớp)
1. **Bộ lọc biến động không tham số `vol20 > vol60`** *(chỉ tính từ `61` nến D1 đã đóng trước hôm nay — tuyệt đối không nhìn trước tương lai)*:
   - Khi thị trường ngủ (`vol20 <= vol60`), `EURUSD` gần như đi ngang trả spread (`+0,30 bp/lệnh, DD 31%`).
   - Khi biến động mở rộng (`vol20 > vol60`), dòng tiền chốt tỷ giá châu Âu `10:00 → 13:59:45 CET` mạnh gấp nhiều lần (`+3,24 bp/lệnh`, **`p = 0,0006`**, cùng chiều trên `6/6` cặp EUR/USD chính!).
   - Cắt **`58%` lệnh rác**, giúp **lãi kép tăng `+14,96% → +18,40%`, `EqDD` giảm `19,36% → 17,55%`, `PF` tăng `1,23 → 1,43`, `+1,0 bp` gần gấp đôi (`+6,00% → +11,79%`)** và **`2026` tăng vọt lên `+13,2%`**.
2. **Bỏ Thứ 6 đầu tháng (`NFP`)**: âm giống hệt nhau ở cả `DEV` (`−1,80 bp`) lẫn `OOS` (`−2,02 bp`, `Welch p = 0,0252`).

---

## 4. Phối hợp **`YoogiGotobiAuto` + `YoogiECBAuto_v2`** (tách `2` tài khoản con riêng, `corr = +0,0467`!)

| Phân bổ vốn | Vốn cuối (`CAGR`) | Balance DD | **Sharpe** | `+0,5 bp` / `+1,0 bp` | `2026` |
| --- | ---: | :---: | :---: | :---: | :---: |
| `Gotobi 100%` | `\$1.024.132` (`+22,73%`) | `9,89%` | `+1,58` | `+20,47% / +18,25%` | `−5,80%` |
| **`Gotobi 60% + ECB v2 40%`** | **`\$911.101` (`+21,48%`)** | **`7,17%`** | **`+1,98`** | **`+18,75% / +16,09%`** | **`+1,56%`** |
| **`Gotobi 50% + ECB v2 50%`** | **`\$876.338` (`+21,06%`)** | `8,33%` | **`+1,97`** | **`+18,23% / +15,46%`** | **`+3,45%`** |
| `ECB v2 100%` | `\$680.688` (`+18,40%`) | `15,24%` | `+1,27` | `+15,05% / +11,79%` | **`+13,20%`** |

- **`Gotobi 60% + ECB v2 40%`** đạt **`+21,48%/năm`, Balance DD chỉ `7,17%`, Sharpe `+1,98`**, và **`12/12` năm dương** kể cả `2026` (`+1,56%`)!
- Nhắc lại: **tách 2 tài khoản Exness con riêng** (mỗi tài khoản 1 EA) để đúng tỷ lệ rủi ro trên; không gắn cả hai full `100%` chung 1 tài khoản nếu bạn không muốn drawdown cộng dồn gần gấp đôi.
- **Nhắc nhở trung thực**: `v2.00` vẫn có `OOS` Sharpe (`+1,16`) thấp hơn `DEV` (`+1,38`) và thấp hơn `Gotobi` (`+1,58`). Đánh ít lệnh hơn (`~86` lệnh/năm ≈ `7,2` lệnh/tháng) nên có giai đoạn biến động thấp EA sẽ tự tạm nghỉ vài tuần.
