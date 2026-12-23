# Báo cáo nghiên cứu chuyên sâu EA `Yoogi 1FA` (23/12/2026)

## Kết luận ngắn gọn (trả lời thẳng)
**`Yoogi 1FA` gốc KHÔNG nên sử dụng nữa.** Sau khi đọc toàn bộ mã nguồn và thử nghiệm hơn 20 hướng cải tiến trên **11 năm giá thật Bid/Ask của Exness (28 cặp tiền)** lẫn **26,9 năm dữ liệu Fed H.10 (2000–2026)**, kết luận trung thực là:

1. **Bản gốc `Yoogi 1FA` sẽ rất dễ cháy tài khoản**: nó lỗ nặng `−15,18%/năm` (sụt giảm **91,69%**, nhồi lên tới **200 lot**) ở đợt kiểm tra tick thật 2021–2026.
2. **Mọi cách sửa trực tiếp (bỏ gấp thếp, gắn cắt lỗ, sửa lỗi chỉ báo, đổi khung `M15/H1/H4`, lọc phiên Á/Âu/Mỹ, lọc biến động, đảo chiều lệnh) đều KHÔNG tạo ra lợi nhuận bền vững.**
3. **Chỉ còn 1 ý tưởng gốc duy nhất có lãi dương nhẹ ổn định** (đánh ngược chiều khi giá khung ngày `D1` lệch quá xa đường trung bình `EMA50` trên 14 cặp chéo miễn phí qua đêm). Tuy nhiên, **kể cả bản tốt nhất sau khi "cứu" cũng chỉ lãi khoảng `+3%` đến `+5,9%/năm` nhưng phải chịu sụt giảm `24%` đến `46%`** (có thể tụt 15–20% trong năm xấu) — **quá yếu, thua xa 2 bot bạn đã có là `YoogiGotobiAuto` và `YoogiECBAuto_v2`, thậm chí không đáng bằng gửi tiết kiệm.** Vì vậy, tôi **không dựng bản `Yoogi 1FA v2` mới** để tránh bạn bị ảo tưởng hoặc bỏ tiền thật vào một bot kém hiệu quả.

---

## 1. Tại sao `Yoogi 1FA` gốc từng nhìn có vẻ "ngon" nhưng thực tế lại thua?

Khi đọc kỹ mã nguồn (`Corelogic.mqh`, `Globals.mqh`, `Indicators.mqh`, `ReversalEngine.mqh`, `TrendFollowingEngine.mqh`, `DynamicExitEngine.mqh`), có **5 vấn đề cốt lõi**:

1. **Gấp thếp ẩn (Martingale đội lốt giới hạn 3 lệnh)**:
   - Dù ghi `InpMaxDCAPerChain = 3` (tối đa 3 lệnh mỗi chuỗi), biến đếm `system_dca_sequence` **không reset** khi chuỗi đóng lỗ. Chuỗi sau tiếp tục nhân khối lượng `×1,3` từ chuỗi trước (`1,3^18 ≈ 112,5×` lot gốc!).
   - Chính tài liệu `CONSTITUTION.md` ghi rõ đợt test cũ từng lên `DCA 6–10` ở cả 5 cặp (`EURUSD: 10`, `AUDUSD: 9`, `EURGBP: 8`). Khi thị trường 2026 chạy một chiều dài hơn, bot nhồi tới **DCA 19 (`200 lot`)** và gần cháy sạch tài khoản.
2. **Không có cắt lỗ cứng (`SL = 0`) + nới rộng chốt lời khi đang lỗ**:
   - Lệnh thường chỉ chốt `15–20 pip`, nhưng khi thua lại không cắt lỗ và nới TP lên tới `90 pip` để "gỡ nợ" → đúng kiểu *ăn nhỏ, thua to*.
3. **Phí chênh lệch giá (spread) ăn mòn phần lớn lợi nhuận**:
   - Trong 5 cặp gốc trên Exness: `EURUSD` ~1,0 pip, `AUDUSD` ~1,5 pip, `EURGBP` ~1,6 pip, `NZDUSD` ~2,0 pip, `USDCAD` ~2,1 pip. Với mục tiêu chốt lời ngắn `15–20 pip`, riêng chi phí vào/ra đã mất **10–14% tiền lời**.
4. **Lỗi đóng băng chỉ báo `Range Filter` trong code**:
   - Hàm `UpdateIndicatorsState()` chỉ chạy khi đang có setup mở (`CT` hoặc `TF`), nên lúc thị trường bình thường đường `Range Filter` đứng yên rồi nhảy cóc khi bật lại.
5. **Tín hiệu vào lệnh thực tế KHÔNG có lợi thế thống kê**:
   - Khi tách bỏ DCA và kiểm tra từng thành phần (`CCI ±100`, `Range Filter`, `Rejection`/nến rút râu, `Liquidity Sweep`, `Displacement`, `MSS`, đánh thuận xu hướng `TF`), gần như tất cả đều **lỗ hoặc hòa vốn trước phí, và lỗ rõ sau phí**.

---

## 2. Đã thử những gì để cải tiến `Yoogi 1FA`?

### Nhóm A — Sửa trực tiếp trên 5 cặp gốc (`EURUSD, AUDUSD, USDCAD, EURGBP, NZDUSD`)
- **Bỏ gấp thếp (`No DCA`)** trên tick thật 2021–2026: vẫn lỗ **`−4,65%/năm`**, sụt giảm `25,48%` (cứ 10 đồng thua chỉ thắng ~8 đồng).
- **Gắn cắt lỗ cứng + tỷ lệ lời/lỗ 1:1,5 và 1:2 trên khung `H1`**:
  - Lỗ ở **cả 5/5 cặp** (`EURUSD`, `AUDUSD`, `USDCAD`, `EURGBP`, `NZDUSD`).
  - Lỗ ở **cả 3 phiên** (Á, Âu, Mỹ) và cả giai đoạn biến động thấp lẫn cao.
  - Riêng ý tưởng đánh đảo chiều phiên Á trên `EURGBP` (vốn hay đi ngang): **lỗ đều mọi ngưỡng**.
- **Đổi lên khung `H4` / `D1` (giảm tỷ trọng spread) cho toàn bộ các bộ lọc gốc**:
  - `Trend-Following (TF)` đánh thuận xu hướng: **lỗ âm nặng cả trước phí** ở mọi khung (`M15, H1, H4, D1`) và thua cả trên 26,9 năm Fed H.10.
  - `Displacement` (đuổi theo nến thân dài): **lỗ nặng sau phí** trên `M15, H1, H4, D1`.
  - `Rejection` (nến rút râu pinbar): trên nến ngày `14:00 UTC` thanh khoản cao, **không có lợi thế** (gần bằng 0 trước phí, lỗ sau phí). *(Lưu ý: ban đầu nến `00:00 UTC` tạo ảo giác đảo chiều mạnh do nhiễu giờ giao phiên / giãn spread đêm — kiểm lại bằng giờ `14:00 UTC` đã bóc trần hoàn toàn).*
  - `Range Filter` + `CCI Trap ±100`: **không có lợi thế ổn định** trên 5 cặp gốc qua 26,9 năm.
- **Đảo ngược tín hiệu (`INV`)**:
  - Đảo `Rejection`, đảo `TF`, đảo `Displacement` đều **không thắng bền vững** cả 2 giai đoạn 2015–2020 lẫn 2021–2026 trên `H1, H4, D1` của 28 cặp tiền.

### Nhóm B — Giữ duy nhất mảnh ghép còn sống sót (`CT`: đánh ngược khi giá khung ngày `D1` đi quá xa đường `EMA50`)
Thử bỏ toàn bộ Martingale, bỏ `TF`, bỏ `Sweep/Rejection/MSS` nhiễu, chỉ giữ ý tưởng "giá `D1` lệch `≥ 1,5` độ lệch chuẩn khỏi `EMA50` thì đánh hồi về `EMA50`, tối đa 30 ngày":

| Nhóm cặp tiền | 26,9 năm Fed H.10 (2000–2026) | Giá thật Exness 2016–2026 (`swap = 0`) | Đánh giá |
| --- | --- | --- | --- |
| **5 cặp gốc `Yoogi 1FA`** | Lỗ nhẹ (`−1,3%/năm`, sụt giảm `65%`, chỉ 1/4 giai đoạn dương) | Lãi `+5,0%/năm`, sụt giảm `28,8%`, năm 2026 **−13,1%** | **Không ổn định** |
| **7 cặp chính có USD** | Lỗ (`−4,2%/năm`, sụt giảm `77%`) | — | **Loại** |
| **14 cặp chéo không USD/JPY** (`CROSS14`, miễn phí qua đêm) | Dương cả 4/4 giai đoạn và 13/14 cặp (`+4,2%/năm`, nhưng sụt giảm **`46,1%`**, ngày tệ nhất **`−10,3%`**) | Lãi **`+3,0%/năm`**, sụt giảm **`28,3%`**, năm 2026 **−5,2%** (`2018: −16,8%`, `2022: −15,3%`) | **Quá yếu so với rủi ro** |

Thử thêm mọi biến thể cải tiến trên `CROSS14` (`EMA30`, `EMA100`, giữ 60 ngày, cắt lỗ cứng 4 độ lệch, chờ nến quay đầu xác nhận, chỉ đánh biến động thấp/cao, DCA giới hạn đúng 2 lệnh bằng nhau, đổi 5 khung giờ vào lệnh `08/12/14/16/20 UTC`, làm mượt 5–10 ngày):
- Bản tốt nhất trên dữ liệu Exness 2016–2026 là làm mượt 10 ngày: chỉ đạt **`+5,9%/năm`**, sụt giảm **`−24,3%`**, năm 2026 vẫn lỗ **`−2,1%`**; trên 26,9 năm Fed H.10 chỉ **`+4,0%/năm`**, sụt giảm **`−46,3%`**, ngày tệ nhất **`−20,3%`**.
- Với tài khoản nhỏ dưới \$5.000, giới hạn lot tối thiểu `0,01` cũng không chia đủ vốn cho 14 cặp tiền cùng lúc.

---

## 3. So sánh trực quan với 2 bot bạn đã có

| Bot | Lãi TB/năm (`$100k`, kiểm chứng thật) | Sụt giảm nặng nhất | Tình trạng |
| --- | ---: | ---: | --- |
| **`Yoogi 1FA` gốc** | **−15,18%/năm** *(2021–2026)* | **91,69%** *(cháy/nhồi 200 lot)* | **Bỏ, chỉ giữ đối chứng** |
| **`Yoogi 1FA` cứu tối đa (`CT D1` 14 cặp chéo)** | **+3,0% đến +5,9%/năm** | **24% đến 46%** | **Không đáng chạy** |
| **`YoogiGotobiAuto` (EA #1)** | **+22,73%/năm** *(2015–2026)* | **12,24%** | **Khuyên dùng (Demo trước)** |
| **`YoogiECBAuto_v2` (EA #2)** | **+18,40%/năm** *(2015–2026)* | **17,55%** | **Khuyên dùng (Demo trước)** |

---

## 4. Khuyến nghị cho bạn
- **Không tốn công chỉnh sửa hay chạy `Yoogi 1FA` nữa** (cả Demo lẫn tiền thật).
- **Giữ nguyên thư mục gốc** chỉ để làm tài liệu đối chứng lịch sử (tôi hoàn toàn **không sửa file gốc** nào).
- **Tập trung chạy Demo theo dõi thực tế 2 bot đã hoàn thiện**: `YoogiGotobiAuto` + `YoogiECBAuto_v2` (tách 2 tài khoản con riêng, khóa tiền thật `InpAllowLive = false` cho đến khi kiểm chứng Demo đủ tốt).
- **Tài liệu kỹ thuật & script kiểm chứng đã lưu tại**:
  - `exp1_yoogi_autopsy.py` & `exp1_autopsy_results.csv` (giải phẫu từng tầng `CT/TF` trên `M15/H1/H4/D1`)
  - `exp2_deep_audit_yoogi_ideas.py` & `exp2_ideas_fx28.csv` (quét 28 cặp không chồng lấn)
  - `exp3_h10_and_liquid_d1.py` (kiểm tra 26,9 năm Fed H.10 + nến `14:00 UTC` thanh khoản cao)
  - `exp4_yoogi_ct_salvage_test.py` (kiểm tra `CT Reborn` + lọc phiên Á/Âu/Mỹ trên 5 cặp gốc)
  - `exp5_salvage_deep_dive.py` (kiểm tra sâu 15 biến thể `CT` trên `CROSS14`)
