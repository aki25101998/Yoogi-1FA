# Kiểm định phiên London, đầu tháng và ETF đa tài sản

**Ba hướng thử mới chưa đáp ứng đồng thời mục tiêu CAGR ròng 15–20% và ngưỡng drawdown nghiên cứu 25%.** Phương án ETF mua bằng tiền mặt đối chứng của lượt mới đạt **12,31%/năm** với drawdown **18,52%** theo giá đóng cửa. Danh mục có đòn bẩy nội tại đạt **12,61%/năm**, còn drawdown tăng lên **29,75%**. Khi tăng chi phí giả định, phương án đòn bẩy còn **11,46%/năm** so với **11,70%/năm** bên đối chứng.

| Phương án | Giai đoạn ngoài mẫu | CAGR ròng | Drawdown quan sát theo giá đóng cửa hoặc giá thoát lệnh | CAGR khi tăng chi phí |
| --- | --- | ---: | ---: | ---: |
| US500 và Nasdaq sau phiên Mỹ giảm, giao dịch quanh giờ mở London | 2024–18/12/2026 | 0,05% | 2,74% | −0,37% |
| SPY trong ba phiên Mỹ đầu tháng | 2020–18/12/2026 | 3,78% | 14,12% | 2,44% |
| ETF phân bổ đòn bẩy nội tại giữa cổ phiếu và vàng | 2020–18/12/2026 | 12,61% | 29,75% | 11,46% |
| ETF đối chứng cùng quy tắc, chỉ dùng quỹ không đòn bẩy | 2020–18/12/2026 | **12,31%** | **18,52%** | **11,70%** |

Ở cặp ETF đa tài sản, dùng giá thấp trong ngày để đánh dấu mức sụt giảm bất lợi cho kết quả **30,09%** với đòn bẩy và **18,89%** ở đối chứng. So sánh với đỉnh đóng cửa trước đó bằng giá thấp từng tài sản, các mức thấp có thể đến ở các thời điểm khác nhau. Kịch bản tăng chi phí là 50% với CFD, gấp đôi phí khớp/hoa hồng và khấu trừ 30% trên phân phối với ETF. Khấu trừ cơ sở của mô phỏng ETF là 15%. Vốn khởi đầu giả định 100.000 USD, chưa tính thuế cá nhân hoặc chuyển đổi ngoại tệ.

## Phiên London

Thử 180 cấu hình qua hai cửa sổ phát triển 2020–2021 và 2022–2023. Bản khóa giao dịch từ 07:55 đến 08:25 theo giờ London vào ngày có cả phiên Anh và Mỹ. Nó mua US500 và Nasdaq khi mức thay đổi từ mở đến đóng phiên Mỹ trước đó trung bình thấp hơn −0,5%. Tỷ trọng 58/42 và tổng giá trị vị thế mục tiêu bằng vốn. Báo giá và cực trị dùng dữ liệu Exness, với lịch và chuyển đổi DST riêng cho Anh và Mỹ. Kết quả ngoài mẫu có 276 lượt vào và thoát khớp theo mô hình, với **2.479,18 USD** chi phí khớp, **100.156,50 USD** cuối kỳ và không phải dùng điểm thoát dự phòng. Lượt 2024 là **−2,34%/năm**, lượt 2025–2026 là **1,30%/năm**. Nếu bỏ bộ lọc phiên Mỹ giảm thì toàn kỳ chỉ đạt **−2,22%/năm**. Mô hình khớp từ báo giá có trượt giá giả định, chưa mô phỏng hàng đợi khớp lệnh. Vị thế kết thúc trước giờ swap theo lịch Exness. [Nghiên cứu gốc New York Fed](https://www.newyorkfed.org/research/staff_reports/sr917) · [Dữ liệu tick Exness](https://www.exness.com/tick-history/) · [Giờ swap Exness](https://get.exness.help/hc/en-us/articles/360014709151-About-swap)

## ETF quanh đầu tháng

Thử 18 cấu hình SPY hoặc QQQ trong các cửa sổ quanh đầu tháng, tách giữ qua đêm, chỉ giữ trong phiên và giữ liên tục. Giai đoạn chọn 2004–2011 và 2012–2019. Bản khóa mua SPY tại giá đóng cửa của phiên liền trước ba phiên đầu tháng và bán ở giá đóng cửa phiên thứ ba, với spread/trượt giá giả định 5 điểm cơ bản mỗi chiều và hoa hồng 0,02 USD/cổ phiếu, tối thiểu 1 USD/lệnh. Các biến thể ngắn dùng tiền đã thanh toán để giới hạn khả năng xoay vốn. Trên 2020–2022, bản khóa đạt **7,80%/năm**. Từ 2023 đến 18/12/2026, kết quả còn **0,95%/năm**. Đối chứng cùng thời lượng dời sang giữa tháng đạt **1,10%/năm** trên toàn giai đoạn kiểm định. Giá mở và đóng cửa công bố được dùng làm giá tham chiếu, nên điều kiện khớp tại sàn và quyền đặt lệnh đấu giá phải kiểm tra riêng. [Nghiên cứu gốc về phiên chuyển tháng](https://business.purdue.edu/faculty/mcconnell/publications/Equity-Returns-at-the-Turn-of-the-Month.pdf) · [Nghiên cứu về suy giảm hiệu ứng](https://www.sciencedirect.com/science/article/pii/S1544612324014909) · [Phiên đấu giá NYSE](https://beta.nyse.com/trade/auctions)

## ETF đa tài sản

Thử 48 cấu hình trên 2010–2014 và 2015–2019. Bản khóa dùng 30% SPY, 45% QQQ và 25% GLD làm tỷ trọng cơ sở khi từng mã trên trung bình 200 phiên. Cho phép chuyển tối đa 75% mỗi phần sang SSO, QLD hoặc UGL tương ứng. Phần đòn bẩy được giảm khi ước lượng biến động từ 63 phiên vượt 18%/năm. Đây là ngưỡng dự báo phân bổ, không phải giới hạn drawdown. Phần ngoài xu hướng vào IEF khi IEF đủ điều kiện, rồi vào SHV. Tỷ trọng quỹ đòn bẩy thực tế bình quân 30,17%, đạt đỉnh 76,61% do biến động giữa các lần cân đối. Giá ETF đã gồm hiệu ứng tái lập đòn bẩy hằng ngày và chi phí nội tại. Các lần chia tách được đối chiếu với danh sách của nhà phát hành. Mô phỏng tính số cổ phiếu nguyên, spread/trượt giá từ 5 đến 12 điểm cơ bản mỗi chiều theo mã, hoa hồng và chờ tiền bán thanh toán theo thời kỳ. Chưa có xác minh tài khoản hỗ trợ đủ các mã, điều kiện thuế và khả năng đặt lệnh tại giá mở cửa lịch sử cho người dùng. [SSO](https://www.proshares.com/our-etfs/leveraged-and-inverse/sso) · [QLD](https://www.proshares.com/our-etfs/leveraged-and-inverse/qld) · [UGL](https://www.proshares.com/our-etfs/leveraged-and-inverse/ugl) · [Dữ liệu chia tách](https://www.proshares.com/resources/data-downloads) · [Quy định thanh toán T+1](https://www.sec.gov/newsroom/press-releases/2024-62)

Trong 2020–2022, bản đòn bẩy đạt **3,94%/năm**, đối chứng **7,79%/năm**. Trong 2023–2026, hai phương án đạt **19,25%** và **15,71%/năm**. Tính cả 2010–2026, kết quả tương ứng **11,62%** và **9,58%/năm**. Giai đoạn 2020–2026 được giữ riêng trong từng lượt chọn của nghiên cứu này. Các nghiên cứu EA trước đó đã dùng một phần cùng dữ liệu. Chưa có giai đoạn tiến tới trên dữ liệu mới phát sinh.

## Tái lập và đối chứng MT5

Giải nén ZIP, cài thư viện theo `requirements.txt` vào `session_tests/calendar_deps`, rồi chạy `select` và `verify` cho `month_end.py` và `london_drift.py` trong `session_tests`, cùng `diversified_etf.py` trong `etf_tests`. Dữ liệu giá đã được đóng gói. `sample_london.py` ghi cách trích từ các kho tick Exness lớn đang lưu trên máy. Kết quả tham chiếu và cấu hình khóa nằm trong các thư mục `reference`. `SHA256.json` có mã băm để đối chiếu từng tệp. Python dùng khi xác minh là 3.12.10, NumPy 2.5.1 và pandas 3.0.3.

Yoogi 1FA gốc vẫn là đối chứng. Yoogi Portfolio v1.002 đã biên dịch và backtest MT5 với tick thực, đạt **6,33%/năm** và **18,95% drawdown equity** trong lượt 2025–2026. Ba nghiên cứu mới là mô phỏng dữ liệu lịch sử và chưa đạt điều kiện chuyển sang kiểm định EA trong MT5. Toàn bộ công việc thuộc phạm vi nghiên cứu và backtest.

Đã giải nén và chạy lại ba lượt chọn cấu hình cùng ba lượt kiểm định. Mười hai tệp kết quả khớp SHA-256 với gói tái lập.
