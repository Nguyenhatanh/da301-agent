---
name: explore_data
description: EDA 4 giai đoạn: cấu trúc, đơn biến, đa biến, giả thuyết.
---
# explore_data

## Mục tiêu
EDA 4 giai đoạn: cấu trúc, đơn biến, đa biến, giả thuyết.

## Input
analytic_table (từ integrate_data).

## Output
eda_revenue_stats.csv, eda_structure.csv, eda_segment.csv, outliers_top10.csv, 4 biểu đồ PNG.

## Cách gọi
`explore_data.run(data, out_dir)`; trong web là bước D.

## Mã thực thi
engine/explore_data.py

## Điều kiện kiểm tra
- n, mean, median, std (mẫu, ddof=1), min, max, P25, P75 trên COMPLETED
- ít nhất 4 biểu đồ
- Pearson và Spearman cho lead_days với event_score_mean, nêu số cặp và giới hạn
- truy vết ít nhất 2 ngoại lai
- không xóa ngoại lai

## Trường hợp dừng
- Dưới 30 giao dịch COMPLETED: FAIL
