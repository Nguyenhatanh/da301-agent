---
name: diagnose_changes
description: Phân rã biến động doanh thu theo vùng, kênh, nhóm sản phẩm; tách hiệu ứng tỷ lệ và cơ cấu của tỷ lệ trả; kiểm tra hai giả thuyết; ma trận loại trừ; insight F-C-A-I.
---
# diagnose_changes

## Mục tiêu
Phân rã biến động doanh thu theo vùng, kênh, nhóm sản phẩm; tách hiệu ứng tỷ lệ và cơ cấu của tỷ lệ trả; kiểm tra hai giả thuyết; ma trận loại trừ; insight F-C-A-I.

## Input
analytic_table và kết quả calculate_kpis.

## Output
contribution_revenue.csv, contribution_return.csv, return_compare.csv, hypothesis_*.csv, elimination_matrix.csv, 3 insight, 2 hành động.

## Cách gọi
`diagnose_changes.run(data, kpi, out_dir)`; trong web là bước E.

## Mã thực thi
engine/diagnose_changes.py

## Điều kiện kiểm tra
- Tổng đóng góp của mỗi chiều bằng delta tổng; không cộng đóng góp giữa các chiều
- hiển thị số trả, mẫu số, tỷ lệ, chênh lệch điểm %
- nêu giả thuyết không được ủng hộ
- không kết luận giao chậm gây trả hàng từ tương quan

## Trường hợp dừng
- Tổng đóng góp một chiều lệch delta tổng: FAIL
