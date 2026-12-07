---
name: calculate_kpis
description: Tính 5 KPI chung và KPI riêng (tỷ lệ giao dịch trả lại) cho Q3, Q4/2025, so sánh QoQ, YoY và theo vùng; Driver Tree.
---
# calculate_kpis

## Mục tiêu
Tính 5 KPI chung và KPI riêng (tỷ lệ giao dịch trả lại) cho Q3, Q4/2025, so sánh QoQ, YoY và theo vùng; Driver Tree.

## Input
analytic_table, ô tháng x đơn vị đối chiếu chỉ tiêu.

## Output
kpi_definitions.csv, kpi_by_quarter.csv, kpi_independent_check.csv, kpi_driver_tree.csv, kpi_benchmark_region.csv.

## Cách gọi
`calculate_kpis.run(data, cells, tables, out_dir)`; trong web là bước E.

## Mã thực thi
engine/calculate_kpis.py

## Điều kiện kiểm tra
- Mỗi KPI có công thức, đơn vị, cấp dữ liệu, bộ lọc, tử số, mẫu số, xử lý mẫu số 0
- tính độc lập bằng vòng lặp thuần Python khớp tính chính
- mẫu số 0 trả N/A, không trả 0

## Trường hợp dừng
- Không có giao dịch COMPLETED trong Q3 hoặc Q4: FAIL
- KPI chính và độc lập lệch nhau: FAIL
