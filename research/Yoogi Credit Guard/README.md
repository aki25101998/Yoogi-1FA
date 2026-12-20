# Tái lập Yoogi Credit Guard

Chạy các lệnh từ thư mục giải nén chứa `cash_book.py` và `prices`. Môi trường đã xác minh là Python 3.12.10, pandas 3.0.3 và NumPy 2.5.1. `reference` chứa kết quả kỳ vọng. Thư mục `native` chứa bản EX5, lịch sử phiên, dấu vết đã xuất từ MT5 và log tóm tắt cần cho đối chiếu.

```powershell
python credit_guard.py select
python credit_guard.py verify
python managed_sleeve.py select
python managed_sleeve.py verify
python native/prepare_native.py
python native/verify_native.py --archived
```

Các lệnh `select` yêu cầu thư mục chưa có tệp khóa để bảo toàn thứ tự chọn cấu hình trước kiểm định. Hai tệp khóa mới và kết quả được tạo ở thư mục làm việc. `SHA256.json` cho biết mã băm của các tệp trong gói ban đầu. Bộ đối chiếu MT5 đọc các dấu vết trong `native`, kiểm tra SHA-256 của EX5 và `sessions.bin`, kiểm tra từng phiên rồi ghi `native/Native verification.json`. Các báo cáo HTML đặt cùng tệp ảnh tương ứng.

Muốn vẽ lại biểu đồ cần thêm Matplotlib. Bản đã xuất dùng Matplotlib 3.11.2. Chạy `python native/plot_native.py "Yoogi Credit Guard 2008-2026.png"`.

## Chạy lại MT5 trên máy dự án

`native/Invoke-CreditNative.ps1` dùng bốn mã nghiên cứu và tài khoản demo Exness đã cấu hình ở thư mục dữ liệu MT5 của máy dự án. Nó tắt quyền giao dịch thật, DLL và agent từ xa. Nếu máy dùng terminal hoặc thư mục dữ liệu khác, phải cập nhật đường dẫn và hồ sơ demo trong script. Tệp EX5 của EA từ chối khởi tạo bên ngoài Strategy Tester và trên mã ngoài nhóm nghiên cứu.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File native/Invoke-CreditNative.ps1 -Stage Import
powershell -NoProfile -ExecutionPolicy Bypass -File native/Invoke-CreditNative.ps1 -Stage Holdout -Run MyHoldout
powershell -NoProfile -ExecutionPolicy Bypass -File native/Invoke-CreditNative.ps1 -Stage Stress -Run MyStress
powershell -NoProfile -ExecutionPolicy Bypass -File native/Invoke-CreditNative.ps1 -Stage History -Run MyHistory
powershell -NoProfile -ExecutionPolicy Bypass -File native/Invoke-CreditNative.ps1 -Stage Combined -Run MyCombined
```

Mỗi mã được nhập từ dữ liệu giá ETF ngày với hai ảnh chụp bid/ask mô phỏng và nhịp đồng bộ. Không có lịch sử tick thật trong bộ dữ liệu này. Lợi nhuận sau chi phí nghiên cứu nằm trong sổ tiền mặt của EA và tệp `Credit-*.csv`. Báo cáo gốc MT5 chứng minh lệnh Tester và tự nó chưa bao gồm phí cùng phân phối được ghi ngoài sổ MT5. Lệnh đưa `-Run` mới để tránh ghi đè đầu ra có sẵn.
