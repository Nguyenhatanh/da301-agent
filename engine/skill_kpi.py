"""Skill 3 - KPI Framework: Driver Tree và 3 hệ quy chiếu."""
from pathlib import Path
import pandas as pd
from skill_prepare import GateError


def div(a, b):
    """Mẫu số bằng 0 -> None (N/A), không trả 0."""
    return None if not b else a / b


def kpis(df, targets):
    done = df[df.status == "COMPLETED"]
    ret = int((df.status == "RETURNED").sum())
    rev, gp = float(done.revenue.sum()), float(done.gross_profit.sum())
    # Tổng hợp về tháng x chi nhánh trước khi đối chiếu chỉ tiêu
    actual = done.groupby(["month", "unit_id"], as_index=False).revenue.sum()
    keys = df[["month", "unit_id"]].drop_duplicates()
    m = keys.merge(targets, on=["month", "unit_id"], how="left", validate="one_to_one").merge(
        actual, on=["month", "unit_id"], how="left", validate="one_to_one").dropna(subset=["target_revenue_vnd"])
    target = float(m.target_revenue_vnd.sum())
    return {"doanh_thu": rev, "loi_nhuan_gop": gp, "bien_ln_gop_pct": pct(div(gp, rev)),
            "gia_tri_gd_binh_quan": div(rev, len(done)),
            "hoan_thanh_chi_tieu_pct": pct(div(float(m.revenue.fillna(0).sum()), target)),
            "ty_le_tra_lai_pct": pct(div(ret, ret + len(done))),
            "so_gd_hoan_tat": len(done), "so_gd_tra_lai": ret, "chi_tieu": target}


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
    acc = {q: {"rev": 0.0, "gp": 0.0, "n": 0, "ret": 0, "keys": set()} for q in quarters}
    cols = ["quarter", "status", "quantity", "unit_price_vnd", "discount_rate", "unit_cost_vnd", "month", "unit_id"]
    for q, st, qty, price, disc, cost, month, unit in data[cols].itertuples(index=False, name=None):
        if q not in acc:
            continue
        a = acc[q]
        a["keys"].add((month, unit))
        if st == "COMPLETED":
            line = qty * price * (1 - disc)
            a["rev"] += line
            a["gp"] += line - qty * cost
            a["n"] += 1
        elif st == "RETURNED":
            a["ret"] += 1
    tmap = {(r.month, r.unit_id): float(r.target_revenue_vnd) for r in targets.itertuples()}
    out = {}
    for q, a in acc.items():
        tg = sum(tmap.get(k, 0) for k in a["keys"])
        out[q] = {"doanh_thu": a["rev"], "loi_nhuan_gop": a["gp"],
                  "bien_ln_gop_pct": a["gp"] / a["rev"] * 100, "gia_tri_gd_binh_quan": a["rev"] / a["n"],
                  "hoan_thanh_chi_tieu_pct": a["rev"] / tg * 100 if tg else None,
                  "ty_le_tra_lai_pct": a["ret"] / (a["ret"] + a["n"]) * 100}
    return out


def run(data, tables, out_dir):
    out = Path(out_dir)
    targets = tables["targets"].copy()
    targets["target_revenue_vnd"] = pd.to_numeric(targets.target_revenue_vnd, errors="raise")
    quarters = ["2025Q3", "2025Q4"]
    for q in quarters:
        if not ((data.quarter == q) & (data.status == "COMPLETED")).any():
            raise GateError(f"Không có giao dịch hoàn tất cho {q}")
    all_q = {q: kpis(g, targets) for q, g in data.groupby("quarter")}
    pd.DataFrame(all_q).T.rename_axis("quy").to_csv(out / "kpi_by_quarter.csv")
    check = independent_check(data, targets, quarters)
    rows = []
    for q in quarters:
        for name, v in check[q].items():
            main = all_q[q][name]
            ok = (v is None and main is None) or abs(v - main) <= max(1e-6, abs(v) * 1e-9)
            rows.append({"quy": q, "kpi": name, "tinh_chinh": main, "tinh_doc_lap": v, "khop": ok})
    pd.DataFrame(rows).to_csv(out / "kpi_independent_check.csv", index=False)
    if not all(r["khop"] for r in rows):
        raise GateError("KPI tính chính và tính độc lập không khớp")
    q3, q4 = all_q["2025Q3"], all_q["2025Q4"]
    yoy_base = all_q.get("2024Q4")
    compare = {k: {"QoQ_pct": growth(q4[k], q3[k]), "YoY_pct": growth(q4[k], yoy_base[k]) if yoy_base else None}
               for k in ["doanh_thu", "loi_nhuan_gop", "gia_tri_gd_binh_quan", "so_gd_hoan_tat"]}
    for k in ["bien_ln_gop_pct", "hoan_thanh_chi_tieu_pct", "ty_le_tra_lai_pct"]:
        compare[k] = {"QoQ_diem_pct": q4[k] - q3[k], "YoY_diem_pct": q4[k] - yoy_base[k] if yoy_base else None}
    tree = {q: driver_tree(data[data.quarter == q]) for q in quarters}
    pd.DataFrame(tree).rename_axis("chi_so").to_csv(out / "kpi_driver_tree.csv")
    sel = data[data.quarter.isin(quarters)]
    bench = pd.DataFrame([{"quy": q, "vung": r, **kpis(g, targets)} for (q, r), g in sel.groupby(["quarter", "region"])])
    bench.to_csv(out / "kpi_benchmark_region.csv", index=False, encoding="utf-8-sig")
    done = data[data.status == "COMPLETED"].groupby(["month", "unit_id"], as_index=False).revenue.sum()
    tm = targets.merge(done, on=["month", "unit_id"], how="left", validate="one_to_one")
    tm = tm[tm.month.isin(data.month.unique())].fillna({"revenue": 0})
    tm["hoan_thanh_pct"] = [pct(div(a, b)) for a, b in zip(tm.revenue, tm.target_revenue_vnd)]
    tm.to_csv(out / "kpi_target_month_unit.csv", index=False)
    return {"q3": q3, "q4": q4, "q4_2024": yoy_base, "compare": compare, "driver_tree": tree}
