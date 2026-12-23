# Hướng dẫn sử dụng & nguyên lý hoạt động — Yoogi Gotobi Auto v1.00

**Đây là bản hoàn thiện nhất, tối giản nhất** được xây dựng trên lõi **`v2.03`** (đã qua cả hai đợt kiểm toán độc lập) và kiểm chứng lại trên **`354,45` triệu tick thực Exness** (`Model=4, 100% real ticks, 2015-08-10 → 2026-12-18`, `swap = 0`, `ReconDiff = \$0,00`).

File EA: **[YoogiGotobiAuto.ex5](YoogiGotobiAuto.ex5)** (SHA-256: `3387B19D5463BF2EB25F9B6849096976F019214A6A26BE2C0554165D0D678D0D`, biên dịch `0 lỗi, 0 cảnh báo`).

> **Đọc trước khi kỳ vọng "thu nhập thụ động"**: Giao dịch thuật toán **không phải tiền gửi tiết kiệm bảo đảm lãi**. Sẽ có tháng và năm lỗ (ví dụ năm `2026` tính đến `18/12` bị âm **`−5,80%`** ở chế độ mặc định). Kết quả mô phỏng lịch sử **không bảo đảm lợi nhuận tương lai**. Bạn vẫn cần **chạy Demo 2–3 tháng trên VPS ổn định** để đo trượt giá thực tế trước khi tự quyết định chuyện dùng tiền thật.

---

## 1. Cách đưa EA vào MT5 và bấm chạy (30 giây, không cần chỉnh thông số)

1. **Yêu cầu tài khoản**: Tài khoản **Exness** (múi giờ máy chủ `UTC+0`), đơn vị **`USD`**, kiểu tài khoản **`Hedging`**, có **`USDJPY` và `EURJPY`** trong *Market Watch* (tốt nhất là tài khoản đủ điều kiện **miễn phí qua đêm / swap-free**).
2. **Chép EA**: Mở MT5 → `File` → `Open Data Folder` → vào `MQL5\Experts\` → dán file `YoogiGotobiAuto.ex5` vào đó. Quay lại MT5, bấm chuột phải mục *Expert Advisors* trong *Navigator* → `Refresh`.
3. **Kéo vào biểu đồ**: Mở **1 biểu đồ `USDJPYm`** (hoặc `USDJPY` / `USDJPYc` tùy loại tài khoản Exness của bạn — **chỉ cần 1 biểu đồ duy nhất**, EA **tự nhận diện** luôn cặp `EURJPY` cùng hậu tố!). Khung thời gian nào cũng được (khuyên để `M1` hoặc `M15`).
4. **Bấm OK & bật `Algo Trading`**: Tích `Allow Algo Trading` ở tab *Common*, giữ nguyên mặc định ở tab *Inputs*, bấm `OK` và bật nút **`Algo Trading`** trên thanh công cụ MT5.
5. **Kiểm tra bảng trạng thái tiếng Việt** ở góc trái trên biểu đồ: phải thấy dòng **`Trang thai: DANG CHAY BINH THUONG`**, đúng 2 cặp **`USDJPY... + EURJPY...`**, và **không** hiện cảnh báo múi giờ.
6. **Chạy trên VPS**: Máy tính không được ngủ vào lúc `22:00` tối và `07:54–08:30` sáng giờ Việt Nam, nên nên đặt trên VPS ping thấp gần server Exness.

---

## 2. Chỉ 3 thông số duy nhất (đã loại bỏ toàn bộ thông số rối mắt)

| Thông số | Mặc định | Ý nghĩa dễ hiểu |
| --- | :---: | --- |
| **`InpMode`** | **`MODE_BALANCED`** *(Cân bằng)* | Chọn 1 trong 3 mức rủi ro đã kiểm chứng sẵn bên dưới (mọi thông số kỹ thuật đã khóa chuẩn bên trong). |
| **`InpAllowDemo`** | **`true`** | Cho phép chạy ngay trên tài khoản **Demo** (kéo vào là chạy luôn). |
| **`InpAllowLive`** | **`false`** | **Khóa an toàn cho tài khoản tiền thật.** Giữ nguyên `false` cho đến khi bạn tự kiểm tra Demo 2–3 tháng đạt tiêu chí ở mục 6. |

### Nên chọn chế độ `InpMode` nào? *(Backtest `100% real ticks`, vốn gốc `100.000 USD`, `2015–2026`)*

| Chế độ | Đòn bẩy nội bộ (`UJ/EJ L1 · L2`) | Kết quả `2015–2026` (`FULL`) | Kết quả `2021–2026` (`OOS`) | Sau thêm `+1,0 bp RT` trượt giá* | Sau thêm `+1,5 bp RT` | `2026` *(đến 18/12)* | Trần rủi ro đuôi mô hình** |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **`MODE_BALANCED`** *(mặc định — khuyên dùng)* | `5× + 5× · 5×/0×` | **`\$1.024.132` (`+22,73%/năm`)**<br>DD `12,24%` · PF `1,74` · Sh `+1,58` | **`+21,77%/năm`**<br>DD `12,24%` · Sh `+1,54` | **`+18,25% / DD 13,51%`**<br>*(OOS: `+17,36%`)* | **`+16,07% / DD 15,82%`** | `−5,80%` | **`≤ 28%`** |
| **`MODE_SAFE`** *(an toàn hơn)* | `4× + 4× · 6×/0×` | **`\$778.827` (`+19,81%/năm`)**<br>DD **`9,22%`** · PF **`1,80`** · Sh **`+1,68`** | **`+19,16%/năm`**<br>DD **`9,21%`** · Sh **`+1,64`** | `+15,77% / DD 11,04%`<br>*(OOS: `+15,17%`)* | `+13,80% / DD 13,27%` | **`−4,41%`** | **`≤ 28%`** |
| **`MODE_GROWTH`** *(lợi nhuận cao hơn)* | `6× + 6× · 4×/0×` | **`\$1.309.828` (`+25,42%/năm`)**<br>DD `14,89%` · PF `1,70` · Sh `+1,51` | **`+24,18%/năm`**<br>DD `14,89%` · Sh `+1,46` | **`+20,53% / DD 15,69%`**<br>*(OOS: `+19,37%`)* | **`+18,15% / DD 17,98%`** | `−6,92%` | **`≤ 28%`** |

*\*Tại `USDJPY ≈ 150`, `1,0 bp ≈ 1,5 pip`. Mọi lượt đều có `0` lần chạm SL `1,5%`, `ReconDiff = \$0,00`, `Swap = \$0,00`.*
*\*\*Trần `≤ 28%` được tính ngay trong lúc EA mở lệnh: kể cả kịch bản **cả `USDJPY L1` và `EURJPY L1` cùng dính SL `1,5%` trong ngày rồi `USDJPY L2` tiếp tục gap ngược `3,0%` do BoJ can thiệp**, EA sẽ tự co lot trong lúc drawdown để lỗ mô hình từ đỉnh vẫn nằm dưới `28%`.*

**Lợi nhuận từng năm (%) trên mô phỏng lịch sử `100% real ticks`:**

| Chế độ | 2015* | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026* |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`MODE_BALANCED`** | +4,51% | +60,80% | +35,60% | +4,77% | +9,48% | +21,39% | +11,80% | +41,83% | +38,25% | +30,84% | +19,45% | **−5,80%** |
| **`MODE_SAFE`** | +4,01% | +50,45% | +29,93% | +4,40% | +9,27% | +18,19% | +10,11% | +35,56% | +31,17% | +26,38% | +20,13% | **−4,41%** |
| **`MODE_GROWTH`** | +4,92% | +71,00% | +41,21% | +4,98% | +9,34% | +24,52% | +13,35% | +47,86% | +45,48% | +35,05% | +18,02% | **−6,92%** |

*\*`2015` bắt đầu từ `10/08/2015`; `2026` tính đến `18/12/2026`.*

> Lưu ý: **`CAGR`** là tăng trưởng kép hàng năm (để lãi tự cộng dồn vào vốn, lot tự tăng theo tài khoản). Nếu bạn rút hết lãi hàng tháng thì mức tăng trên tổng tài sản sẽ thấp hơn CAGR.

---

## 3. Nguyên lý hoạt động — EA kiếm tiền từ đâu?

EA khai thác một **hiệu ứng dòng tiền thực tế tại Nhật Bản** đã được công bố trong nghiên cứu tài chính (*Ito & Yamada*, *Journal of International Money and Finance*), gọi là **Tokyo Gotobi Fix** — **hoàn toàn không dùng chỉ báo kỹ thuật phức tạp, không DCA, không gồng lỗ, không martingale**:

1. **Chuyện gì xảy ra ở Nhật mỗi tháng?**
   - Ở Nhật, các công ty xuất nhập khẩu có thói quen thanh toán hóa đơn vào các ngày **5, 10, 15, 20, 25, 30** hàng tháng (gọi là ngày *Gotobi*).
   - Vào **`09:55 sáng giờ Nhật`** (`07:55` sáng giờ Việt Nam), các ngân hàng Nhật công bố tỷ giá tham chiếu thanh toán (TTM Fix). Trước giờ đó, doanh nghiệp nhập khẩu Nhật phải **mua ngoại tệ (USD, EUR) / bán JPY** rất mạnh để trả tiền hàng → đẩy `USDJPY` và `EURJPY` **có xu hướng nhích tăng**.
   - **Ngay sau `09:55:00 JST`**, lực mua bắt buộc này biến mất → `USDJPY` **thường điều chỉnh giảm lại** trong khoảng `30–35` phút kế tiếp.

2. **Lịch giao dịch cụ thể theo giờ Việt Nam (`UTC+7`)** *(EA tự tính theo giờ Nhật `UTC+9`, Nhật không có đổi giờ mùa hè)*:
   - **Chân 1 (`L1` — Mua trước giờ fix)**: vào lúc **`22:00` tối hôm trước** (`00:00 JST`, chỉ áp dụng cho ngày Gotobi rơi vào **Thứ 3 – Thứ 6**, **bỏ qua ngày `30`** vì cuối tháng có lực bán USD tái cân đối ngược chiều). EA **MUA `USDJPY` và `EURJPY`**.
   - **Đóng `L1`**: vào lúc **`07:54:45` sáng** (`09:54:45 JST` — sớm hơn fix `15` giây để thoát trước cú xả).
   - **Chân 2 (`L2` — Bán sau giờ fix)**: cũng vào lúc **`07:54:45` sáng** (áp dụng Thứ 2 – Thứ 6, **kể cả ngày `30`**), EA chỉ **BÁN `USDJPY`** nếu giá sáng hôm đó từ **`06:00 → 07:54:45` sáng giờ VN** (`08:00 → 09:54:45 JST`) **đang giảm** *(vì khi đã có lực mua Gotobi mà giá vẫn giảm, lực bán vĩ mô đang rất mạnh — vừa hết lực đỡ lúc fix giá dễ rớt sâu hơn)*. Nếu sáng đó giá tăng → EA tự bỏ qua `L2` hôm đó!
   - **Đóng `L2`**: đúng **`08:30:00` sáng** (`10:30:00 JST`). Sau đó cả ngày EA **đứng ngoài hoàn toàn**.

3. **Tại sao bỏ các ngày Gotobi rơi vào cuối tuần?**
   - Kiểm chứng trên cả `7/7` cặp JPY cho thấy khi `5, 10, 15, 20, 25, 30` rơi vào Thứ 7 / Chủ nhật và dời về Thứ 6 (*Fri-Shift*), hiệu ứng yếu/mất đi hẳn (do lẫn dòng tiền chốt tuần và rủi ro tin BoJ Thứ 6). EA chỉ đánh **đúng ngày lịch (`5, 10, 15, 20, 25, 30`)**.

---

## 4. Các lớp bảo vệ an toàn tích hợp sẵn bên trong

Bạn không phải nhớ bật từng lớp vì tất cả đều đã khóa cứng bên trong `YoogiGotobiAuto.ex5`:

- **Không DCA / Không Martingale / Không Grid**: mỗi chân chỉ vào đúng 1 lần duy nhất mỗi ngày Gotobi, đóng đúng giờ.
- **Cắt lỗ cứng `1,5%` đặt trực tiếp trên server Exness** (`broker-side SL`): ngay sau khi khớp lệnh, EA kiểm tra lại SL theo **giá khớp thực tế**; nếu bị thiếu SL hoặc sửa lỗi thì EA tự đóng lệnh ngay.
- **Tự co lot thông minh theo mức sụt giảm (`Tail Budget 28%`)**: khi tài khoản gần đỉnh vốn, EA dùng đủ công suất; khi tài khoản đang lỗ (drawdown), EA **tự động giảm kích thước lệnh** để kể cả kịch bản cực xấu (**2 SL `L1` + 1 cú gap BoJ `3,0%` trên `L2`**) cũng không vượt trần lỗ mô hình `28%` tính từ đỉnh.
- **Ngắt cầu chì tự động ở `DD 25%`**: nếu drawdown thực tế chạm `25%`, EA **dừng mở lệnh mới hoàn toàn** và đóng sạch vị thế đang mở (giữ nguyên trạng thái kể cả khi restart MT5).
- **Tránh bẫy ngày lễ cuối năm**: tự bỏ qua **`24–26/12`**, **`31/12`** và **`01–03/01`** (tránh bị kẹt lệnh qua Giáng Sinh/Tết Tây như sự cố `25/12/2020`).
- **Bộ lọc spread chỉ chặn lúc MỞ lệnh** (`USDJPY ≤ 4,0 pip`, `EURJPY ≤ 5,0 pip`): **không bao giờ** chặn việc ĐÓNG lệnh.
- **Bảo vệ khi restart / mất mạng / đóng dở**: lưu trạng thái ngày đã giao dịch, đỉnh vốn và cờ dừng `DD` vào `GlobalVariable` + đối chiếu lịch sử deal → **không bao giờ vào lại** lệnh đã bị SL trong cùng ngày. Kiểm tra `OrderCheck` + giới hạn margin `80%` + lịch trần lot ngày/đêm Exness (**`USDJPY 300/200 lot`, `EURJPY 200/60 lot`**).
- **Khóa an toàn giờ server**: cảnh báo ngay trên biểu đồ nếu múi giờ server khác `UTC+0`, và **tự khóa chạy Live** nếu gắn nhầm lên sàn khác múi giờ `UTC+0`.

---

## 5. Các rủi ro thực tế cần chấp nhận (nói thẳng để không bị bất ngờ)

1. **Rủi ro trượt giá thực tế quanh `07:54:45` sáng giờ VN**: lợi nhuận mô phỏng sẽ giảm nếu Exness trượt giá xấu hơn lịch sử (bảng mục 2 đã tính sẵn trường hợp tệ hơn `+1,0` và `+1,5 bp RT`).
2. **Rủi ro sự kiện bất ngờ (BoJ can thiệp tỷ giá / họp chính sách / đứt mạng)**: SL cứng có thể bị trượt qua giá đặt khi giá gap mạnh, và nếu server/feed đứt đúng giờ đóng (từng xảy ra ngày `05/12/2025` trên dữ liệu Exness), lệnh sẽ bị giữ chờ tới khi có quote mới.
3. **Không phải năm nào cũng lời**: năm `2026` (đến `18/12`) đang âm `−4,41%` đến `−6,92%` gốc (và khoảng `−6,5%` đến `−8,5%` sau thêm `1 bp`). Nếu bạn cần lợi nhuận đều tăm tắp từng tháng thì EA này **không phù hợp**.
4. **Rủi ro thay đổi điều kiện swap-free / HMR của Exness**: Exness có thể thu hồi swap-free tùy hành vi giữ lệnh qua đêm (`L1` giữ qua đêm ~`3–4` lần/tháng), và hạ đòn bẩy tạm thời (*HMR 1:200*) quanh tin mạnh hoặc cuối tuần. *(Tại `1:200`, `U5+E5` chỉ dùng `~5%` vốn làm margin nên vẫn dư nhiều, nhưng vẫn cần kiểm tra thực tế trên tài khoản của bạn.)*
5. **Rủi ro thống kê**: `v2.03`/`Auto v1.00` thừa hưởng 4 cải tiến chọn từ dữ liệu `2015–2026` (và `EURJPY` có kết quả `H.10 2000–2014` âm trên nến 24 giờ trưa NY). Ngoài đời thực nên kỳ vọng thận trọng thấp hơn backtest (`Sharpe` thực tế khoảng `1,0–1,4` thay vì `1,6–2,0`).

---

## 6. Lộ trình 3 bước trước khi nghĩ đến tiền thật

1. **Chạy Demo `2–3 tháng`** (bật sẵn `InpAllowDemo=true`, giữ `InpAllowLive=false`, khuyên dùng `MODE_BALANCED` trên VPS).
2. **Lấy file log trượt giá tự động**: vào `File` → `Open Data Folder` → lùi lên thư mục `Common\Files\YoogiGotobiAuto\Events-<số tài khoản>-M0.csv`, kiểm tra tối thiểu **`30` vòng lệnh khép kín**:
   - **ĐẠT** khi: trượt giá RT trung bình (`slip_bps`) **`≤ 0,50 bp`**, p95 **`≤ 1,50 bp`**, không bị tính swap bất lợi, không trùng lệnh, đóng đúng giờ `07:54:45` và `08:30` VN.
   - **KHÔNG ĐẠT** khi: trượt giá vượt ngưỡng trên, thường xuyên lỗi/requote hoặc vị thế không đóng đúng giờ → **không bật Live**, kiểm tra lại loại tài khoản (Pro/Raw) hoặc VPS.
3. Chỉ khi **Demo ĐẠT** và bạn **tự chấp nhận rủi ro thua lỗ**: bắt đầu bằng **số vốn nhỏ bạn sẵn sàng chịu mất tối đa `28–30%`**, rồi mới tự đổi `InpAllowLive=true` trên biểu đồ của bạn.

---

## 7. Cấu trúc thư mục bàn giao
- `YoogiGotobiAuto.mq5` / `YoogiGotobiAuto.ex5` — EA hoàn thiện tối giản (`3` input, `0 lỗi, 0 cảnh báo`).
- `HUONG_DAN_VA_NGUYEN_LY_EA.md` — tài liệu này.
- `compile.log`, `parse_final.py`, `SHA256.json`.
- `mt5_reports/` — toàn bộ báo cáo HTML, biểu đồ PNG và `final_summary.json` của 6 lượt MT5 `Model=4` (`FULL` & `OOS` cho cả 3 chế độ).
- Các bản cũ (`Yoogi 1FA` gốc `master/73efee8`, `v1.00`, `v2.01`, `v2.02`, `v2.03`) đều được giữ nguyên làm đối chứng.
