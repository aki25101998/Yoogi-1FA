# Kiểm định Yoogi Portfolio — 20/12/2026

**Chưa đạt mục tiêu 15–20%/năm qua các kiểm định đã đặt trước.** EA Yoogi Portfolio đã biên dịch với 0 lỗi và 0 cảnh báo. Vốn mỗi lượt đối chiếu là 100.000 USD. Tôi đặt ngưỡng sụt giảm equity 25% và yêu cầu lợi nhuận ròng tối thiểu 15%/năm ở ngoài mẫu. Hai kịch bản tăng chi phí và tăng độ trễ cần giữ được ít nhất 12%/năm.

## Kết quả

| Lượt kiểm định | CAGR ròng | Drawdown equity | Vốn cuối kỳ |
| --- | ---: | ---: | ---: |
| 2020–2024, phát triển bằng mẫu Bid/Ask Exness | 19,71% | 23,79% | 245.969,51 USD |
| 2020–2024, tăng chi phí 50% | 16,16% | 25,65% | 211.543,97 USD |
| 2020–18/12/2026, mô phỏng nối toàn kỳ | 15,92% | 23,79% | 279.763,57 USD |
| 2025–18/12/2026, mô phỏng ngoài mẫu | 6,58% | 17,04% | 113.318,66 USD |
| Ngoài mẫu, tăng chi phí 50% | 3,27% | 19,02% | 106.524,12 USD |
| Ngoài mẫu, tăng chi phí 50% và lùi tín hiệu thêm một ngày | 1,43% | 20,81% | 102.822,29 USD |
| Ngoài mẫu, MT5 kiểm tra khớp lệnh bằng tick thực | 6,33% | 18,95% | 112.797,16 USD |
| 2018–2019, kiểm tra trên nguồn giá đóng cửa khác | 7,06% | 20,86% | 114.617,72 USD |

Lượt MT5 chạy hoàn toàn trong Strategy Tester, có **100% real ticks**, 48 giao dịch đã đóng, Profit Factor 1.69 và ký quỹ thấp nhất 8375.63%. Nhật ký ghi 0 yêu cầu thất bại, 0 lần giảm khối lượng theo giới hạn ký quỹ và 0 lần kích hoạt dừng do drawdown. Lãi ròng 12.797,16 USD đã đối chiếu với số dư ở deal cuối, gồm swap mô hình -13.262,83 USD và commission 0,00 USD.

Phân bổ phát triển thu được khoảng 61% tổng phần lãi bằng USD từ Bitcoin. Phần đóng góp của Bitcoin trong ngoài mẫu là -7.781,78 USD. Trong mô phỏng nối toàn kỳ, giai đoạn 2026 tính đến 18/12 âm 8,43%. Khi đối chiếu chi phí bằng mức swap điểm quan sát trên demo ngày 20/12/2026, CAGR ngoài mẫu là 6,41%. Mức swap này là kịch bản nhạy cảm tại một thời điểm. Kiểm tra giả định tăng danh nghĩa lên 2.5 lần trên cùng luật giao dịch cho CAGR ngoài mẫu 12,39% và drawdown 39,75%.

| Năm | Lợi nhuận mô phỏng nối toàn kỳ |
| --- | ---: |
| 2020 | 47,10% |
| 2021 | 22,93% |
| 2022 | -14,37% |
| 2023 | 17,52% |
| 2024 | 35,19% |
| 2025 | 24,19% |
| 2026 | -8,43% |

## Chiến lược và phạm vi

- EA độc lập dùng SMA 200 ngày làm việc cho vàng, S&P 500 và Nasdaq. Bitcoin dùng SMA 120 ngày lịch. Tỷ trọng mục tiêu lần lượt là 40%, 39%, 21% và 20%. Vị thế chỉ mở theo chiều mua khi giá tham chiếu phiên trước nằm trên SMA.
- EA xử lý danh mục tại 15:00 UTC, làm tròn theo bước lot, ưu tiên giảm vị thế trước khi mua thêm và giới hạn tăng giá trị danh nghĩa ở 130% equity. Ngưỡng drawdown 25% kích hoạt đóng vị thế khi thị trường có báo giá để giao dịch. Bản dựng dành cho Tester và demo được bật chủ động.
- Tôi sàng lọc 224 cấu hình theo nhóm Forex trong ngày, xu hướng đa tài sản, phân bổ theo xu hướng, phiên Mỹ, tỷ trọng Bitcoin, kiểm soát biến động và bổ sung dầu Brent. Các cấu hình trong cùng nhóm dùng chung dữ liệu phát triển. Cấu hình Brent dẫn đầu trên dữ liệu phát triển đạt CAGR -0,16% ở 2025–2026. Cấu hình lọc chi phí và dùng biên vào–thoát quanh SMA đạt 3,81%/năm trong 2025–2026. Hai vòng này kiểm tra lại giai đoạn đã dùng với ứng viên trước.
- Mô hình luân chuyển chỉ số Mỹ, châu Âu và châu Á có đối chiếu giá đóng cửa 2010–2019. Cấu hình đứng đầu theo điểm chia giai đoạn và kịch bản chi phí đạt 0,24%/năm trong mô phỏng này.
- Lượt kiểm tra cơ chế dừng sử dụng ngưỡng 1% trong tháng 1/2024. EA ghi nhận vượt ngưỡng, đóng vị thế và dừng mua mới. Drawdown thực tế lên 1,47% khi tài khoản cập nhật theo tick. Preset ngoài mẫu sử dụng ngưỡng 25%.
- Kiểm tra 2018–2019 dùng giá đóng cửa từ S&P 500, Nasdaq-100, hợp đồng vàng và BTC-USD trên nguồn dữ liệu khác. Spread ở lượt này là giả định. Hai năm được dùng để đối chiếu lịch sử sau khi khóa cấu hình.
- Yoogi 1FA gốc dùng đối chứng đạt CAGR **−15,18%**, drawdown equity **91,69%**, từ 01/04/2021 đến 18/12/2026 với vốn 100.000 USD và `InpRiskPercent=1`. Đây là một cửa sổ riêng. Dự án giữ bản Yoogi gốc ở commit `73efee8`, SHA-256 EX5 `A65E957188DF8B155886152E66B7357F8529E3EAAC846EF78E6104B1A58389ED`.

## Dữ liệu, chi phí và cách chạy lại

Kho Exness theo năm thiếu một số đoạn, gồm Nasdaq từ cuối tháng 5/2025. Tôi bổ sung bằng các ZIP theo tháng của Exness và kiểm tra lại từng cặp tháng–symbol. Lượt ngoài mẫu có 775,686,086 dòng tick Bid/Ask đã sắp xếp và nhập vào bốn symbol tùy chỉnh. Nhật ký Tester ghi xử lý 775,686,084 tick trên cả bốn symbol. Giá đầu vào vẫn là báo giá Exness. Một số ngày thiếu báo giá trong cửa sổ 15:00. Phép thử bổ sung 11 quan sát từ các ZIP theo tháng đưa CAGR ngoài mẫu mô phỏng từ 6,58% lên 6,59%. Nến M1 tạo từ chính kho tick được dùng để khởi tạo SMA khi cửa sổ trước ngày test thiếu tick trong Tester.

Mô phỏng Python dùng Bid/Ask lấy mẫu và trượt giá một chiều 0,004% trên vàng và chỉ số, 0,025% trên Bitcoin. Mức swap giả định theo năm 5,5% cho vàng, 6% cho chỉ số và 12% cho Bitcoin. Lượt MT5 dùng spread gốc, swap cố định tương ứng theo lịch rollover, vốn 100.000 USD, đòn bẩy 1:100 và cấu hình khớp tức thời. Lịch swap, phí và thanh khoản lịch sử thật có thể khác với giả định. [Dữ liệu tick Exness](https://www.exness.com/tick-history/) · [Lịch tính swap](https://get.exness.help/hc/en-us/articles/360014709151-About-swap) · [Mô hình Strategy Tester MT5](https://www.metatrader5.com/en/terminal/help/algotrading/testing)

- **Mã nhận dạng EX5 đã kiểm thử** `C0D4DF4E7BEE9C1CAD4B35B7CBC8EEFB0ADE4CBAA9D64E6B420E05B443F4AD6E`.
- **Dữ liệu rút gọn** Giải nén `Tai lap kiem dinh.zip`, mở terminal trong thư mục giải nén và chạy `python crypto_research.py . verify`. Chạy `python independent_validation.py .` để đối chiếu 2018–2019. Tệp khóa tham số ghi cấu hình chọn trước kiểm định.
- **Kiểm định bằng tick** Thư mục gốc của lượt nghiên cứu trên ổ D giữ các ZIP tick, số lượng và giới hạn thời gian của từng tháng, script nhập, preset và báo cáo MT5. Lượt test sử dụng symbol `BTCUSD.YP1220`, H1, Model 4 và mốc kết thúc loại trừ 19/12/2026.
- **Giới hạn kết luận** Hai khoảng ngoài mẫu không xác nhận lợi nhuận 15–20%/năm. Kết quả backtest là kết quả mô phỏng theo những giả định đã nêu. [Investor.gov về kết quả đầu tư mô phỏng](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins-47)
