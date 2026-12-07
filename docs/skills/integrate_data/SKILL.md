---
name: integrate_data
description: Kiểm tra khóa bảng phụ, gộp events về 1 dòng/record_id, nối đúng khóa và cấp, đối chiếu thực tế tháng x đơn vị với chỉ tiêu.
---
# integrate_data

## Mục tiêu
Kiểm tra khóa bảng phụ, gộp events về 1 dòng/record_id, nối đúng khóa và cấp, đối chiếu thực tế tháng x đơn vị với chỉ tiêu.

## Input
clean.csv (từ prepare_data) và 6 bảng tham chiếu.

## Output
key_checks.csv, integration_checks.csv, month_unit_vs_target.csv, analytic_table.csv.

## Cách gọi
`integrate_data.run(clean, tables, out_dir)`; trong web là bước C.

## Mã thực thi
engine/integrate_data.py

## Điều kiện kiểm tra
- Khóa bảng phụ duy nhất
- số dòng, record_id, doanh thu không đổi sau từng phép nối
- giữ mọi ô có chỉ tiêu, kể cả không có giao dịch
- chỉ tiêu trống không thành 0

## Trường hợp dừng
- Khóa bảng phụ trùng hoặc phép nối làm đổi số dòng/doanh thu: FAIL
- Thiếu giá niêm yết, giá vốn hoặc kênh mà giao dịch cũng không có: BLOCKED
