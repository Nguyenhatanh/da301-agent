# Nhật ký lỗi đã sửa

## T03: UFuncTypeError khi lô chỉ có dòng lỗi
- Phát hiện khi chạy bộ test lần đầu: 12/13 test đạt.
- Nguyên nhân: không còn dòng hợp lệ nên bảng bản dư rỗng; Series.map trả kiểu float64, phép cộng với chuỗi gây lỗi.
- Sửa: ép .astype(str) trong prepare_data.split.
- Sau sửa: 13/13 test đạt. Bằng chứng trước/sau của từng lần chạy được ghi ở bước F (bản BUG_LOG.md trong kết quả).

## Nhận chiết khấu theo % hay tỷ lệ bị sai khi có giá trị ngoại lai
- Phát hiện khi kiểm thử dữ liệu có dòng chiết khấu không hợp lệ: Agent suy ra sai đơn vị vì dựa vào giá trị lớn nhất.
- Sửa: dùng phân vị 90% thay vì giá trị lớn nhất trong prepare_data.infer_rules.
