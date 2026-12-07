"""Agent chạy từng bước: bước n chỉ chạy được khi bước n-1 đã được người dùng xác nhận."""
import base64, json, shutil, zipfile
from datetime import datetime
from pathlib import Path
import pandas as pd
import agent, report, skill_diagnose, skill_eda, skill_kpi, skill_prepare as sp

STEPS = ["Nhận dữ liệu", "Làm sạch & đối soát", "EDA", "KPI", "Chẩn đoán", "Insight & hành động", "Xuất báo cáo"]


def tbl(title, rows, limit=40):
    if isinstance(rows, pd.DataFrame):
        rows = rows.head(limit).to_dict("records")
    return {"type": "table", "title": title, "rows": rows[:limit]}


def text(title, items):
    return {"type": "text", "title": title, "items": items}


class Session:
    def __init__(self, data_dir, work_dir):
        self.data_dir, self.work = Path(data_dir), Path(work_dir)
        shutil.rmtree(self.work, ignore_errors=True)
        self.work.mkdir(parents=True)
        self.state, self.approved, self.log, self.passed = {}, set(), [], {}

    def record(self, step, action, note=""):
        self.log.append({"thoi_gian": datetime.now().isoformat(timespec="seconds"), "buoc": f"{step}. {STEPS[step-1]}",
                         "hanh_dong": action, "ghi_chu": note, "nguoi_dung": getattr(self, "user", "")})

    def invalidate(self, step):
        self.approved = {s for s in self.approved if s < step}
        self.passed = {s: v for s, v in self.passed.items() if s < step}

    def run(self, step):
        if step > 1 and step - 1 not in self.approved:
            raise sp.GateError(f"Chưa xác nhận bước {step-1}, không được chạy bước {step}")
        self.invalidate(step)
        try:
            res = getattr(self, f"step{step}")()
        except sp.GateError as exc:
            res = {"gate": "STOP", "detail": str(exc), "blocks": [], "checks": []}
        except Exception as exc:
            res = {"gate": "STOP", "detail": f"Lỗi không dự kiến {type(exc).__name__}: {exc}", "blocks": [], "checks": []}
        self.passed[step] = res["gate"]
        self.record(step, f"Agent chạy: {res['gate']}", res["detail"])
        return agent.clean_json({"step": step, "name": STEPS[step - 1], **res})

    def approve(self, step, note=""):
        if self.passed.get(step) not in ("PASS", "REVIEW"):
            raise sp.GateError("Bước này chưa chạy đạt, không thể xác nhận")
        if self.passed[step] == "REVIEW" and not note.strip():
            raise sp.GateError("Bước đang ở trạng thái REVIEW: phải ghi lý do duyệt vào ô ghi chú")
        self.approved.add(step)
        self.record(step, "Người dùng XÁC NHẬN ĐÚNG", note)

    def reject(self, step, note):
        if not note.strip():
            raise sp.GateError("Hãy ghi rõ điểm chưa đúng vào ô ghi chú")
        self.invalidate(step)
        self.record(step, "Người dùng BÁO CHƯA ĐÚNG", note)

    # ---------- 7 bước ----------
    def step1(self):
        mapping, tables = sp.load_inputs(self.data_dir)
        files, heads, rules = [], [], []
        for f in sp.source_files(self.data_dir):
            raw = sp.read_csv(f)
            sp.standardize(f, mapping[f.stem], f.name)
            files.append({"tep": f.name, "so_dong": len(raw), "so_cot": raw.shape[1]})
            heads.append(tbl(f"5 dòng đầu {f.name} (dữ liệu thô)", raw, 5))
            r = mapping[f.stem]
            rules.append({"nguon": f.name, "cot_doi_ten": len(r["rename"]), "dinh_dang_ngay": r["date_format"],
                          "he_so_gia": r["price_multiplier"], "chia_chiet_khau": r["discount_divisor"],
                          "trang_thai_doi": ", ".join(f"{k}→{v}" for k, v in r["status_map"].items()) or "giữ nguyên"})
        n_src = len(files)
        files += [{"tep": f"{n}.csv", "so_dong": len(t), "so_cot": t.shape[1]} for n, t in tables.items()]
        total = sum(x["so_dong"] for x in files[:n_src])
        return {"gate": "PASS", "detail": f"Đủ tệp và cột bắt buộc; {n_src} nguồn giao dịch, {total:,} dòng thô",
                "blocks": [tbl("Các tệp đã nhận", files), tbl("Cột bảng tham chiếu Agent đã đổi về tên chuẩn", [{"bang": k, "cot_goc": a, "cot_chuan": b} for k, v in mapping.get("_table_renames", {}).items() for a, b in v.items()] or [{"bang": "-", "cot_goc": "không cần đổi", "cot_chuan": "-"}]), tbl("Quy tắc chuẩn hóa Agent áp dụng cho từng nguồn (tự suy ra hoặc từ schema_mapping.json)", rules)] + heads,
                "checks": ["Số dòng từng tệp có đúng với tệp bạn nộp?", "Quy tắc chuẩn hóa (định dạng ngày, đơn vị giá, chiết khấu, trạng thái) có khớp từ điển dữ liệu của bạn?"]}

    def step2(self):
        data, tables, info = sp.run(self.data_dir, self.work)
        self.state.update(data=data, tables=tables, prepare=info)
        review = info["quarantine_rate"] > agent.REVIEW_LIMIT
        read = lambda n: pd.read_csv(self.work / n, encoding="utf-8-sig")
        return {"gate": "REVIEW" if review else "PASS",
                "detail": f"Tỷ lệ cách ly {info['quarantine_rate']:.2%}" + (" vượt 5%, cần ghi lý do nếu duyệt" if review else ""),
                "blocks": [tbl("Đối soát: đầu vào = sạch + cách ly + dư", [info["reconciliation"]]),
                           tbl("Kiểm tra phép nối", [info["join_check"]]),
                           tbl("Lý do cách ly", read("quarantine_reasons.csv")),
                           tbl("Chất lượng trước / sau", read("quality_report.csv")),
                           tbl("Mẫu dòng cách ly", read("quarantine.csv")[["source_file", "source_row", "record_id", "reason"]], 8),
                           tbl("Mẫu bản dư", read("duplicates.csv")[["source_file", "source_row", "record_id", "reason"]], 8)],
                "checks": ["Tổng sạch + cách ly + dư có bằng đầu vào?", "Lý do cách ly có hợp lý? Mở thử vài dòng nguồn để đối chiếu.",
                           "Doanh thu trước và sau phép nối có bằng nhau?"]}

    def step3(self):
        e = skill_eda.run(self.state["data"], self.work)
        self.state["eda"] = e
        s, c = e["stats"], e["correlation"]
        imgs = [{"type": "img", "title": p.name, "b64": base64.b64encode(p.read_bytes()).decode()}
                for p in sorted(self.work.glob("0*.png"))]
        return {"gate": "PASS", "detail": f"{s['n']:,} giao dịch COMPLETED",
                "blocks": [tbl("Thống kê doanh thu mỗi giao dịch (VND)", [s]),
                           text("Giải thích", [f"Mean {s['mean']:,.0f} > median {s['median']:,.0f}: phân phối lệch phải do ít đơn rất lớn.",
                                               f"Độ lệch chuẩn mẫu (ddof=1) {s['std_mau_ddof1']:,.0f} VND: giá trị giao dịch phân tán mạnh.",
                                               f"Spearman lead_days - event_score_mean = {c['spearman']:.3f} trên {c['so_cap']:,} cặp. {c['ly_do']} {c['gioi_han']}",
                                               f"{e['outlier_count']:,} ngoại lai vượt {e['outlier_fence']:,.0f} VND, được giữ lại."]),
                           tbl("2 ngoại lai đã kiểm tra", e["outliers_checked"]),
                           text("Giả thuyết cần kiểm chứng", ["H1: Chiết khấu Q4 tăng ở một số kênh và làm giảm biên gộp.",
                                                              "H2: Tỷ lệ trả tăng tập trung ở một nhóm sản phẩm kể cả khi cố định nhóm thời gian giao."])] + imgs,
                "checks": ["Biểu đồ có khớp với bảng thống kê?", "Bạn có đồng ý chọn Spearman?", "Hai ngoại lai có đơn hàng thật hợp lý?"]}

    def step4(self):
        k = skill_kpi.run(self.state["data"], self.state["tables"], self.work)
        self.state["kpi"] = k
        rows = [{"KPI": n, "Công thức": f, "Đơn vị": u, "Q3/2025": k["q3"][key], "Q4/2025": k["q4"][key],
                 "Q4/2024": (k["q4_2024"] or {}).get(key), "Ý nghĩa": m} for key, n, f, u, g, m in report.KPI_META]
        read = lambda n: pd.read_csv(self.work / n, encoding="utf-8-sig")
        return {"gate": "PASS", "detail": "12/12 giá trị KPI khớp phép tính độc lập",
                "blocks": [tbl("6 KPI (mẫu số bằng 0 trả N/A)", rows),
                           tbl("So sánh QoQ và YoY", [{"KPI": n, **v} for n, v in k["compare"].items()]),
                           tbl("KPI Driver Tree", read("kpi_driver_tree.csv")),
                           tbl("Benchmark vùng", read("kpi_benchmark_region.csv")),
                           tbl("Kiểm tra độc lập", read("kpi_independent_check.csv"))],
                "checks": ["Công thức từng KPI đúng từ điển dữ liệu?", "Thử tính tay 1 KPI từ clean.csv và so lại."]}

    def step5(self):
        d = skill_diagnose.run(self.state["data"], self.state["kpi"], self.work)
        self.state["diagnosis"] = d
        read = lambda n: pd.read_csv(self.work / n, encoding="utf-8-sig")
        return {"gate": "PASS", "detail": f"Mỗi chiều đều khớp biến động tổng {d['total_change']:,.0f} VND",
                "blocks": [tbl("Đóng góp vào biến động doanh thu", d["revenue_bridge"]), tbl("Phân rã nhân tố (VND)", [d["factor_bridge"]]),
                           tbl("Đóng góp vào thay đổi tỷ lệ trả lại (điểm %)", d["return_bridge"]),
                           tbl("Trả lại theo nhóm sản phẩm và thời gian giao", read("return_compare.csv")),
                           tbl("Kiểm tra H1", read("hypothesis_discount_channel.csv")),
                           tbl("Kiểm tra H2", read("hypothesis_return_lead.csv"), 60),
                           tbl("Ma trận loại trừ nguyên nhân", d["matrix"]),
                           text("Lưu ý", ["Phân rã và so sánh nhóm không chứng minh nhân quả."])],
                "checks": ["Giả thuyết nào xác nhận, bác bỏ có đúng với bằng chứng?", "Có kết luận nào đang suy diễn nhân quả?"]}

    def step6(self):
        d = self.state["diagnosis"]
        return {"gate": "REVIEW", "detail": "Hành động cần người quản lý duyệt; ghi lý do vào ô ghi chú",
                "blocks": [{"type": "insights", "title": "3 insight F-C-A-I (sửa được ô Action)", "items": d["insights"]}],
                "checks": ["Finding có đúng con số ở bước 4 và 5?", "Hành động có khả thi, rõ người làm và thời hạn?"]}

    def set_actions(self, actions):
        for item, new in zip(self.state["diagnosis"]["insights"], actions):
            if new.strip() and new != item["action"]:
                item["action"] = new.strip()
                self.record(6, "Người dùng sửa Action", item["tieu_de"])

    def step7(self):
        result = agent.clean_json({"status": "COMPLETED", **{k: self.state[k] for k in ("prepare", "eda", "kpi", "diagnosis")},
                                   "trace": self.log})
        report.write(result, self.work)
        pd.DataFrame(self.log).to_csv(self.work / "approval_log.csv", index=False, encoding="utf-8-sig")
        (self.work / "summary.json").write_text(json.dumps(result, ensure_ascii=False, default=str), encoding="utf-8")
        with zipfile.ZipFile(str(self.work) + ".zip", "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(self.work.iterdir()):
                z.write(f, f.name)
        return {"gate": "PASS", "detail": "Đã xuất báo cáo và nhật ký xác nhận", "blocks": [tbl("Nhật ký xác nhận", self.log, 200)], "checks": []}
