# Data Analytics Agent: DA301 Đề 03

Agent xử lý dữ liệu phân phối (Sữa Đồng Xanh) để trả lời: vùng, kênh và nhóm sản phẩm nào giải thích nhiều nhất cho biến động doanh thu ghi nhận và tỷ lệ giao dịch trả lại giữa Q3 và Q4/2025.

## Kiến trúc
7 bước, mỗi bước gọi một Skill và trả báo cáo chuẩn: trạng thái PASS/WARN/BLOCKED/FAIL, số dòng vào/ra, kiểm tra thực tế, tệp đầu ra, vấn đề tồn tại, điều kiện sang bước tiếp.

| Bước | Skill | Việc |
|---|---|---|
| A Hợp đồng dữ liệu | prepare_data | kiểm kê tệp, đọc tài liệu, lập hợp đồng dữ liệu, bảng ánh xạ yêu cầu đề |
| B Chuẩn bị dữ liệu | prepare_data | chuẩn hóa, cách ly, bản dư, đối soát theo raw_row_id |
| C Tích hợp dữ liệu | integrate_data | kiểm tra khóa, gộp events, nối, đối chiếu chỉ tiêu |
| D Khám phá dữ liệu | explore_data | thống kê, biểu đồ, tương quan, ngoại lai |
| E KPI và chẩn đoán | calculate_kpis, diagnose_changes | KPI, phân rã, giả thuyết, insight |
| F Kiểm thử | validate_publish | kiểm thử, replay 2 lần, đo thời gian, thiếu cột |
| G Công bố | validate_publish | báo cáo, gói kết quả; chỉ công bố khi F đạt |

Phép tính chạy bằng Python (pandas) ngay trên trình duyệt qua Pyodide; không dùng LLM để tính dữ liệu.

## Nguyên tắc
Không tự điền mã, ngày, giá thiếu. Không xóa ngoại lai vì giá trị lớn. Không tự giả định cách ghi nhận hàng trả lại, khóa, mẫu số KPI hay chính sách cập nhật: nếu tài liệu không nêu, Agent dừng ở BLOCKED và hỏi người dùng xác nhận. Khi chạy lỗi, kết quả hợp lệ trước đó được giữ nguyên (thư mục published).

## Dữ liệu đầu vào
Một tệp .zip hoặc nhiều tệp CSV: các tệp source*.csv, units, items, parties, targets, context, events; kèm DATA_DICTIONARY.md và schema_mapping.json nếu có. Nếu không có schema_mapping.json, Agent suy ra tên cột, định dạng ngày, đơn vị giá, đơn vị chiết khấu và nhãn trạng thái, rồi hiển thị ở bước A.

## Chạy trên máy
1. Cài Python 3.10+.
2. Chạy `CHAY_AGENT.bat` (Windows) hoặc `python serve.py`, mở http://localhost:8790.
3. Đăng nhập, vào Chạy Agent, chọn dữ liệu, bấm bắt đầu.

Dòng lệnh: `pip install -r docs/requirements.txt` rồi `python engine/pipeline.py <thư_mục_dữ_liệu> --out outputs` (thêm `--assume` để xác nhận quy tắc mặc định).

## Triển khai trực tuyến
Web tĩnh, triển khai bằng Vercel: `npx vercel login`, rồi `npx vercel --prod` trong thư mục dự án. `api/explain.js` (tùy chọn) cần biến môi trường ANTHROPIC_API_KEY.

## Giới hạn
- Đăng nhập chỉ là demo phía trình duyệt, không bảo vệ dữ liệu.
- Hợp đồng dữ liệu tìm quy tắc trong tài liệu bằng từ khóa; Agent không hiểu toàn bộ ngữ nghĩa tài liệu.
- Phân rã và so sánh nhóm chỉ mô tả nơi biến động xảy ra, không chứng minh nguyên nhân.

## Quy trình bắt buộc xác nhận từng bước
- Agent KHÔNG chạy hết một lượt. Sau mỗi bước (A đến F) Agent dừng; người dùng xem kết quả, tải đầu ra rồi bấm "Xác nhận và chạy bước tiếp".
- Đầu ra mỗi bước được lưu trong thư mục chạy và có gói .zip riêng (kèm `buoc_X_bao_cao.json`), tải về ngay trên giao diện; từng tệp cũng tải lẻ được.
- Bước G xuất báo cáo ở 3 dạng: Word (`report.docx`), PDF (`report.pdf`) và HTML (`report.html`), kèm gói .zip toàn bộ.
- Dòng lệnh: `python engine/pipeline.py <thư mục dữ liệu> --out outputs` cũng hỏi xác nhận sau mỗi bước (cờ `--yes` chỉ dùng khi kiểm thử).
