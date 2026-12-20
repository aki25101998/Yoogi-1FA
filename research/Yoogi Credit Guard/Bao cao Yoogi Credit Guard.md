# Yoogi Credit Guard v1.002

**Bản EA MT5 đã biên dịch và xác minh khớp với mô phỏng độc lập.** Từ 2020 đến 18/12/2026, lợi nhuận kép ròng mô phỏng đạt **15,15%/năm** và drawdown bất lợi trong ngày **24,47%**. Khi tăng chi phí, lợi nhuận còn **14,67%/năm** và drawdown bất lợi tăng lên **25,18%**, vượt ngưỡng nghiên cứu 25%. Kết quả dài hạn 2008–2026 là **12,02%/năm**. Vì vậy mức 15–20%/năm chưa được xác nhận là kết quả có thể duy trì.

## Kết quả MT5 sau phí mô phỏng

| Lượt kiểm định | CAGR | Drawdown theo giá đóng cửa | Drawdown bất lợi trong ngày | Equity cuối kỳ |
| --- | ---: | ---: | ---: | ---: |
| 2020–18/12/2026, cấu hình khóa | 15,15% | 24,11% | 24,47% | 266.973,97 USD |
| Cùng kỳ, tăng chi phí | 14,67% | 24,82% | 25,18% | 259.383,82 USD |
| 2008–2019, giai đoạn dùng để phát triển | 10,16% | 21,27% | 21,71% | 319.461,50 USD |
| 2008–18/12/2026, một lượt chạy liên tục | 12,02% | 24,27% | 24,63% | 860.250,65 USD |

Mỗi lượt khởi tạo ở 100.000 USD và tính phí, phần khấu trừ mô hình trên phân phối tiền mặt cùng tiền bán chờ thanh toán. Trong 2020–2022, CAGR của cấu hình khóa là **7,48%** và năm 2022 lỗ **19,53%**. Trong 2023–2026, CAGR là **21,03%**. Trong 167 cửa sổ 5 năm trượt theo tháng từ chuỗi equity 2008–2026, 43 cửa sổ đạt 15%/năm. Trung vị là **11,86%**, thấp nhất **4,93%**. Các cửa sổ chồng lấn nên số lượng này chỉ mô tả độ nhạy theo ngày bắt đầu. Biểu đồ `Yoogi Credit Guard 2008-2026.png` trình bày đường equity và CAGR 5 năm.

## Luật giao dịch đã khóa

Tỷ trọng mục tiêu lúc bình thường là **28% SPY, 42% QQQ, 30% GLD**. Khi cả hai tín hiệu tín dụng cùng suy yếu và SPY dưới đường trung bình 63 phiên, EA giảm tỷ trọng cổ phiếu còn 35% mức bình thường, giữ 30% vàng và đưa phần tiền dư vào SHV. Tín hiệu tín dụng dùng tổng lợi nhuận lịch sử của HYG và LQD tương đối với danh mục trái phiếu Kho bạc mô phỏng từ SHY và IEF. EA xem xét cân đối vào phiên đầu tuần dựa trên dữ liệu đã đóng của phiên liền trước. Không có DCA, bán khống hoặc vay tiền để mua. Ví dụ ngày phòng thủ, tỷ trọng mục tiêu là 9,8% SPY, 14,7% QQQ, 30% GLD và 45,5% SHV. [Mô tả quỹ HYG](https://www.ishares.com/us/products/239565/ishares-iboxx-usd-high-yield-corporate-bond-etf) · [Mô tả quỹ LQD](https://www.ishares.com/us/products/239566/LQD) · [Nghiên cứu về rủi ro tín dụng và lợi nhuận cổ phiếu](https://www.sciencedirect.com/science/article/pii/S0378426621002478)

Tôi chọn cấu hình trong 96 lượt thử chỉ dùng 2008–2019. Đối chứng giữ cùng SPY, QQQ và GLD với tỷ trọng mục tiêu cố định và xem xét cân đối mỗi tuần, đạt 15,86%/năm và drawdown bất lợi 26,21%. Trên 2008–2019, drawdown bất lợi của đối chứng là 39,12%, so với 21,71% của cấu hình có bộ lọc tín dụng. Cải thiện rõ nhất là mức sụt giảm nhỏ hơn, còn tốc độ sinh lời toàn chu kỳ vẫn dưới mục tiêu. Giai đoạn 2020–2026 được tách khi chọn quy tắc này. Các nghiên cứu trước của dự án đã sử dụng một phần cùng giai đoạn, nên vẫn thiếu dữ liệu tiến tới để xác nhận kết quả.

## Kiểm định managed futures

Thử 36 cấu hình trong 2014–2019. Bản khóa phân bổ 10% vào FMF và WTMF và dùng một phần ETF 2× để duy trì độ nhạy cổ phiếu mục tiêu. Trên 2020–2026, bản này đạt **15,50%/năm** với drawdown bất lợi **25,91%**. Đối chứng cùng kiểu phân bổ cổ phiếu và vàng không có phần managed futures đạt **15,86%/năm**, drawdown bất lợi **26,21%**. Khi áp dụng cùng quy tắc sang DBMF và KMLM từ 2021, CAGR là **13,44%**, drawdown bất lợi **23,08%**. WTMF thay đổi chính sách đầu tư vào tháng 6/2021, còn bộ sản phẩm chuyển giao có lịch sử giao dịch ngắn hơn. Kết quả cho thấy phần managed futures làm giảm drawdown nhẹ hoặc vừa tùy nhóm quỹ và chưa tăng lợi nhuận ngoài mẫu. [FMF](https://www.ftportfolios.com/etf/FMF) · [Thay đổi chiến lược WTMF](https://www.wisdomtree.com/us/insights/blog/wisdomtree-managed-futures-strategy-fund-a-new-perspective) · [DBMF](https://www.imgp.com/us/fund/us53700t8273-imgp-dbi-managed-futures-strategy-etf/) · [KMLM](https://kraneshares.com/krane-funds-advisors-and-mount-lucas-team-up-to-provide-a-price-based-managed-futures-index-for-etf-investors/)

## Phạm vi xác minh MT5

- `YoogiCreditGuard.ex5` và bộ nhập giá `YoogiCreditImport.ex5` biên dịch bằng MetaEditor với **0 lỗi, 0 cảnh báo**. SHA-256 của EA và dữ liệu truyền vào Tester được lưu trong `native/Native verification.json`.
- Năm lượt MT5 đóng hết vị thế vào phiên cuối. Lượt ngoài mẫu chính có **1.751 phiên**, **160 lệnh kế toán danh mục** và **221 giao dịch MT5**. Một lệnh giảm tỷ trọng có thể đóng nhiều ticket mua, nên hai số đếm khác nhau. Tín hiệu từng phiên, equity, tiền đã thanh toán và tiền chờ thanh toán đã được dò lại với mã Python. Sai số giá trị lớn nhất trong năm lượt thấp hơn **0,005 USD**.
- Nguồn gốc giá là dữ liệu ngày của ETF niêm yết. Bộ nhập tạo hai ảnh chụp bid/ask theo giá mở và giá đóng mỗi phiên, cộng spread giả định 5 điểm cơ bản mỗi chiều. Tester dùng chế độ đọc tick riêng của các mã nghiên cứu, với thời điểm nội bộ 12:00 và 18:00 để xếp thứ tự sự kiện. Các thời điểm này không đại diện giờ giao dịch thật. Giá thấp trong ngày được dùng riêng để đánh dấu drawdown bất lợi, có thể bao gồm các mức thấp không xảy ra đồng thời. [Mã tự tạo trong MT5](https://www.mql5.com/en/book/advanced/custom_symbols) · [Lịch phiên và đấu giá NYSE](https://www.nyse.com/trade/trading-information)
- EA tự tính tín hiệu và gửi lệnh trong Tester. Nó ghi phí, thu nhập phân phối và tiền chờ thanh toán vào sổ mô phỏng riêng. Cột equity trong tệp `Credit-*.csv` đã chứa các khoản này. Equity và lợi nhuận trong báo cáo HTML gốc MT5 chưa có các bút toán đó. Môi trường kỹ thuật của Tester dùng ký quỹ, còn sổ của EA kiểm tra từng lệnh mua theo tiền đã thanh toán và khối lượng cổ phiếu nguyên. Kịch bản tăng chi phí nhân đôi phí khớp và hoa hồng, tăng chi phí ở phiên mở cửa có gap lớn và tăng khấu trừ trên phân phối từ 15% lên 30%. Chưa có thuế cá nhân, khớp thực tế theo lệnh đấu giá, dữ liệu bid/ask thực hoặc xác nhận tài khoản của người dùng có thể giao dịch các mã ETF bằng tiền mặt trên MT5. [Điều kiện Invest.MT5 theo nơi cư trú](https://admiralmarkets.com/faq/products-faq) · [Phí tham chiếu ETF](https://admiralmarkets.com/start-trading/commissions-calculations) · [Thanh toán T+1](https://www.sec.gov/newsroom/press-releases/2024-62)

## Tái lập

Giải nén gói nghiên cứu vào một thư mục riêng. Gói lưu đầu vào, quy tắc khóa, mã, bản EX5, năm báo cáo MT5 kèm ảnh, log tóm tắt và tệp đối chiếu SHA-256. Python dùng khi kiểm định là 3.12.10 với NumPy 2.5.1 và pandas 3.0.3.

```powershell
python credit_guard.py select
python credit_guard.py verify
python managed_sleeve.py select
python managed_sleeve.py verify
python native/verify_native.py --archived
```

Các cấu hình khóa và kết quả tham chiếu nằm trong `reference`. Dấu vết MT5 dùng để đối chiếu nằm trong `native`. `README.md` trong gói ghi cách tái lập từ thư mục sạch và cách chạy MT5 với tài khoản demo đã cấu hình trên máy. EA chỉ khởi chạy trong Strategy Tester trên các mã nghiên cứu. Yoogi 1FA gốc được giữ làm đối chứng. Không có giao dịch thật.

Đã giải nén bản giao, chạy lại hai nghiên cứu, dựng lại dữ liệu phiên và đối chiếu năm lượt MT5. Mười một tệp đầu ra trùng SHA-256.
