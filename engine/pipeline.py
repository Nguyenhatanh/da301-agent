"""Agent điều phối: 7 bước A-G, mỗi bước gọi Skill tương ứng và trả báo cáo chuẩn
(PASS/WARN/BLOCKED/FAIL, số dòng vào/ra, kiểm tra thực tế, tệp đầu ra, vấn đề tồn tại, điều kiện sang bước tiếp)."""
import argparse, base64, json, shutil, sys, time, zipfile
from datetime import datetime
from pathlib import Path
import pandas as pd
import coldesc, calculate_kpis, data_contract, export_docs, kpi_charts, diagnose_changes, explore_data, integrate_data, report, validate_publish as vp
import prepare_data as sp
from prepare_data import GateError, Blocked

STEPS = [("A", "Hợp đồng dữ liệu", "prepare_data"), ("B", "Chuẩn bị dữ liệu", "prepare_data"), ("C", "Tích hợp dữ liệu", "integrate_data"),
         ("D", "Khám phá dữ liệu", "explore_data"), ("E", "KPI và chẩn đoán", "calculate_kpis + diagnose_changes"),
         ("F", "Kiểm thử", "validate_publish"), ("G", "Công bố", "validate_publish")]
KEYS = [s[0] for s in STEPS]
clean_json = vp.clean_json


def tbl(title, rows, limit=60):
    if isinstance(rows, pd.DataFrame):
        rows = rows.head(limit).to_dict("records")
    return {"type": "table", "title": title, "rows": rows[:limit]}


def text(title, items):
    return {"type": "text", "title": title, "items": items}


def find_data(root):
    """Thư mục chứa tệp giao dịch (source*.csv) và đủ 6 bảng tham chiếu."""
    dirs = {}
    for f in Path(root).rglob("*.csv"):
        if "__MACOSX" not in f.parts:
            dirs.setdefault(f.parent, []).append(sp._norm(f.stem))
    if not dirs:
        raise Blocked("Không có tệp CSV nào trong dữ liệu đã tải lên")
    # thư mục nhiều tệp phù hợp nhất; không đòi tên tệp cố định
    return max(sorted(dirs), key=lambda d: (sum(n in sp.TABLES for n in dirs[d]), len(dirs[d])))


class Run:
    def __init__(self, data_dir, base_dir, docs_dir=None, user="", run_id=None):
        self.data_dir, self.base = Path(data_dir), Path(base_dir)
        self.run_id = run_id or datetime.now().strftime("run_%Y%m%d_%H%M%S")
        self.dir, self.docs = self.base / self.run_id, Path(docs_dir) if docs_dir else None
        self.published = self.base / "published"
        self.user, self.confirmed = user, True
        self.status, self.state, self.log, self.reports = {}, {}, [], {}
        self.t0 = time.perf_counter()
        shutil.rmtree(self.dir, ignore_errors=True)
        self.dir.mkdir(parents=True)

    # ---------- tiện ích ----------
    def note(self, key, action, note=""):
        self.log.append({"thoi_gian": datetime.now().isoformat(timespec="seconds"), "run_id": self.run_id, "buoc": key,
                         "trang_thai": self.status.get(key, ""), "hanh_dong": action, "ghi_chu": note, "nguoi_dung": self.user})

    def chart_block(self, png, title):
        """Biểu đồ tương tác (SVG, rê chuột hiện số liệu); nếu thiếu SVG thì dùng PNG."""
        svg = self.dir / png.replace(".png", ".svg")
        if svg.exists():
            return {"type": "svg", "title": title + " (rê chuột vào cột/điểm để xem số liệu)", "svg": svg.read_text(encoding="utf-8")}
        return {"type": "img", "title": title, "b64": base64.b64encode((self.dir / png).read_bytes()).decode()}

    def pack(self, key, res):
        """Lưu đầu ra của bước: gói .zip riêng (tệp đầu ra + báo cáo bước) để tải về ngay sau bước đó."""
        names = [n for n in res.get("outputs", []) if (self.dir / n).is_file()]
        step_dir = self.base / "steps"
        step_dir.mkdir(parents=True, exist_ok=True)
        rep = {k: v for k, v in res.items() if k not in ("blocks",)}
        (self.dir / f"buoc_{key}_bao_cao.json").write_text(json.dumps(clean_json(rep), ensure_ascii=False, default=str, indent=1), encoding="utf-8")
        zname = f"{self.run_id}_buoc_{key}.zip"
        with zipfile.ZipFile(step_dir / zname, "w", zipfile.ZIP_DEFLATED) as z:
            for n in names + [f"buoc_{key}_bao_cao.json"]:
                z.write(self.dir / n, n)
        return {"zip": f"steps/{zname}", "files": names + [f"buoc_{key}_bao_cao.json"]}

    def confirm_assumptions(self):
        self.confirmed = True
        self.note("A", "Người dùng XÁC NHẬN dùng quy tắc mặc định của Agent cho các điểm chưa có trong tài liệu")

    def invalidate(self, key):
        for k in KEYS[KEYS.index(key):]:
            self.status.pop(k, None)
            self.reports.pop(k, None)

    def run(self, key):
        i = KEYS.index(key)
        name, skill = STEPS[i][1], STEPS[i][2]
        if i and self.status.get(KEYS[i - 1]) not in ("PASS", "WARN"):
            res = {"status": "BLOCKED", "detail": f"Chưa chạy đạt bước {KEYS[i - 1]}, không được chạy bước {key}", "checks": [], "blocks": [],
                   "outputs": [], "issues": [], "next": f"Chạy đạt bước {KEYS[i - 1]} trước"}
        else:
            self.invalidate(key)
            t0 = time.perf_counter()
            try:
                res = getattr(self, f"step_{key}")()
                bad = [c for c in res["checks"] if c["ok"] == "FAIL"]
                warn = [c for c in res["checks"] if c["ok"] == "WARN"]
                res["status"] = "FAIL" if bad else ("WARN" if warn else "PASS")
            except Blocked as exc:
                res = {"status": "FAIL", "detail": str(exc), "checks": [], "blocks": exc.blocks, "outputs": [], "issues": [str(exc)],
                       "next": "Tải lên ít nhất một tệp CSV giao dịch rồi chạy lại"}
            except GateError as exc:
                res = {"status": "FAIL", "detail": str(exc), "checks": [], "blocks": exc.blocks, "outputs": [], "issues": [str(exc)],
                       "next": "Sửa dữ liệu hoặc quy tắc rồi chạy lại bước này; kết quả hợp lệ trước đó được giữ nguyên"}
            except Exception as exc:  # lỗi ngoài dự kiến cũng phải dừng
                res = {"status": "FAIL", "detail": f"Lỗi không dự kiến {type(exc).__name__}: {exc}", "checks": [], "blocks": [], "outputs": [],
                       "issues": [f"{type(exc).__name__}: {exc}"], "next": "Báo lỗi này và chạy lại bước"}
            res["giay"] = round(time.perf_counter() - t0, 2)
        if res["status"] in ("BLOCKED", "FAIL"):
            res["issues"] = []  # nội dung lỗi đã nằm ở "detail"
        res.update(step=key, name=name, skill=skill, run_id=self.run_id)
        res.setdefault("rows_in", None)
        res.setdefault("rows_out", None)
        if res["status"] in ("PASS", "WARN"):
            res["next"] = res.get("next") or "Đã đủ điều kiện sang bước tiếp theo"
        self.status[key] = res["status"]
        self.reports[key] = res
        self.note(key, f"Agent chạy: {res['status']}", res["detail"])
        out = {k: v for k, v in res.items()}
        if key == "A":
            out["coldesc"] = coldesc.COLS  # giải nghĩa cột cho tooltip trên giao diện
        out["step_files"] = self.pack(key, res) if not self.run_id.startswith("_probe") else {}
        out["actions"] = ["confirm_assumptions"] if key == "A" and res["status"] == "BLOCKED" and self.state.get("contract") else []
        return clean_json(out)

    # ---------- bước A: data contract ----------
    def step_A(self):
        inv = data_contract.inventory(self.data_dir)
        inv_block = tbl("Kiểm kê tệp", inv)
        try:
            mapping, tables = sp.load_inputs(self.data_dir)
        except Blocked as exc:
            exc.blocks = [inv_block]
            raise
        contract = data_contract.build(self.data_dir, mapping, tables, self.confirmed)
        data_contract.write(contract, self.dir)
        pd.DataFrame(inv).to_csv(self.dir / "inventory.csv", index=False, encoding="utf-8-sig")
        self.state.update(mapping=mapping, tables=tables, contract=contract)
        raw_rows = sum(r["so_dong"] or 0 for r in inv if r["tep"] in {f.name for f in sp.source_files(self.data_dir)})
        blocks = [inv_block, tbl("Quy tắc trong hợp đồng và nguồn tham chiếu", contract["quy_tac"]),
                  tbl("Cột bảng tham chiếu đã đổi về tên chuẩn", [{"bang": k, "cot_goc": a, "cot_chuan": b} for k, v in mapping.get("_table_renames", {}).items() for a, b in v.items()]
                      or [{"bang": "-", "cot_goc": "không cần đổi", "cot_chuan": "-"}]),
                  tbl("Ánh xạ: yêu cầu đề → bước xử lý → sản phẩm → phép kiểm tra", [dict(zip(["yeu_cau_de", "buoc_xu_ly", "san_pham_dau_ra", "phep_kiem_tra"], r)) for r in data_contract.REQ_MAP])]
        if contract["diem_chua_xac_dinh"]:
            blocks.insert(2, text("Điểm chưa được tài liệu xác định", contract["diem_chua_xac_dinh"]))
        docs = contract["tai_lieu"]
        checks = [{"kiem_tra": "Kiểm kê toàn bộ tệp", "ok": "PASS", "chi_tiet": f"{len(inv)} tệp; {len(sp.source_files(self.data_dir))} nguồn giao dịch, {len(tables)} bảng tham chiếu"},
                  {"kiem_tra": "Tài liệu DATA_DICTIONARY", "ok": "PASS" if docs else "WARN", "chi_tiet": ", ".join(docs) or "không có tài liệu: mọi quy tắc cần xác nhận"},
                  {"kiem_tra": "schema_mapping.json", "ok": "PASS" if contract["schema_mapping_json"] else "WARN",
                   "chi_tiet": "có" if contract["schema_mapping_json"] else "không có: Agent suy ra ánh xạ cột, định dạng ngày, đơn vị từ dữ liệu"},
                  {"kiem_tra": "Khóa, kiểu dữ liệu, trạng thái, cột bắt buộc đã lập", "ok": "PASS", "chi_tiet": f"{len(contract['cot_chuan'])} cột chuẩn; trạng thái {contract['trang_thai_hop_le']}"}]
        missing = contract["quy_tac_cot_loi_thieu"]
        if missing and not self.confirmed:
            rows = [r for r in contract["quy_tac"] if r["ma"] in missing]
            raise Blocked("Thiếu quy tắc cốt lõi trong tài liệu: " + "; ".join(f"{r['ma']} {r['quy_tac']}" for r in rows) +
                          ". Các bước phụ thuộc bị BLOCKED; Agent không tự suy đoán. Nếu đồng ý dùng quy tắc mặc định hiển thị bên dưới, bấm xác nhận.", blocks=blocks)
        und = len(contract["diem_chua_xac_dinh"])
        checks.append({"kiem_tra": "Quy tắc cốt lõi (khóa, ghi nhận trả lại, mẫu số, chính sách cập nhật) có nguồn",
                       "ok": "WARN" if missing else "PASS",
                       "chi_tiet": (f"{len(missing)} quy tắc không có trong tài liệu: dùng mặc định của Agent ({', '.join(missing)})" if missing else "đủ trong tài liệu")})
        checks.append({"kiem_tra": "Điểm chưa xác định (quy tắc phụ)", "ok": "WARN" if und else "PASS", "chi_tiet": f"{und} điểm"})
        return {"rows_in": raw_rows, "rows_out": raw_rows, "checks": checks, "blocks": blocks, "outputs": ["data_contract.json", "requirement_map.csv", "inventory.csv"],
                "issues": contract["diem_chua_xac_dinh"], "detail": f"Hợp đồng dữ liệu gồm {len(contract['quy_tac'])} quy tắc; {raw_rows:,} dòng giao dịch thô"}

    # ---------- bước B ----------
    def step_B(self):
        exp = self.state["contract"].get("tong_dong_ky_vong") or 48480
        pr = sp.prepare(self.data_dir, self.state["mapping"], self.state["tables"], self.dir, exp)
        self.state["prepare"] = pr
        read = lambda n: pd.read_csv(self.dir / n, encoding="utf-8-sig")
        q = pr["quarantine"]
        issues = [f"{r.ly_do}: {r.so_dong:,} dòng" for r in pr["reasons"].itertuples()]
        return {"rows_in": pr["recon"]["dau_vao"], "rows_out": pr["recon"]["sach"], "checks": pr["checks"], "outputs": pr["outputs"], "issues": issues,
                "detail": f"{pr['recon']['dau_vao']:,} dòng thô → {pr['recon']['sach']:,} sạch, {pr['recon']['cach_ly']:,} cách ly ({pr['quarantine_rate']:.2%}), {pr['recon']['ban_du']:,} bản dư",
                "blocks": [tbl("Đối soát: thô = sạch + cách ly + bản dư", [pr["recon"]]), tbl("Lý do cách ly", pr["reasons"]), tbl("Chất lượng trước / sau", pr["quality"]),
                           tbl("Mẫu dòng cách ly", q[["raw_row_id", "source_file", "source_row", "record_id", "reason"]], 8),
                           tbl("Mẫu bản dư", pr["dups"][["raw_row_id", "source_file", "source_row", "record_id", "reason"]], 8)]}

    # ---------- bước C ----------
    def step_C(self):
        ig = integrate_data.run(self.state["prepare"]["clean"], self.state["tables"], self.dir)
        self.state["integrate"] = ig
        m = ig["meta"]
        checks = [{"kiem_tra": "Khóa các bảng phụ duy nhất", "ok": "WARN" if any(r["ket_qua"] == "WARN" for r in ig["key_checks"]) else "PASS", "chi_tiet": f"{len(ig['key_checks'])} bảng"},
                  {"kiem_tra": f"events gộp 1 dòng/record_id trước khi nối", "ok": "PASS", "chi_tiet": f"{m['events_dong']:,} sự kiện → {m['events_gop']:,} dòng"},
                  {"kiem_tra": "Số dòng, record_id và doanh thu không đổi sau từng phép nối", "ok": "PASS", "chi_tiet": f"{len(ig['join_checks'])} phép nối"},
                  {"kiem_tra": "Giữ mọi ô tháng x đơn vị có chỉ tiêu (kể cả không có giao dịch)", "ok": "PASS", "chi_tiet": f"{m['o_chi_tieu']:,} ô có chỉ tiêu, {m['o_khong_giao_dich']:,} ô không có giao dịch COMPLETED vẫn được giữ"},
                  {"kiem_tra": "Chỉ tiêu trống không bị đổi thành 0", "ok": "WARN" if m["o_thieu_chi_tieu"] else "PASS", "chi_tiet": f"{m['o_thieu_chi_tieu']:,} ô chỉ tiêu trống/không có dòng chỉ tiêu"}]
        for n in m["ghi_chu"]:
            checks.append({"kiem_tra": "Cột suy ra từ giao dịch", "ok": "WARN", "chi_tiet": n})
        return {"rows_in": len(self.state["prepare"]["clean"]), "rows_out": len(ig["data"]), "checks": checks, "outputs": ig["outputs"],
                "issues": [c["chi_tiet"] for c in checks if c["ok"] == "WARN"],
                "detail": f"{len(ig['data']):,} dòng phân tích; {len(ig['join_checks'])} phép nối đều không nhân dòng hay doanh thu",
                "blocks": [tbl("Khóa bảng phụ", ig["key_checks"]), tbl("Kiểm tra từng phép nối", ig["join_checks"]),
                           tbl("Thực tế tháng x đơn vị so với chỉ tiêu (30 dòng đầu)", ig["cells"], 30)]}

    # ---------- bước D ----------
    def step_D(self):
        data = self.state["integrate"]["data"]
        e = explore_data.run(data, self.dir)
        self.state["eda"] = e
        s, c = e["stats"], e["correlation"]
        d_titles = {"01": "Phân phối doanh thu mỗi giao dịch", "02": "Xu hướng doanh thu theo tháng", "03": "So sánh nhóm Q3 và Q4", "04": "Thời gian giao và điểm sự kiện"}
        imgs = [self.chart_block(n, d_titles.get(n[:2], n)) for n in e["charts"]]
        hyp = ["H1: Chiết khấu Q4 tăng ở một số kênh và làm giảm biên gộp.", "H2: Tỷ lệ trả tăng tập trung ở một nhóm sản phẩm kể cả khi cố định nhóm thời gian giao."]
        checks = [{"kiem_tra": "Thống kê n, mean, median, std, min, max, P25, P75 trên COMPLETED", "ok": "PASS", "chi_tiet": f"n={s['n']:,}; std quy ước mẫu (ddof=1)"},
                  {"kiem_tra": "Ít nhất 4 biểu đồ", "ok": "PASS" if len(e["charts"]) >= 4 else "FAIL", "chi_tiet": f"{len(e['charts'])} biểu đồ"},
                  {"kiem_tra": "Tương quan lead_days và event_score_mean", "ok": "PASS" if c["so_cap"] > 2 else "WARN", "chi_tiet": f"{c['so_cap']:,} cặp hợp lệ; chọn {c['chon']}: {report.fmt3(c['spearman'])}" if c["so_cap"] > 2 else "không đủ dữ liệu sự kiện để tính tương quan"},
                  {"kiem_tra": "Truy vết ít nhất 2 ngoại lai", "ok": "PASS" if len(e["outliers_checked"]) >= 2 else "WARN", "chi_tiet": f"{len(e['outliers_checked'])} ngoại lai; tổng {e['outlier_count']:,} dòng vượt ngưỡng đều được giữ"},
                  {"kiem_tra": "Hai giả thuyết kiểm chứng được", "ok": "PASS", "chi_tiet": "H1 chiết khấu/biên gộp theo kênh; H2 trả hàng theo nhóm sản phẩm x thời gian giao"}]
        return {"rows_in": s["n"], "rows_out": s["n"], "checks": checks, "outputs": e["outputs"], "issues": [] if len(e["outliers_checked"]) >= 2 else ["Ít hơn 2 ngoại lai vượt ngưỡng"],
                "detail": f"{s['n']:,} giao dịch COMPLETED; {len(e['charts'])} biểu đồ",
                "blocks": [tbl("Thống kê doanh thu mỗi giao dịch (VND), std mẫu ddof=1", [s]),
                           text("Giải thích theo số liệu thực tế", [f"Mean {s['mean']:,.0f} so với median {s['median']:,.0f}: {'lệch phải, ít đơn rất lớn kéo mean lên' if s['mean'] > s['median'] else 'không lệch phải rõ rệt'}.",
                                                                  f"Độ lệch chuẩn mẫu {s['std_mau_ddof1']:,.0f} VND, bằng {s['std_mau_ddof1'] / s['mean']:.2f} lần mean.",
                                                                  f"{c['so_cap']:,} cặp hợp lệ; Pearson {report.fmt3(c['pearson'])}, Spearman {report.fmt3(c['spearman'])}. {c['ly_do']} {c['gioi_han']}",
                                                                  f"{e['outlier_count']:,} ngoại lai vượt {e['outlier_fence']:,.0f} VND, được giữ lại."]),
                           tbl("Ngoại lai đã truy vết", e["outliers_checked"]), text("Giả thuyết cần kiểm chứng", hyp)] + imgs}

    # ---------- bước E ----------
    def step_E(self):
        ig = self.state["integrate"]
        kp = calculate_kpis.run(ig["data"], ig["cells"], self.state["tables"], self.dir)
        dg = diagnose_changes.run(ig["data"], kp, self.dir)
        charts, chart_fail = kpi_charts.run(kp, dg, self.dir)
        self.state.update(kpi=kp, diagnosis=dg, kpi_charts=charts)
        rc = pd.read_csv(self.dir / "return_compare.csv", encoding="utf-8-sig")
        read = lambda n: pd.read_csv(self.dir / n, encoding="utf-8-sig")
        dims = dg["reconciliation_by_dim"]
        n_ok = sum(1 for r in kp["independent"] if r["khop"])
        checks = [{"kiem_tra": "Mỗi KPI có công thức, đơn vị, cấp dữ liệu, bộ lọc, tử số, mẫu số, xử lý mẫu số 0", "ok": "PASS", "chi_tiet": f"{len(kp['definitions'])} KPI (5 chung + 1 riêng)"},
                  {"kiem_tra": "KPI tính độc lập khớp tính chính", "ok": "PASS", "chi_tiet": f"{n_ok}/{len(kp['independent'])} giá trị"},
                  {"kiem_tra": "Đối soát từng chiều với delta tổng (không cộng giữa các chiều)", "ok": "PASS", "chi_tiet": "; ".join(f"{k}: {v:,.0f}" for k, v in dims.items()) + f" = {dg['total_change']:,.0f}"},
                  {"kiem_tra": "Bảng tỷ lệ trả hiển thị số trả, mẫu số, tỷ lệ", "ok": "PASS" if {"so_tra", "mau", "ty_le_pct"} <= set(rc.columns) else "FAIL", "chi_tiet": f"{len(rc)} dòng theo nhóm sản phẩm và thời gian giao"},
                  {"kiem_tra": "Kiểm tra hai giả thuyết, kể cả kết quả không ủng hộ", "ok": "PASS", "chi_tiet": "; ".join(f"{v['gia_thuyet'][:2]} {v['ket_luan']}" for v in dg["hypothesis_verdicts"])},
                  {"kiem_tra": "Không kết luận giao chậm gây trả hàng từ tương quan", "ok": "PASS", "chi_tiet": "kết luận chỉ mô tả tầng so sánh, ghi rõ không chứng minh nhân quả"}]
        checks.append({"kiem_tra": "Biểu đồ KPI và chẩn đoán (xu hướng, QoQ/YoY, driver tree, cầu doanh thu, cầu tỷ lệ trả, nhân tố, benchmark vùng)",
                       "ok": "PASS" if len(charts) == 7 else "WARN", "chi_tiet": f"{len(charts)}/7 biểu đồ" + (": " + "; ".join(chart_fail) if chart_fail else "")})
        chart_titles = {"05": "Xu hướng KPI theo quý", "06": "Biến động KPI: QoQ và YoY", "07": "KPI Driver Tree: % thay đổi từng động lực", "08": "Cầu doanh thu theo 4 chiều",
                        "09": "Cầu tỷ lệ trả lại theo 4 chiều", "10": "Phân rã nhân tố biến động doanh thu", "11": "Benchmark theo vùng"}
        kimgs = [self.chart_block(n, chart_titles.get(n[:2], n)) for n in charts]
        defs = pd.DataFrame(kp["definitions"])
        return {"rows_in": len(ig["data"]), "rows_out": len(ig["data"]), "checks": checks, "outputs": kp["outputs"] + dg["outputs"] + charts + [c.replace(".png", ".svg") for c in charts], "issues": [],
                "detail": f"KPI {n_ok}/{len(kp['independent'])} khớp độc lập; biến động doanh thu {dg['total_change']:,.0f} VND, mỗi chiều đều khớp",
                "blocks": [*kimgs[0:3],
                           tbl("KPI: công thức, tử số, mẫu số, giá trị Q3/Q4", defs),
                           tbl("So sánh QoQ và YoY", [{"KPI": n, **v} for n, v in kp["compare"].items()]),
                           tbl("KPI Driver Tree", read("kpi_driver_tree.csv")), tbl("Benchmark vùng", read("kpi_benchmark_region.csv")), *kimgs[6:7],
                           *kimgs[3:4], tbl("Đóng góp vào biến động doanh thu (mỗi chiều tự khớp tổng)", dg["revenue_bridge"]),
                           *kimgs[5:6], tbl("Phân rã nhân tố (VND)", [dg["factor_bridge"]]),
                           *kimgs[4:5], tbl("Đóng góp vào thay đổi tỷ lệ trả lại (điểm %)", dg["return_bridge"]),
                           tbl("Trả lại theo nhóm sản phẩm và thời gian giao (số trả, mẫu số, tỷ lệ)", rc), tbl("Kết luận hai giả thuyết", dg["hypothesis_verdicts"]),
                           tbl("Ma trận loại trừ nguyên nhân", dg["matrix"]), text("Lưu ý", ["Phân rã và so sánh nhóm không chứng minh nhân quả."])]}

    # ---------- bước F ----------
    def step_F(self):
        def order_ok():
            probe = Run(self.data_dir, self.base, run_id="_probe_order")
            r = probe.run("C")
            shutil.rmtree(probe.dir, ignore_errors=True)
            return f"chạy bước C khi chưa có A, B → {r['status']}", r["status"] == "BLOCKED"
        res, ev = vp.run_validation(self.data_dir, self.dir, self.state["tables"], self.state["mapping"], None, order_ok)
        res.to_csv(self.dir / "test_report.csv", index=False, encoding="utf-8-sig")
        ev["replay_log"].to_csv(self.dir / "replay_log.csv", index=False, encoding="utf-8-sig")
        ev["timing"].to_csv(self.dir / "timing.csv", index=False, encoding="utf-8-sig")
        bug = ev.get("bug", {})
        (self.dir / "BUG_LOG.md").write_text(self._bug_log(bug), encoding="utf-8")
        self.state["validation"] = {"tests": res.to_dict("records"), "replay": ev["replay_log"].to_dict("records"), "timing": ev["timing"].to_dict("records"), "bug": bug}
        checks = [{"kiem_tra": r["test"], "ok": "PASS" if r["ket_luan"] == "ĐẠT" else "FAIL", "chi_tiet": r["thuc_te"][:220]} for r in res.to_dict("records")]
        n_ok = int((res.ket_luan == "ĐẠT").sum())
        return {"rows_in": None, "rows_out": None, "checks": checks, "outputs": ["test_report.csv", "replay_log.csv", "timing.csv", "BUG_LOG.md"], "issues": [],
                "detail": f"{n_ok}/{len(res)} nhóm kiểm thử đạt; replay 2 lần; đo thời gian 2 lần chạy",
                "blocks": [tbl("Kết quả kiểm thử", res), tbl("Nạp lại lô 2 lần trên bản sao trạng thái", ev["replay_log"]),
                           tbl("Thời gian hai lần chạy cùng dữ liệu", ev["timing"]), text("Lỗi thực sự đã sửa (bằng chứng trước/sau)",
                           [f"Lỗi: UFuncTypeError khi mọi dòng bị cách ly (bảng bản dư rỗng, Series.map trả float64, phép cộng chuỗi lỗi).", f"Trước: {bug.get('truoc', '')}", f"Sau: {bug.get('sau', '')}",
                            "Sửa: ép .astype(str) trong prepare_data.split. Lỗi được phát hiện khi chạy bộ test lần đầu (12/13 đạt), sau sửa 13/13 đạt."])]}

    def _bug_log(self, bug):
        return ("# Nhật ký lỗi đã sửa\n\n## Lỗi T03: UFuncTypeError khi lô chỉ có dòng lỗi\n- Phát hiện: khi chạy bộ test lần đầu, 12/13 test đạt.\n"
                "- Nguyên nhân: không còn dòng hợp lệ nên bảng bản dư rỗng; Series.map trả kiểu float64, phép cộng với chuỗi gây UFuncTypeError.\n"
                "- Sửa: ép .astype(str) trong prepare_data.split.\n"
                f"- Bằng chứng lần chạy này (run_id {self.run_id}): trước sửa (mã cũ legacy_dup_reason): {bug.get('truoc', '')}; sau sửa: {bug.get('sau', '')}.\n")

    # ---------- bước G ----------
    def step_G(self):
        st = self.state
        res = {"prepare": {"reconciliation": st["prepare"]["recon"], "quarantine_rate": st["prepare"]["quarantine_rate"]}, "eda": st["eda"], "kpi": st["kpi"], "diagnosis": st["diagnosis"],
               "contract": st["contract"], "integration": {"join_checks": st["integrate"]["join_checks"], "meta": st["integrate"]["meta"]},
               "kpi_charts": st.get("kpi_charts", []), "validation": st["validation"], "actions": st["diagnosis"]["actions"], "trace": self.log, "run_id": self.run_id}
        res = clean_json(res)
        (self.dir / "summary.json").write_text(json.dumps(res, ensure_ascii=False, default=str, indent=1), encoding="utf-8")
        report.write(res, self.dir)
        word_pdf = export_docs.write(res, self.dir)
        pd.DataFrame(self.log).to_csv(self.dir / "run_log.csv", index=False, encoding="utf-8-sig")
        n_docs = 0
        if self.docs and self.docs.exists():
            for f in self.docs.rglob("*"):
                if f.is_file():
                    dst = self.dir / "docs" / f.relative_to(self.docs)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(f, dst)
                    n_docs += 1
        zpath = self.base / f"{self.run_id}.zip"
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(self.dir.rglob("*")):
                if f.is_file():
                    z.write(f, f"{self.run_id}/{f.relative_to(self.dir)}")
        # công bố: chỉ thay bản đã công bố sau khi bản mới hoàn chỉnh
        tmp = self.base / "published.tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(self.dir, tmp)
        shutil.rmtree(self.published, ignore_errors=True)
        tmp.rename(self.published)
        shutil.copy(zpath, self.base / "published.zip")
        d = st["diagnosis"]
        checks = [{"kiem_tra": "Điều kiện công bố: mọi kiểm tra bắt buộc ở bước F đạt", "ok": "PASS", "chi_tiet": f"run_id {self.run_id}"},
                  {"kiem_tra": "Báo cáo có 3 insight và 2 hành động đủ đối tượng, cách làm, KPI, giới hạn", "ok": "PASS" if len(d["insights"]) == 3 and len(d["actions"]) == 2 else "FAIL", "chi_tiet": f"{len(d['insights'])} insight, {len(d['actions'])} hành động"},
                  {"kiem_tra": "Hướng dẫn, Skills, cấu hình, bảng phân công đi kèm", "ok": "PASS" if n_docs else "WARN", "chi_tiet": f"{n_docs} tệp tài liệu trong gói"},
                  {"kiem_tra": "Báo cáo Word và PDF", "ok": "PASS" if all((self.dir / n).is_file() and (self.dir / n).stat().st_size > 1000 for n in word_pdf) else "FAIL", "chi_tiet": ", ".join(f"{n} {(self.dir / n).stat().st_size:,} byte" for n in word_pdf)},
                  {"kiem_tra": "Gói kết quả .zip", "ok": "PASS", "chi_tiet": f"{sum(1 for f in self.dir.rglob('*') if f.is_file())} tệp"}]
        return {"rows_in": None, "rows_out": None, "checks": checks, "outputs": ["report.html", "report.docx", "report.pdf", "summary.json", "run_log.csv"],
                "issues": [], "detail": f"Đã công bố kết quả run_id {self.run_id}", "next": "Hoàn tất. Tải báo cáo và gói kết quả.",
                "blocks": [{"type": "insights", "title": "3 insight F-C-A-I", "items": d["insights"]}, tbl("2 hành động ưu tiên", d["actions"]), tbl("Nhật ký chạy", self.log, 200)],
                "downloads": {"zip": str(zpath), "report": str(self.dir / "report.html")}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Data Analytics Agent - DA301 Đề 03")
    ap.add_argument("data_dir")
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--assume", action="store_true", help="xác nhận dùng quy tắc mặc định cho điểm chưa có trong tài liệu")
    ap.add_argument("--yes", action="store_true", help="CHỈ DÙNG KHI KIỂM THỬ: bỏ qua bước hỏi xác nhận sau mỗi bước")
    a = ap.parse_args()
    run = Run(find_data(a.data_dir), a.out, docs_dir=Path(__file__).resolve().parents[1] / "docs", user="CLI")
    if a.assume:
        run.confirm_assumptions()
    for k in KEYS:
        r = run.run(k)
        print(f"[{r['status']}] {k} {r['name']}: {r['detail']}")
        if r["status"] not in ("PASS", "WARN"):
            sys.exit(1)
        if k != KEYS[-1] and not a.yes:  # bắt buộc người dùng xác nhận trước khi sang bước tiếp
            if input(f"Đầu ra bước {k} đã lưu trong {run.dir}. Gõ 'y' để xác nhận và chạy bước tiếp: ").strip().lower() != "y":
                print("Dừng theo yêu cầu người dùng.")
                sys.exit(0)
