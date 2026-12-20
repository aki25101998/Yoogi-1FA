# Kiểm định mở rộng EA — 20/12/2026

**Chưa có cấu hình xác nhận lợi nhuận ròng 15–20%/năm với drawdown equity trong ngưỡng nghiên cứu 25%.** Yoogi Portfolio v1.002 vẫn là bản đối chứng đã biên dịch và chạy MT5. Lượt ngoài mẫu 2025–18/12/2026 đạt 6,33%/năm và drawdown 18,95%. Mọi lượt kiểm định trong báo cáo này dùng mô phỏng hoặc tài khoản demo để đọc thông số hợp đồng.

## Kiểm định crypto với chi phí

Luật xu hướng BTC–ETH–SOL được khóa theo dữ liệu 2018–2023, đạt 27,64%/năm trong giai đoạn đó. Trên dữ liệu spot Binance 2024–18/12/2026 giữ riêng, lợi nhuận chỉ còn **4,85%/năm**, drawdown **25,58%**. Tăng phí giả định 50% cho CAGR -0,71%. Phép chẩn đoán bỏ toàn bộ chi phí cho CAGR 17,21%. [Kho dữ liệu Binance](https://github.com/binance/binance-public-data)

Demo Exness báo SOLUSDm ở chế độ tắt giao dịch. Tôi khóa riêng cấu hình BTC–ETH đứng đầu theo dữ liệu phát triển trước khi chấm các giao dịch của hai mã. [Chế độ giao dịch symbol trong MQL5](https://www.mql5.com/en/docs/constants/environment_state/marketinfoconstants)

| Mô phỏng BTC–ETH trên Exness | Lợi nhuận kép ròng/năm | Drawdown equity quan sát mỗi 4 giờ |
| --- | ---: | ---: |
| 2024–18/12/2026, Bid/Ask thực và swap điểm demo | **5,60%** | **22,91%** |
| Spread, swap và trượt giá tăng 50% | 4,94% | 23,18% |
| Chi phí tăng 50% và cửa sổ khớp lệnh chậm thêm 55 giây | 4,96% | 23,30% |
| Chỉ tính 2025–18/12/2026 | 0,30% | 22,88% |

Mô phỏng BTC–ETH tính bước lot, trượt giá, Bid/Ask của tick trong cửa sổ khớp và swap theo thông số demo ngày 20/12/2026. Swap lịch sử thực tế có thể khác. Sau khi bổ sung kho theo tháng vẫn có 30 cửa sổ H4 thiếu tick ở BTC và 19 ở ETH trong khoảng dữ liệu từ 08/2023 đến 12/2026, gồm thời gian khởi tạo. Đây là mô phỏng trên tick lấy mẫu. [Kho tick Exness](https://www.exness.com/tick-history/) · [Cách tính swap Exness](https://get.exness.help/hc/en-us/articles/360014709151-About-swap)

## Sàng lọc chiến lược

Bảng ghi cấu hình xếp cao nhất theo điểm chia giai đoạn và chi phí của từng họ. Có 248 lượt thử, gồm bốn cặp cấu hình carry trùng luật khi tắt bộ lọc xu hướng.

| Họ chiến lược | Số lượt | CAGR phát triển | Drawdown | CAGR khi tăng chi phí 50% |
| --- | ---: | ---: | ---: | ---: |
| Chỉ số mua nhịp giảm hoặc giao dịch quanh đầu tháng | 32 | 1,05% | 19,02% | -0,42% |
| Xoay vòng cổ phiếu Mỹ theo sức mạnh giá | 24 | -4,23% | 25,15% | -6,27% |
| Giao dịch nửa giờ cuối phiên Mỹ bằng tín hiệu đầu phiên | 24 | -2,95% | 15,72% | -4,43% |
| Xu hướng BTC, ETH và SOL khung 4 giờ | 56 | 27,64% | 22,47% | 22,87% |
| Dự báo crypto bằng hồi quy cuốn chiếu | 16 | 10,54% | 20,28% | 7,72% |
| Xu hướng kim loại, năng lượng, Forex và chỉ số | 72 | -3,41% | 27,37% | -8,56% |
| Carry ngoại hối với lãi suất chính sách | 24 | -0,84% | 56,99% | -3,06% |

Lượt cuối phiên dùng Bid/Ask thực của Exness. Lượt cổ phiếu và mua nhịp giảm trên chỉ số dùng giá thị trường làm proxy. Tập cổ phiếu lấy giao giữa danh sách Dow tháng 6/2018 và mã có kho Exness Standard hiện tại, nên có thiên lệch khả dụng. Lượt carry dùng tỷ giá H.10 và lãi suất BIS trễ hai ngày. Kiểm tra demo ghi swap bằng 0 hoặc âm ở các chiều dự kiến nhận lãi. [Nghiên cứu nửa giờ cuối phiên](https://www.sciencedirect.com/science/article/pii/S0304405X18301351) · [Danh sách Dow 06/2018](https://www.spglobal.com/spdji/en/documents/indexnews/announcements/20180619-728153/728153_gedjia62018.pdf) · [Tỷ giá H.10](https://www.federalreserve.gov/releases/h10/hist/) · [Lãi suất BIS](https://data.bis.org/topics/CBPOL)

## Tín hiệu vào lệnh của Yoogi gốc

Tôi lấy 440 tín hiệu từ báo cáo single-entry trước 2025. Trong đó 432 tín hiệu có tick gần giờ vào và đủ dữ liệu ATR. Tôi thử 48 cấu hình thoát theo thời gian hoặc ATR, theo chiều gốc và chiều đảo, trên các nhóm FT, CT và toàn bộ. Cấu hình tốt nhất theo chiều gốc trên toàn bộ tín hiệu đạt **-0.187 R/lệnh**. Cấu hình đứng đầu khi tính cả chiều đảo đạt -0.065 R/lệnh. R là khoảng cách rủi ro dùng để chuẩn hóa kết quả.

Các tín hiệu được chọn bởi lượt EA cũ. Một EA có luật thoát khác có thể nhận tập tín hiệu khác, nên số liệu này dùng để đánh giá đường giá của các lệnh đã quan sát. Bản Yoogi gốc được giữ làm đối chứng.

## Tái lập

Giải nén **Tai lap mo rong.zip** và chạy bằng Python 3.12 với NumPy 2.5.1, pandas 3.0.3. Gói có script, dữ liệu lấy mẫu và dữ liệu khóa cấu hình. Manifest liệt kê SHA‑256 của từng tệp.

- python CryptoTrend/crypto_trend.py CryptoTrend verify
- python CryptoTrend/replay_exness_majors.py CryptoTrend broker
- python IndexClose/index_close.py IndexClose screen
- python YoogiEntries/review_entry_paths.py YoogiEntries screen dùng báo cáo single-entry và tệp tick/M5 gốc trên ổ D.
