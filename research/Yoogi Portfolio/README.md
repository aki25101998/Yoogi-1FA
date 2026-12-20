# Yoogi Portfolio — bản nghiên cứu

Yoogi Portfolio là EA độc lập để kiểm định chiến lược phân bổ theo xu hướng. Bản Yoogi 1FA dùng làm đối chứng nằm ở thư mục gốc của dự án. Bản dựng nghiên cứu hỗ trợ Strategy Tester và tài khoản demo USD dạng hedging khi bật `InpEnableDemo`.

## Cấu hình đã khóa

| Symbol | Tỷ trọng mục tiêu khi có tín hiệu mua | Đường trung bình |
| --- | ---: | --- |
| XAUUSDm | 40% | SMA 200 ngày làm việc |
| US500m | 39% | SMA 200 ngày làm việc |
| USTECm | 21% | SMA 200 ngày làm việc |
| BTCUSDm | 20% | SMA 120 ngày lịch |

EA dùng ảnh chụp giá giữa Bid/Ask từ phiên trước để tính tín hiệu. EA rà soát danh mục từ 15:00 UTC, sau khoảng chờ khớp lệnh 15 giây. EA tham chiếu equity, làm tròn theo bước lot, ưu tiên giảm vị thế trước khi tăng vị thế và chỉ quản lý lệnh cùng magic number. Tổng tỷ trọng thiết kế tối đa 120% equity. Giới hạn giá trị danh nghĩa khi tăng vị thế là 130% equity. Mức kích hoạt đóng các vị thế của EA là drawdown equity 25%. Giá khớp sau kích hoạt còn phụ thuộc vào báo giá và giờ mở cửa của từng symbol.

## Chạy lại kiểm định

- `Yoogi Portfolio.mq5` và `Yoogi Portfolio.ex5` là mã nguồn và bản dựng của thử nghiệm.
- `Portfolio locked native.set` chứa cấu hình dành cho bốn symbol tùy chỉnh hậu tố `.YP1220` được nhập từ kho Exness. Dùng Strategy Tester với BTCUSD.YP1220, H1, Every tick based on real ticks, vốn 100.000 USD và đòn bẩy 1:100.
- Mỗi cửa sổ tín hiệu dùng tick nếu có. Khi Tester chỉ cung cấp nến M1 trước ngày bắt đầu, EA lấy Bid mở cửa và spread của nến M1 đầu tiên trong cùng cửa sổ để khởi tạo SMA. Khoảng thời gian giao dịch dùng tick theo báo cáo MT5.
- Báo cáo kết quả đi cùng bản dựng. Gói dữ liệu rút gọn nằm trong workspace, kho ZIP tick nguồn và bộ nhập MT5 nằm trong thư mục nghiên cứu riêng trên ổ D.
