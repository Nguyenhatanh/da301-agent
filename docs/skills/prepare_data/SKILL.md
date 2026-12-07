---
name: prepare_data
description: Đọc toàn bộ nguồn giao dịch, lập hợp đồng dữ liệu, chuẩn hóa, tách sạch / cách ly / bản dư, đối soát theo raw_row_id.
---
# prepare_data

## Mục tiêu
Đọc toàn bộ nguồn giao dịch, lập hợp đồng dữ liệu, chuẩn hóa, tách sạch / cách ly / bản dư, đối soát theo raw_row_id.

## Input
Thư mục dữ liệu: các tệp source*.csv, 6 bảng tham chiếu (units, items, parties, targets, context, events), DATA_DICTIONARY.md và schema_mapping.json (tùy chọn).

## Output
data_contract.json, requirement_map.csv, inventory.csv, clean.csv, quarantine.csv, duplicates.csv, quality_report.csv, quarantine_reasons.csv.

## Cách gọi
`data_contract.build(...)` rồi `prepare_data.prepare(data_dir, mapping, tables, out_dir)`; trong web là bước A và B.

## Mã thực thi
engine/data_contract.py, engine/prepare_data.py

## Điều kiện kiểm tra
- Mọi quy tắc có tham chiếu tài liệu hoặc bị đánh dấu chưa xác định
- raw_row_id duy nhất; mỗi mã thuộc đúng một nhóm
- thô = sạch + cách ly + bản dư
- mọi dòng cách ly/bản dư có source_file, source_row, reason
- không tự điền mã, ngày, giá; ngoại lai hợp lệ được giữ

## Trường hợp dừng
- Thiếu quy tắc cốt lõi (khóa, ghi nhận trả lại, mẫu số, chính sách cập nhật) mà người dùng chưa xác nhận: BLOCKED
- Thiếu cột bắt buộc, không nhận ra cột: BLOCKED
- Đối soát lệch: FAIL
