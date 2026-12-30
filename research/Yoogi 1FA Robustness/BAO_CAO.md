# Kiểm định khả năng chịu lỗ của Yoogi 1FA

## Kết luận

**Tham số bảo toàn vốn được chọn là `InpRiskPercent = 0`.** Các cấu hình giao dịch chưa đạt tiêu chí về lợi nhuận sau chi phí và độ ổn định qua nhiều giai đoạn. Preset chặn mở rổ mới và mở thêm DCA ở cả năm cặp. EA áp dụng các điều kiện thoát lệnh hiện có cho vị thế đang giữ. Lượt kiểm tra từ 01 đến hết 19/01/2026 trên bản gốc ghi nhận **0 giao dịch**, **0 USD P&L** và **100% tick thực**. Cùng giai đoạn, đối chứng đặt rủi ro 1% đã có tín hiệu được khớp. [Preset dừng mở lệnh](Yoogi%201FA%20-%20Dung%20mo%20lenh.set)

## Đối chứng và rủi ro trong mã

| Bản dựng gốc, 5 cặp | Kết quả |
| --- | ---: |
| Vốn đầu kỳ, MT5 Model 4, 01/04/2021–18/12/2026 | 100.000 USD |
| Số dư cuối kỳ tại `InpRiskPercent=1,0` | 39.025,87 USD |
| Sụt giảm equity lớn nhất theo tỷ lệ | 91,69% |
| Profit Factor | 0,94 |
| Lot lớn nhất và bậc lớn nhất ghi nhận | 200 lot / DCA 19 |

Các số trên lấy từ hồ sơ lượt kiểm thử tick thực đã lưu. Bản `.ex5` dùng làm đối chứng trong lượt mới có cùng SHA-256 `A65E957188DF8B155886152E66B7357F8529E3EAAC846EF78E6104B1A58389ED`. [Hồ sơ backtest gốc](../ARCHIVE_BACKTEST_NOTES.md)

Khi chạy lại bản gốc riêng cho năm 2026 và khởi tạo từ 100.000 USD, kết quả là **+13.269,91 USD**, **drawdown equity 22,52%**, PF **1,25** và lot lớn nhất **14,28**. Lượt này khởi đầu với trạng thái Recovery mới. Khoản lỗ **231.101,51 USD** ghi riêng cho năm 2026 trong hồ sơ gốc thuộc lượt nhiều năm, có số dư và bậc Recovery tích lũy từ các năm trước.

Mã gốc giới hạn ba vị thế trong mỗi rổ. Khi một rổ lỗ, rổ sau tiếp tục bậc DCA tích lũy và nhân lot cơ sở với `1,3^(bậc−1)` trước bước làm tròn và giới hạn của broker. `InpRiskPercent` gốc được dùng để tính lot theo số dư, còn vị thế đầu rổ được gửi với SL bằng 0. Vì vậy, giá trị input này không biểu diễn tỷ lệ vốn có thể mất ở một mức giá cắt lỗ. [Tính lot](../../Globals.mqh#L1156) · [Mở rổ và DCA](../../Corelogic.mqh#L360)

## Thay đổi cách nhận diện tín hiệu trên 28 cặp

Quét 243 cấu hình cho từng cặp ngoại hối G8, tổng cộng **6.804 cấu hình duy nhất** và **13.608 lượt mô phỏng** theo hai mức chi phí. Ba nhóm tín hiệu gồm đảo chiều sau khi giá giãn khỏi EMA, phá biên theo xu hướng và hồi theo xu hướng. Mỗi nhóm thử ba mức score `55/67/79`, ba khoảng SL theo ATR `0,9/1,3/1,8`, ba tỷ lệ TP `1/1,5/2 R` và ba giới hạn giữ lệnh `2/4/7 giờ`.

| Kết quả quét | Spread Exness + 0,25 pip khứ hồi | Spread Exness + 2 pip khứ hồi |
| --- | ---: | ---: |
| Lãi ở cả ba giai đoạn | 2 / 6.804 | 0 / 6.804 |
| Qua tiêu chí giai đoạn chọn và kiểm tra | 3 / 6.804 | 0 / 6.804 |
| Qua toàn bộ tiêu chí, gồm 2024–2026 | 0 / 6.804 | 0 / 6.804 |

Hai cấu hình có lãi ở cả ba giai đoạn ở mức chi phí thấp thuộc cùng nhóm phá biên USDJPY. Cả hai mất điều kiện khi tăng chi phí. Lệnh tệ nhất trong toàn bộ lượt quét chịu **−4,23 R** ở kịch bản chi phí cao do khoảng trống giá đi qua SL. `1 R` là mức lỗ dự kiến từ giá vào đến SL theo khoảng cách ban đầu. [Kết quả 28 cặp](screen_by_pair.csv)

Mô phỏng dùng OHLC Bid/Ask M15 tổng hợp từ tick Exness. Tín hiệu tính từ nến H1 đã đóng, thực thi ở báo giá M15 tương ứng và dùng giá mở nếu thị trường nhảy qua SL. Nếu cả TP và SL nằm trong cùng nến, mô phỏng hạch toán SL trước. Giới hạn giờ vào là 07:00–16:00 UTC và thoát theo thời gian vào lúc 18:45 UTC hoặc báo giá tiếp theo nếu thiếu dữ liệu. Mô phỏng tính chênh lệch Bid/Ask và hai mức trượt giá giả định. Những khoảng trống dữ liệu hoặc qua phiên có thể tạo giao dịch giữ lâu hơn thời gian dự kiến. [Mô hình mô phỏng](screen.py)

Giai đoạn chọn là 2016–2020, kiểm tra là 2021–2023 và giai đoạn gần nhất là 2024–18/12/2026. Tiêu chí lần lượt yêu cầu tối thiểu `60/40/40` giao dịch, lãi sau chi phí và ít nhất `3/2/2` năm dương ở từng đoạn. Đây là phân tách theo thời gian trong lượt quét hồi cứu. Dữ liệu đến 2026 đã từng được dùng trong nghiên cứu cũ của dự án.

## Thiết kế lượt thử trên EA gốc

Biến thể dành riêng cho Strategy Tester giữ hai bộ nhận diện CT và FT của EA và thay cơ chế định cỡ vị thế. Biến thể mở một vị thế cho mỗi cặp, không cộng nợ vào TP, không nhân lot sau lỗ và gửi SL cùng yêu cầu mở vị thế. Ngân sách lỗ dự kiến được tính bằng `OrderCalcProfit`, có đệm 2 pip và làm tròn lot xuống theo bước broker. Trước khi mở, EA đo lại rủi ro của các vị thế đang giữ, giới hạn ngân sách danh mục ở 0,75%, tối đa ba vị thế và margin tối đa 25% mức vốn dùng để định cỡ. Gap và trượt giá có thể khiến lỗ thực tế vượt ngân sách dự kiến.

Quét ba score đồng nhất `90/95/100`, ba SL `20/35/50 pip` và ba tỷ lệ vốn đến SL `0,125/0,25/0,375%` trên cả năm cặp. Thử phối trọng số lot `0/50/100%` trên các giao dịch đã xuất, có ít nhất một cặp ở 100%. Thử thêm score riêng `90/95/100` hoặc tắt từng cặp, với cùng mức SL và rủi ro danh mục. Phép phối sử dụng P&L theo ngày đã tất toán và trừ thêm 1 pip mỗi chiều. Việc thay đổi tổ hợp có thể làm đổi thứ tự và khối lượng giao dịch được khớp, nên tổ hợp lọt vòng sàng lọc cần được chạy lại bằng chính EA. [Mã dựng bản kiểm thử](build_native.py) · [Tính ngân sách và gửi SL](AuditRisk.mqh) · [Đối soát deal và thử trọng số](analyze_native.py)

### Kết quả quét sau khi đồng bộ dữ liệu DXY

Hai lượt thăm dò cho thấy số tín hiệu CT thay đổi mạnh giữa các lượt có cùng score và SL. Khi ghi thời điểm DXY sẵn sàng, các lượt xuất hai mốc **03/01/2021** và **19/05/2021**. Vòng chốt dùng **01/06/2021–31/12/2025**, kiểm tra nến H1 và M5 đã đóng của `DXYm` trước khi bắt đầu. Cả 27 lượt có cùng thời điểm DXY sẵn sàng và cùng số nến DXY. Vòng này dùng MT5 Model 1, mô phỏng theo OHLC M1. Các lượt xác nhận 2026 dùng Model 4 trên tick thực.

| Phạm vi kiểm tra | Kết quả |
| --- | ---: |
| Cấu hình MT5 5 cặp có lãi với chi phí gốc | 0 / 27 |
| Cấu hình MT5 5 cặp có lãi sau khi trừ thêm 2 pip khứ hồi | 0 / 27 |
| Phối trọng số lot theo P&L đã thực hiện qua sàng lọc | 0 / 5.697 |
| Phối score riêng từng cặp theo P&L đã thực hiện qua sàng lọc | 0 / 9.207 |

Cấu hình có lỗ ròng thấp nhất trong 27 lượt là score **90**, SL **50 pip**, rủi ro **0,125%** mỗi lệnh. Với 1.349 vị thế đã tất toán, cấu hình lỗ **647,21 USD**, sụt equity **3,57%** và lỗ **7.067,97 USD** sau khi tăng chi phí. Cấu hình có lỗ thấp nhất sau stress là score **100**, SL **50 pip**, rủi ro **0,125%**, với kết quả stress **−4.097,00 USD**.

Phép phối yêu cầu sau chi phí có ít nhất 45 vị thế và 2 năm dương ở giai đoạn 2021–2023, ít nhất 30 vị thế và cả 2 năm dương ở giai đoạn 2024–2025, đồng thời năm tệ nhất lỗ tối đa 3% vốn đầu kỳ. NZDUSD đứng riêng ở score 100, SL 35 pip và rủi ro 0,375% có lãi sau stress ở cả hai đoạn trong phép phối, với 26 và 13 vị thế. Phép phối được đánh giá bằng drawdown số dư theo ngày. Cột drawdown equity lấy trực tiếp từ lượt MT5. [27 lượt MT5 đã đồng bộ](native_grid.csv) · [Kết quả năm, cặp và nhánh CT/FT](native_grid_by_year_pair.csv)

### Kiểm thử tick thực năm 2026 với SL 35 pip

Lượt kiểm thử từ 01/01/2026 đến hết 18/12/2026, vốn 100.000 USD, đòn bẩy 1:100, score gốc từng cặp, trọng số lot bằng nhau, 0,25% vốn mỗi lệnh và độ trễ 250 ms. Báo cáo MT5 ghi chất lượng dữ liệu `100% real ticks`.

| Chỉ số | Kết quả |
| --- | ---: |
| Lãi/lỗ ròng | −3.367,05 USD |
| Sụt giảm equity lớn nhất theo tỷ lệ | 3,99% |
| Profit Factor MT5 | 0,63 |
| Vị thế đã tất toán / có lãi | 106 / 67 (63,21%) |
| Vị thế đóng do SL phía máy chủ | 39 |
| Lot lớn nhất / lỗ nặng nhất một vị thế | 0,95 lot / −282,62 USD |
| Lãi/lỗ sau khi trừ thêm 2 pip khứ hồi vào deal đã khớp | −4.773,44 USD |

| Cặp | Vị thế | Lãi/lỗ ròng (USD) | Sau khi tăng chi phí (USD) |
| --- | ---: | ---: | ---: |
| EURUSD | 15 | −231,74 | −430,74 |
| AUDUSD | 17 | −821,33 | −1.045,33 |
| USDCAD | 33 | −1.369,32 | −1.809,26 |
| EURGBP | 5 | −429,61 | −495,46 |
| NZDUSD | 36 | −515,05 | −992,65 |

MT5 tính 101 lệnh thắng trên 140 lượt tất toán, gồm các lần chốt từng phần. Bảng dùng vị thế đã tất toán và cộng phí, swap cùng các phần đã chốt để đo tỷ lệ thắng theo quyết định vào lệnh. Bản thử `YG1FA_AuditBounded.ex5` biên dịch bằng MetaEditor với **0 lỗi, 0 cảnh báo** và chỉ khởi tạo trong Strategy Tester.

Các lượt kiểm tra bổ sung dùng cùng dữ liệu tick thực và độ trễ 250 ms.

| Cấu hình | Vị thế | Tỷ lệ thắng vị thế | Lãi/lỗ ròng (USD) | Sụt giảm equity | Sau khi tăng chi phí (USD) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Năm cặp, score 95, SL 50 pip, rủi ro 0,25% | 159 | 73,58% | −2.465,64 | 4,07% | −3.978,73 |
| Năm cặp, score 95, SL 50 pip, rủi ro 0,125% | 159 | 73,58% | −1.195,19 | 2,00% | −1.945,60 |
| Cấu hình 0,125% trên, cập nhật CCI và Range Filter ở mỗi nến M5 đóng | 193 | 72,02% | −1.951,73 | 2,65% | −2.850,26 |
| EURGBP + NZDUSD, score 100, SL 35 pip, rủi ro 0,25% mỗi cặp | 22 | 54,55% | −1.190,04 | 1,66% | −1.484,48 |
| EURGBP score 100 + NZDUSD score 90, SL 35 pip, rủi ro 0,25% mỗi cặp | 61 | 59,02% | −2.345,21 | 2,39% | −3.152,59 |
| EURGBP + NZDUSD, score 100, SL 50 pip, rủi ro 0,125% mỗi cặp | 20 | 75,00% | −109,96 | 0,42% | −205,51 |
| EURGBP riêng, score 100, SL 50 pip, rủi ro 0,125% | 4 | 100,00% | +171,24 | 0,13% | +152,49 |

Ở biến thể cập nhật liên tục, CCI và Range Filter có bộ nhớ thời điểm riêng. EA chỉ cập nhật mỗi chỉ báo một lần khi có dữ liệu của nến M5 đã đóng, kể cả ngoài các giai đoạn setup CT và FT. Lượt thử có thêm 34 vị thế và kết quả net giảm 756,54 USD so với cấu hình 0,125% cùng score và SL.

EURGBP riêng có **4 vị thế** trong năm 2026. Khi chạy độc lập cùng cấu hình từ 01/06/2021 đến hết 2025 trên MT5 Model 1, có **126 vị thế**, lỗ **1.322,83 USD**, PF **0,69** và lỗ **1.906,29 USD** sau khi tăng chi phí. [Các lượt xác nhận](confirmed_runs.csv) · [Đối soát báo cáo tick thực 2026](mt5_real_ticks_2026.json)

## Tái lập

Chạy `python test_screen.py` để kiểm tra SL khi hai ngưỡng cùng nằm trong nến, khớp qua gap, thoát theo giờ và tính nhân quả của tín hiệu. Chạy `python screen.py <FX28-20261220> <output>` với gói dữ liệu Exness lưu trên máy. Lượt quét dùng Python 3.12.10, NumPy 2.3.5, pandas 3.0.3, PyArrow 20.0.0 và Numba 0.63.1. CSV chi tiết gồm tổng R, tỷ lệ thắng, lãi gộp, lỗ gộp và đuôi lỗ theo từng cặp, cấu hình và năm.

`build_native.py` lấy mã 1FA gốc và tạo nguồn trong thư mục dựng riêng. Biên dịch `YG1FA_AuditBounded.mq5` bằng MetaEditor rồi chạy `run_native.ps1` với terminal kiểm thử, thư mục kết quả và tùy chọn `-Grid`. Tùy chọn `-Model 4` dùng tick thực và `-Delay 250` mô phỏng trễ 250 ms. Có thể đối chiếu số dư, lịch sử, mức trễ và chất lượng dữ liệu từ báo cáo Strategy Tester. Bản biên dịch cuối có SHA-256 `479EC152973795BD3CDD33F53530F9133876FF427F1597229BA04C20BD995D8E`. Mã nguồn thử nghiệm, `.ex5`, báo cáo HTML và giao dịch chi tiết nằm trong `D:\Yoogi Backtest\1FA-Robustness`. [Tài liệu Strategy Tester của MetaTrader](https://www.metatrader5.com/en/terminal/help/algotrading/testing) · [Tham số cấu hình MT5](https://www.metatrader5.com/en/terminal/help/start_advanced/start)
