"""Skill 3 - KPI Framework: Driver Tree và 3 hệ quy chiếu."""
from pathlib import Path
import pandas as pd
from prepare_data import GateError, Blocked


def div(a, b):
    """Mẫu số bằng 0 -> None (N/A), không trả 0."""
    return None if not b else a / b


def kpis(df, cells, quarter, region=None):
    """KPI của một quý (và một vùng nếu có). Chỉ tiêu: mọi ô tháng x đơn vị có chỉ tiêu trong quý, kể cả ô không có giao dịch."""
    done = df[df.status == "COMPLETED"]
    ret = int((df.status == "RETURNED").sum())
    rev, gp = float(done.revenue.sum()), float(done.gross_profit.sum())
    sel = cells[cells.quarter == quarter]
    if region is not None:
        sel = sel[sel.region == region]
    sel = sel[sel.target.notna()]
    target, actual = float(sel.target.sum()), float(sel.actual.sum())
    n = len(done)
    parts = {"doanh_thu": (rev, None), "loi_nhuan_gop": (gp, rev), "bien_ln_gop_pct": (gp, rev),
             "gia_tri_gd_binh_quan": (rev, n), "hoan_thanh_chi_tieu_pct": (actual, target),
             "ty_le_tra_lai_pct": (ret, ret + n)}
    return {"doanh_thu": rev, "loi_nhuan_gop": gp, "bien_ln_gop_pct": pct(div(gp, rev)),
            "gia_tri_gd_binh_quan": div(rev, n), "hoan_thanh_chi_tieu_pct": pct(div(actual, target)),
            "ty_le_tra_lai_pct": pct(div(ret, ret + n)), "so_gd_hoan_tat": n, "so_gd_tra_lai": ret, "chi_tieu": target,
            "doanh_thu_o_co_chi_tieu": actual, "parts": parts}


def pct(v):
    return None if v is None else v * 100


def growth(a, b):
    return pct(div(a - b, b)) if a is not None and b is not None else None


def driver_tree(df):
    done = df[df.status == "COMPLETED"]
    outlets, qty, n = done.party_id.nunique(), float(done.quantity.sum()), len(done)
    gross = float((done.quantity * done.unit_price_vnd).sum())
    rev = float(done.revenue.sum())
    return {"loi_nhuan_gop": float(done.gross_profit.sum()), "doanh_thu_thuan": rev,
            "bien_gop_pct": pct(div(float(done.gross_profit.sum()), rev)),
            "san_luong_don_vi_sp": qty, "gia_thuan_bq": div(rev, qty),
            "dai_ly_hoat_dong": outlets, "drop_size_sp_moi_dai_ly": div(qty, outlets),
            "so_giao_dich": n, "sp_moi_giao_dich": div(qty, n),
            "gia_ban_truoc_ck_bq": div(gross, qty), "chiet_khau_bq_moi_sp": div(gross - rev, qty)}


def independent_check(data, targets, quarters):
    """Tính lại KPI bằng vòng lặp thuần Python, không dùng hàm KPI ở trên."""
    acc = {q: {"rev": 0.0, "gp": 0.0, "n": 0, "ret": 0, "cell": {}} for q in quarters}
    cols = ["quarter", "status", "quantity", "unit_price_vnd", "discount_rate", "unit_cost_vnd", "month", "unit_id"]
    for q, st, qty, price, disc, cost, month, unit in data[cols].itertuples(index=False, name=None):
        if q not in acc:
            continue
        a = acc[q]
        if st == "COMPLETED":
            line = qty * price * (1 - disc)
            a["rev"] += line
            a["gp"] += line - qty * cost
            a["n"] += 1
            a["cell"][(month, unit)] = a["cell"].get((month, unit), 0.0) + line
        elif st == "RETURNED":
            a["ret"] += 1
    tmap = {}
    for r in targets.itertuples():
        try:
            tmap[(r.month, r.unit_id)] = float(r.target_revenue_vnd)
        except (TypeError, ValueError):
            pass  # chỉ tiêu trống: không tính, không đổi thành 0
    out = {}
    for q, a in acc.items():
        tg = act = 0.0
        for (month, unit), v in tmap.items():
            y, m = int(month[:4]), int(month[5:7])
            if f"{y}Q{(m - 1) // 3 + 1}" == q:
                tg += v
                act += a["cell"].get((month, unit), 0.0)
        out[q] = {"doanh_thu": a["rev"], "loi_nhuan_gop": a["gp"],
                  "bien_ln_gop_pct": a["gp"] / a["rev"] * 100 if a["rev"] else None,
                  "gia_tri_gd_binh_quan": a["rev"] / a["n"] if a["n"] else None,
                  "hoan_thanh_chi_tieu_pct": act / tg * 100 if tg else None,
                  "ty_le_tra_lai_pct": a["ret"] / (a["ret"] + a["n"]) * 100 if a["ret"] + a["n"] else None}
    return out


KPI_DEF = [  # key, tên, công thức, đơn vị, cấp dữ liệu, bộ lọc, tử số, mẫu số, xử lý mẫu số 0, ý nghĩa
    ("doanh_thu", "Doanh thu ghi nhận", "SUM(SL x giá x (1 - CK))", "VND", "giao dịch", "COMPLETED, theo ngày giao dịch", "tổng doanh thu dòng", "không có", "không áp dụng", "Quy mô bán thuần sau chiết khấu"),
    ("loi_nhuan_gop", "Lợi nhuận gộp", "Doanh thu - SUM(SL x giá vốn)", "VND", "giao dịch", "COMPLETED", "doanh thu - giá vốn", "không có", "không áp dụng", "Phần còn lại để bù chi phí vận hành"),
    ("bien_ln_gop_pct", "Biên lợi nhuận gộp", "Lợi nhuận gộp / Doanh thu", "%", "tổng quý", "COMPLETED", "lợi nhuận gộp", "doanh thu", "mẫu số 0 trả N/A", "Số đồng lãi gộp trên 100 đồng doanh thu"),
    ("gia_tri_gd_binh_quan", "Giá trị giao dịch hoàn tất BQ", "Doanh thu / số GD COMPLETED", "VND/GD", "giao dịch", "COMPLETED", "doanh thu", "số GD COMPLETED", "mẫu số 0 trả N/A", "Quy mô trung bình một lần giao một sản phẩm"),
    ("hoan_thanh_chi_tieu_pct", "Tỷ lệ hoàn thành chỉ tiêu", "SUM doanh thu / SUM chỉ tiêu (ô tháng x đơn vị)", "%", "tháng x đơn vị", "COMPLETED; ô có chỉ tiêu, kể cả ô không có giao dịch", "doanh thu các ô có chỉ tiêu", "tổng chỉ tiêu", "chỉ tiêu 0 hoặc trống trả N/A", "Mức đạt cam kết kế hoạch"),
    ("ty_le_tra_lai_pct", "Tỷ lệ giao dịch trả lại (KPI riêng)", "RETURNED / (COMPLETED + RETURNED)", "%", "giao dịch", "loại CANCELLED", "số RETURNED", "COMPLETED + RETURNED", "mẫu số 0 trả N/A", "Số giao dịch bị trả trên 100 giao dịch đã giao"),
]


def run(data, cells, tables, out_dir):
    out = Path(out_dir)
    targets = tables["targets"]
    quarters = ["2025Q3", "2025Q4"]
    for q in quarters:
        if not ((data.quarter == q) & (data.status == "COMPLETED")).any():
            raise GateError(f"Không có giao dịch hoàn tất cho {q}")
    all_q = {q: kpis(g, cells, q) for q, g in data.groupby("quarter")}
    pd.DataFrame({q: {k: v for k, v in d.items() if k != "parts"} for q, d in all_q.items()}).T.rename_axis("quy").to_csv(out / "kpi_by_quarter.csv")
    check = independent_check(data, targets, quarters)
    rows = []
    for q in quarters:
        for name, v in check[q].items():
            main = all_q[q][name]
            ok = (v is None and main is None) or (v is not None and main is not None and abs(v - main) <= max(1e-6, abs(v) * 1e-9))
            rows.append({"quy": q, "kpi": name, "tinh_chinh": main, "tinh_doc_lap": v, "khop": ok})
    pd.DataFrame(rows).to_csv(out / "kpi_independent_check.csv", index=False)
    if not all(r["khop"] for r in rows):
        raise GateError("KPI tính chính và tính độc lập không khớp")
    q3, q4 = all_q["2025Q3"], all_q["2025Q4"]
    yoy_base = all_q.get("2024Q4")
    defs = []
    for key, name, formula, unit, level, flt, num, den, zero, meaning in KPI_DEF:
        row = {"kpi": name, "cong_thuc": formula, "don_vi": unit, "cap_du_lieu": level, "bo_loc": flt,
               "tu_so": num, "mau_so": den, "xu_ly_mau_so_0": zero}
        for q, d in (("Q3", q3), ("Q4", q4)):
            n_, d_ = d["parts"][key]
            row[f"tu_so_{q}"], row[f"mau_so_{q}"], row[f"gia_tri_{q}"] = n_, d_, d[key]
        defs.append(row)
    pd.DataFrame(defs).to_csv(out / "kpi_definitions.csv", index=False, encoding="utf-8-sig")
    strip = lambda d: None if d is None else {k: v for k, v in d.items() if k != "parts"}
    compare = {k: {"QoQ_pct": growth(q4[k], q3[k]), "YoY_pct": growth(q4[k], yoy_base[k]) if yoy_base else None}
               for k in ["doanh_thu", "loi_nhuan_gop", "gia_tri_gd_binh_quan", "so_gd_hoan_tat"]}
    for k in ["bien_ln_gop_pct", "hoan_thanh_chi_tieu_pct", "ty_le_tra_lai_pct"]:
        yq = None if yoy_base is None or yoy_base[k] is None or q4[k] is None else q4[k] - yoy_base[k]
        qq = None if q4[k] is None or q3[k] is None else q4[k] - q3[k]
        compare[k] = {"QoQ_diem_pct": qq, "YoY_diem_pct": yq}
    tree = {q: driver_tree(data[data.quarter == q]) for q in quarters}
    pd.DataFrame(tree).rename_axis("chi_so").to_csv(out / "kpi_driver_tree.csv")
    sel = data[data.quarter.isin(quarters)]
    bench = pd.DataFrame([{"quy": q, "vung": r, **{k: v for k, v in kpis(g, cells, q, r).items() if k != "parts"}} for (q, r), g in sel.groupby(["quarter", "region"])])
    bench.to_csv(out / "kpi_benchmark_region.csv", index=False, encoding="utf-8-sig")
    return {"q3": strip(q3), "q4": strip(q4), "q4_2024": strip(yoy_base), "compare": compare, "driver_tree": tree,
            "definitions": defs, "independent": rows,
            "outputs": ["kpi_by_quarter.csv", "kpi_definitions.csv", "kpi_independent_check.csv", "kpi_driver_tree.csv", "kpi_benchmark_region.csv"]}
