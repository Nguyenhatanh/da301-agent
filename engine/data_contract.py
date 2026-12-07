"""Skill prepare_data, bước hợp đồng dữ liệu: kiểm kê tệp, đọc tài liệu quy tắc, lập contract có tham chiếu nguồn,
liệt kê điểm chưa xác định và bảng ánh xạ yêu cầu đề -> bước -> sản phẩm -> phép kiểm tra."""
import json, re
from pathlib import Path
import pandas as pd
import prepare_data as sp

# (mã, quy tắc Agent áp dụng, cốt lõi?, mẫu nhận dạng trong tài liệu)
RULES = [
    ("R1", "Một dòng giao dịch là một lần giao một sản phẩm, không phải toàn bộ hóa đơn", False, r"giao 1 sản phẩm|một lần giao|mức dòng"),
    ("R2", "Khóa giao dịch là record_id; bản dư = trùng khóa và trùng toàn bộ giá trị; trùng khóa khác giá trị thì cách ly", True, r"bản dư|trùng record_id|trùng khóa"),
    ("R3", "Hàng trả lại được ghi nhận bằng trạng thái RETURNED", True, r"số RETURNED|RETURNED\s*/|RETURNED\s*\("),
    ("R4", "Mẫu số tỷ lệ trả lại = COMPLETED + RETURNED, loại CANCELLED", True, r"COMPLETED\s*\+\s*RETURNED|loại CANCELLED"),
    ("R5", "Giá trị lớn nhưng hợp lệ được giữ lại và gắn cờ ngoại lai, không xóa", False, r"ngoại lai|GIỮ LẠI"),
    ("R6", "Chính sách cập nhật khi nạp lô: khóa đã có và giống hệt là bản dư, khác giá trị là cách ly, không ghi đè", True, r"ghi đè|chính sách cập nhật|cập nhật bản ghi|khóa đã có"),
    ("R7", "Quý được xác định theo trường ngày giao dịch (date)", False, r"\bdate\b|ngày"),
    ("R8", "targets ở cấp tháng x đơn vị; ô thiếu chỉ tiêu không bị đổi thành 0", False, r"targets|chỉ tiêu"),
    ("R9", "events có nhiều dòng cho một giao dịch; gộp về 1 dòng/record_id trước khi nối", False, r"events|nhiều sự kiện|event_score"),
    ("R10", "Nhóm thời gian giao: 1-2, 3-4, 5-6, >=7 ngày", False, r"1-2|nhóm thời gian giao"),
    ("R11", "KPI chung chỉ tính giao dịch COMPLETED; mẫu số bằng 0 trả N/A", False, r"KPI|mẫu số bằng 0"),
]

REQ_MAP = [
    ("Hợp đồng dữ liệu, mọi quy tắc có nguồn", "A Hợp đồng dữ liệu", "data_contract.json, requirement_map.csv", "Mỗi quy tắc có tham chiếu tài liệu hoặc bị đánh dấu chưa xác định"),
    ("Tổng dòng giao dịch thô theo đề (48.480)", "B Chuẩn bị dữ liệu", "quality_report.csv", "Tổng dòng thô so với số trong đề"),
    ("clean.csv, quarantine.csv, duplicates.csv có tệp, dòng, lý do", "B Chuẩn bị dữ liệu", "clean.csv, quarantine.csv, duplicates.csv", "Mọi dòng cách ly và bản dư có source_file, source_row, reason"),
    ("Thô = sạch + cách ly + bản dư, mỗi raw_row_id đúng một nhóm", "B Chuẩn bị dữ liệu", "quality_report.csv", "Đối soát theo tập raw_row_id"),
    ("Không tự điền mã, ngày, giá; giữ ngoại lai hợp lệ", "B Chuẩn bị dữ liệu", "quarantine_reasons.csv", "Dòng thiếu bị cách ly, ngoại lai còn trong clean"),
    ("Khóa bảng phụ duy nhất; events 1 dòng/record_id; nối không nhân dòng", "C Tích hợp dữ liệu", "key_checks.csv, integration_checks.csv", "Số dòng, record_id, doanh thu trước/sau từng phép nối"),
    ("Thực tế tháng x đơn vị so với targets, không bỏ ô", "C Tích hợp dữ liệu", "month_unit_vs_target.csv", "Ô có chỉ tiêu không giao dịch vẫn còn; chỉ tiêu trống không thành 0"),
    ("Thống kê n, mean, median, std, min, max, P25, P75", "D Khám phá dữ liệu", "eda_revenue_stats.csv", "Công bố quy ước std (ddof=1)"),
    ("Ít nhất 4 biểu đồ", "D Khám phá dữ liệu", "01..04_*.png", "Đếm tệp biểu đồ"),
    ("lead_days và event_score_mean: Pearson/Spearman", "D Khám phá dữ liệu", "eda_revenue_stats.csv, báo cáo", "Số cặp, lý do chọn, hệ số, giới hạn"),
    ("Truy vết ít nhất 2 ngoại lai; 2 giả thuyết", "D Khám phá dữ liệu", "outliers_top10.csv, hypothesis_verdicts.csv", "Có source_file, source_row; kết luận ủng hộ/không ủng hộ"),
    ("5 KPI chung và KPI riêng với công thức, tử số, mẫu số", "E KPI và chẩn đoán", "kpi_definitions.csv", "Tính độc lập khớp tính chính"),
    ("Phân rã doanh thu theo vùng, kênh, nhóm sản phẩm", "E KPI và chẩn đoán", "contribution_revenue.csv", "Tổng đóng góp mỗi chiều bằng delta tổng"),
    ("Tỷ lệ trả theo nhóm sản phẩm và thời gian giao", "E KPI và chẩn đoán", "return_compare.csv, contribution_return.csv", "Hiển thị số trả, mẫu số, tỷ lệ, chênh lệch điểm %"),
    ("Tối thiểu 8 nhóm test, kiểm tra độc lập 3 KPI, replay 2 lần, lỗi đã sửa, thời gian 2 lần chạy, thiếu cột", "F Kiểm thử", "test_report.csv, replay_log.csv, timing.csv, BUG_LOG.md", "Chạy thật trên dữ liệu vừa nạp"),
    ("Báo cáo 3 insight, 2 hành động; hướng dẫn, skills, nhật ký, bảng phân công", "G Công bố", "report.html, summary.json, run_log.csv, docs/", "Chỉ công bố khi kiểm tra bắt buộc đạt"),
]


def inventory(data_dir):
    rows = []
    for f in sorted(Path(data_dir).iterdir()):
        if not f.is_file():
            continue
        r = {"tep": f.name, "loai": f.suffix.lower().lstrip(".") or "-", "kich_thuoc_byte": f.stat().st_size, "so_dong": None, "so_cot": None}
        if f.suffix.lower() == ".csv":
            try:
                df = sp.read_csv(f)
                r["so_dong"], r["so_cot"] = len(df), df.shape[1]
            except sp.GateError:
                pass
        rows.append(r)
    return rows


def read_docs(data_dir):
    docs = {}
    for f in Path(data_dir).glob("*.md"):
        if "dictionary" in sp._norm(f.stem) or "data_dict" in sp._norm(f.stem):
            docs[f.name] = f.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    return docs


def find_rule(docs, pattern):
    for name, lines in docs.items():
        for i, line in enumerate(lines, 1):
            if re.search(pattern, line, re.I):
                return f"{name} dòng {i}"
    return None


def build(data_dir, mapping, tables, confirmed=False, docs=None):
    docs = read_docs(data_dir) if docs is None else docs
    schema_json = (Path(data_dir) / "schema_mapping.json").exists()
    rules = []
    for code, text, core, pat in RULES:
        src = find_rule(docs, pat)
        rules.append({"ma": code, "quy_tac": text, "loai": "cốt lõi" if core else "phụ", "nguon": src or "CHƯA có trong tài liệu",
                      "trang_thai": "Có tài liệu" if src else ("Người dùng xác nhận" if confirmed else "Chưa xác định")})
    for f in sp.source_files(data_dir):
        r = mapping[f.stem]
        src = "schema_mapping.json" if schema_json and f.stem in json.loads((Path(data_dir) / "schema_mapping.json").read_text(encoding="utf-8")) else "Agent suy ra từ tiêu đề và giá trị cột"
        rules.append({"ma": f"M:{f.stem}", "quy_tac": f"Chuẩn hóa {f.name}: ngày {r['date_format']}, hệ số giá x{r['price_multiplier']}, chiết khấu chia {r['discount_divisor']}, "
                      f"đổi tên {len(r['rename'])} cột, đổi {len(r['status_map'])} nhãn trạng thái", "loai": "phụ", "nguon": src,
                      "trang_thai": "Có tài liệu" if src == "schema_mapping.json" else "Agent suy ra, cần kiểm tra"})
    undefined = [r for r in rules if r["trang_thai"] == "Chưa xác định"]
    core_missing = [r for r in undefined if r["loai"] == "cốt lõi"]
    expected = None
    for lines in docs.values():
        for line in lines:
            m = re.search(r"(?:tổng|total)[^\d]{0,40}(\d{1,3}(?:[.,]\d{3})+)\s*dòng", line, re.I)
            if m:
                expected = int(re.sub(r"[.,]", "", m.group(1)))
    contract = {"tai_lieu": list(docs) or [], "schema_mapping_json": schema_json, "quy_tac": rules,
                "diem_chua_xac_dinh": [r["ma"] + ": " + r["quy_tac"] for r in undefined], "quy_tac_cot_loi_thieu": [r["ma"] for r in core_missing],
                "tong_dong_ky_vong": expected, "bang_tham_chieu": {k: list(v.columns) for k, v in tables.items()},
                "khoa": {"giao_dich": "record_id", "units": "unit_id", "items": "item_id", "parties": "party_id",
                         "targets": "month+unit_id", "context": "month+region", "events": "event_id (nhiều dòng/record_id)"},
                "trang_thai_hop_le": sp.STATUSES, "cot_chuan": sp.CANON}
    return contract


def write(contract, out_dir):
    out = Path(out_dir)
    (out / "data_contract.json").write_text(json.dumps(contract, ensure_ascii=False, indent=1), encoding="utf-8")
    pd.DataFrame(REQ_MAP, columns=["yeu_cau_de", "buoc_xu_ly", "san_pham_dau_ra", "phep_kiem_tra"]).to_csv(out / "requirement_map.csv", index=False, encoding="utf-8-sig")
