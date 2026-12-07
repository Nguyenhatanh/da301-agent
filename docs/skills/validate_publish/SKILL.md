---
name: validate_publish
description: Kiểm thử, nạp lại lô hai lần, đo thời gian, thử thiếu cột; chỉ công bố kết quả mới khi kiểm tra bắt buộc đạt.
---
# validate_publish

## Mục tiêu
Kiểm thử, nạp lại lô hai lần, đo thời gian, thử thiếu cột; chỉ công bố kết quả mới khi kiểm tra bắt buộc đạt.

## Input
Dữ liệu gốc, thư mục kết quả của run hiện tại.

## Output
test_report.csv, replay_log.csv, timing.csv, BUG_LOG.md, report.html, summary.json, run_log.csv, gói .zip.

## Cách gọi
`validate_publish.run_validation(...)` (bước F) và `Run.step_G()` (bước G).

## Mã thực thi
engine/validate_publish.py, engine/pipeline.py, engine/report.py

## Điều kiện kiểm tra
- Tối thiểu 8 nhóm test (hiện 16)
- kiểm tra độc lập từ 3 KPI trở lên
- replay hai lần: lần hai thêm 0, KPI không đổi
- một lỗi đã sửa có bằng chứng trước/sau
- hai lần chạy cùng dữ liệu cho kết quả giống nhau
- thiếu cột: dừng và giữ nguyên kết quả cũ
- dữ liệu gốc không đổi (SHA-256)

## Trường hợp dừng
- Bất kỳ test nào không đạt: FAIL, bước G không công bố, bản đã công bố trước đó được giữ nguyên
