"""Giải nghĩa tên cột (tiếng Việt) để hiện khi rê chuột vào tiêu đề và ô của bảng."""
COLS = {
    "record_id": "Mã giao dịch", "raw_row_id": "Mã dòng thô: tệp nguồn#số dòng, dùng để truy vết", "source_file": "Tệp nguồn của dòng", "source_row": "Số dòng trong tệp nguồn (dòng 1 là tiêu đề)",
    "date": "Ngày giao dịch", "month": "Tháng (YYYY-MM)", "quarter": "Quý (ví dụ 2025Q4)", "quy": "Quý", "party_id": "Mã đại lý", "unit_id": "Mã chi nhánh/đơn vị", "item_id": "Mã sản phẩm",
    "quantity": "Số lượng", "unit_price_vnd": "Đơn giá bán (VND)", "unit_cost_vnd": "Giá vốn đơn vị (VND)", "list_price_vnd": "Giá niêm yết (VND)", "discount_rate": "Tỷ lệ chiết khấu (0 đến 1)",
    "lead_days": "Số ngày giao hàng", "lead_group": "Nhóm thời gian giao", "status": "Trạng thái giao dịch (COMPLETED hoàn tất, RETURNED trả lại, CANCELLED hủy)", "trang_thai": "Trạng thái",
    "category": "Nhóm sản phẩm", "channel": "Kênh bán", "segment": "Phân khúc đại lý", "region": "Vùng", "vung": "Vùng", "avg_temp_c": "Nhiệt độ trung bình (°C)", "holiday_flag": "Cờ ngày lễ",
    "competitor_promo_index": "Chỉ số khuyến mãi của đối thủ", "event_count": "Số sự kiện gắn với giao dịch", "event_score_mean": "Điểm sự kiện trung bình", "revenue": "Doanh thu thuần = SL × đơn giá × (1 − chiết khấu)",
    "cogs": "Giá vốn hàng bán", "gross_profit": "Lợi nhuận gộp = doanh thu − giá vốn", "gp": "Lợi nhuận gộp", "rev": "Doanh thu", "doanh_thu": "Doanh thu thuần (VND)", "doanh_thu_hoan_tat": "Doanh thu giao dịch hoàn tất (VND)",
    "loi_nhuan_gop": "Lợi nhuận gộp (VND)", "bien_ln_gop_pct": "Biên lợi nhuận gộp (%) = lợi nhuận gộp / doanh thu", "bien_ln_pct": "Biên lợi nhuận gộp (%)", "bien_pct": "Biên (%)", "ck_pct": "Chiết khấu (%)",
    "chiet_khau_tb_pct": "Chiết khấu trung bình (%)", "gia_tri_gd_binh_quan": "Giá trị giao dịch bình quân (VND)", "hoan_thanh_chi_tieu_pct": "Hoàn thành chỉ tiêu (%) = thực tế / chỉ tiêu", "hoan_thanh_pct": "Hoàn thành chỉ tiêu (%)",
    "ty_le_tra_lai_pct": "Tỷ lệ trả lại (%) = trả lại / (hoàn tất + trả lại)", "ty_le_tra_pct": "Tỷ lệ trả lại (%)", "ty_le_pct": "Tỷ lệ (%)", "ty_le_q3_pct": "Tỷ lệ trả lại quý trước (%)", "ty_le_q4_pct": "Tỷ lệ trả lại quý so sánh (%)",
    "ty_le_truoc_pct": "Tỷ lệ trước (%)", "so_gd_hoan_tat": "Số giao dịch hoàn tất", "so_gd_tra_lai": "Số giao dịch trả lại", "so_tra": "Số giao dịch trả lại", "mau": "Mẫu số (hoàn tất + trả lại)", "mau_q3": "Mẫu số quý trước", "mau_q4": "Mẫu số quý so sánh",
    "mau_so": "Mẫu số của KPI", "mau_so_Q3": "Mẫu số quý Q3", "mau_so_Q4": "Mẫu số quý Q4", "tu_so": "Tử số của KPI", "tu_so_Q3": "Tử số quý Q3", "tu_so_Q4": "Tử số quý Q4", "gia_tri_Q3": "Giá trị KPI quý Q3", "gia_tri_Q4": "Giá trị KPI quý Q4",
    "chi_tieu": "Chỉ tiêu doanh thu (VND)", "target": "Chỉ tiêu doanh thu (VND)", "actual": "Doanh thu thực tế (VND)", "n_hoan_tat": "Số giao dịch hoàn tất trong ô", "co_giao_dich": "Có giao dịch hoàn tất hay không", "doanh_thu_o_co_chi_tieu": "Doanh thu của các ô có chỉ tiêu",
    "bien_dong": "Biến động giữa hai quý (VND)", "bien_dong_pct": "Biến động (%)", "dong_gop_pct_tong": "Phần trăm đóng góp vào biến động tổng", "dong_gop_diem": "Đóng góp vào thay đổi tỷ lệ trả lại (điểm %)", "hieu_ung_ty_le_diem": "Hiệu ứng do tỷ lệ riêng của nhóm (điểm %)",
    "hieu_ung_co_cau_diem": "Hiệu ứng do thay đổi cơ cấu mẫu (điểm %)", "nhom": "Nhóm so sánh", "chieu": "Chiều phân tích", "2025Q3": "Giá trị quý 3/2025", "2025Q4": "Giá trị quý 4/2025", "chi_so": "Chỉ số trong cây động lực KPI",
    "kpi": "Tên KPI", "cong_thuc": "Công thức", "don_vi": "Đơn vị", "cap_du_lieu": "Cấp dữ liệu", "bo_loc": "Bộ lọc áp dụng", "xu_ly_mau_so_0": "Cách xử lý khi mẫu số bằng 0", "khop": "Kết quả tính chính khớp tính độc lập", "tinh_chinh": "Giá trị tính bằng pandas",
    "tinh_doc_lap": "Giá trị tính độc lập bằng vòng lặp Python", "n": "Số quan sát", "mean": "Trung bình", "median": "Trung vị", "min": "Nhỏ nhất", "max": "Lớn nhất", "p25": "Phân vị 25%", "p75": "Phân vị 75%", "iqr": "Khoảng tứ phân vị (P75 − P25)",
    "std_mau_ddof1": "Độ lệch chuẩn mẫu (ddof=1)", "skewness": "Độ lệch (skewness)", "median_dai_ly": "Số lượng trung vị của đại lý", "ket_luan": "Kết luận", "dtype": "Kiểu dữ liệu", "cot": "Tên cột", "kieu": "Kiểu", "khuyet_pct": "Tỷ lệ thiếu (%)",
    "khuyet_truoc": "Số ô thiếu trước xử lý", "khuyet_sau": "Số ô thiếu sau xử lý", "ty_le_truoc_pct": "Tỷ lệ thiếu trước xử lý (%)", "gia_tri_khac_nhau_sau": "Số giá trị khác nhau sau xử lý", "dau_vao": "Số dòng thô đầu vào", "sach": "Số dòng sạch", "cach_ly": "Số dòng bị cách ly",
    "ban_du": "Số dòng bản dư (trùng hoàn toàn)", "reason": "Lý do", "ly_do": "Lý do", "bang": "Tên bảng", "khoa": "Khóa", "so_dong": "Số dòng", "khoa_trung": "Số khóa trùng", "ket_qua": "Kết quả", "phep_noi": "Phép nối", "dong_truoc": "Số dòng trước phép nối",
    "dong_sau": "Số dòng sau phép nối", "record_id_truoc": "Số record_id trước", "record_id_sau": "Số record_id sau", "doanh_thu_truoc": "Doanh thu trước phép nối", "doanh_thu_sau": "Doanh thu sau phép nối", "dong_khong_khop_khoa": "Số dòng không khớp khóa",
    "gia_thuyet": "Giả thuyết", "test": "Tên bài kiểm thử", "dau_vao_test": "Dữ liệu đầu vào của kiểm thử", "thuc_te": "Kết quả thực tế", "ky_vong": "Kết quả kỳ vọng", "ket_luan_test": "Kết luận", "giay": "Thời gian chạy (giây)", "lan": "Lần chạy",
    "yeu_cau_de": "Yêu cầu của đề", "buoc_xu_ly": "Bước xử lý", "san_pham_dau_ra": "Sản phẩm đầu ra", "phep_kiem_tra": "Phép kiểm tra", "ma": "Mã quy tắc", "quy_tac": "Nội dung quy tắc", "loai": "Loại quy tắc", "nguon": "Nguồn trong tài liệu",
    "thoi_gian": "Thời điểm", "buoc": "Bước", "hanh_dong": "Hành động", "ghi_chu": "Ghi chú", "nguoi_dung": "Người dùng", "run_id": "Mã lần chạy", "tep": "Tên tệp", "kich_thuoc_byte": "Dung lượng (byte)", "so_cot": "Số cột",
    "doi_tuong": "Đối tượng thực hiện", "tin_cay": "Độ tin cậy", "dieu_kien": "Điều kiện",
}


def tip(col):
    return COLS.get(col, "")
