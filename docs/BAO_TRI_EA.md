# Bảo trì Yoogi 1FA

## Quy tắc chiến lược cần giữ

- Mỗi rổ có tối đa 3 vị thế. Nếu giá tiếp tục đi ngược thêm một bước DCA khi rổ đã đủ 3 vị thế, EA cắt rổ và ghi lỗ vào nợ của cặp tiền.
- Sau rổ thua, khi có tín hiệu vào lệnh mới, Recovery tiếp tục từ số thứ tự DCA đã lưu. Ví dụ, nếu chuỗi thua kết thúc ở DCA 3 thì cơ hội tiếp theo bắt đầu ở DCA 4. Giữ hệ số 1,3, bước làm tròn lot và quy tắc hoàn trả nợ hiện hành. Khi trả hết nợ, chuỗi kế tiếp bắt đầu lại ở DCA 1.
- `InpRiskPercent` là tham số tính lot cơ sở. Giá trị `0` chặn mở vị thế mới, bao gồm DCA cho rổ đang mở. Các điều kiện đóng rổ hiện hành vẫn áp dụng.

## Các lỗi đã sửa

| Trường hợp | Hành vi cần kiểm tra khi sửa tiếp |
| --- | --- |
| Lot tính ra bằng `0` | Thoát nhánh mở DCA trước khi áp dụng bước tăng lot tối thiểu. Kiểm tra `MAX_DCA` vẫn chạy trước bước này. |
| Broker báo giá thay đổi hoặc thiếu báo giá | `TRADE_RETCODE_PRICE_CHANGED` và `TRADE_RETCODE_PRICE_OFF` không tự kích hoạt đóng khẩn cấp. Giữ xử lý `TRADE_RETCODE_NO_MONEY` và điều kiện free margin đã cạn. Thời gian chờ 2 giây áp dụng cả sau yêu cầu DCA bị từ chối. |
| Yêu cầu mở lệnh hoặc chốt một phần được trả về nhưng chưa có deal | Với market order đồng bộ, chỉ cập nhật bộ đếm DCA và trạng thái chốt một phần khi server trả `DONE` hoặc `DONE_PARTIAL` kèm deal và khối lượng đã khớp. Nhật ký dùng khối lượng đã khớp. |

## Hạng mục cần kiểm chứng riêng

- Đối soát yêu cầu khớp trễ hoặc timeout, xử lý đóng rổ dở dang và phục hồi trạng thái sau khi MT5 khởi động lại.
- Quyết toán nợ bằng lịch sử deal có commission, swap và fee. Kiểm tra trường hợp FT đã trừ nợ khi chốt một phần, sau đó Runner đóng hòa vốn hoặc lỗ.
- Hạn dùng và phân loại tín hiệu DXY của Counter-Trend. Đo số lệnh và drawdown trên cùng dữ liệu khi thay đổi bộ lọc này.
- Lọc vị thế theo magic và kiểm tra chế độ tài khoản. Cần kiểm thử với tài khoản hedging có cả lệnh tay trên cùng symbol và xác định hành vi trên tài khoản netting.
- Trần lot hoặc margin ở cấp danh mục, mức dừng khẩn cấp phía broker và thay đổi ngưỡng vào lệnh đều cần backtest riêng. So sánh với cùng bộ input và cùng dữ liệu tick.
