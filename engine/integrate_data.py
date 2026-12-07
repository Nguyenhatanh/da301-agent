"""Skill integrate_data: kiểm tra khóa bảng phụ, gộp events về 1 dòng/record_id, nối đúng khóa và cấp,
đối chiếu thực tế (tháng x đơn vị) với chỉ tiêu mà không bỏ ô nào."""
from pathlib import Path
import numpy as np
import pandas as pd
from prepare_data import GateError, Blocked

KEYS = {"units": ["unit_id"], "items": ["item_id"], "parties": ["party_id"],
        "targets": ["month", "unit_id"], "context": ["month", "region"]}


def key_checks(tables):
    rows = []
    for name, key in KEYS.items():
        t = tables[name]
        dup = int(t.duplicated(key).sum())
        rows.append({"bang": f"{name}.csv", "khoa": "+".join(key), "so_dong": len(t), "khoa_trung": dup,
                     "ket_qua": "PASS" if dup == 0 else "FAIL"})
    ev = tables["events"]
    rows.append({"bang": "events.csv", "khoa": "event_id", "so_dong": len(ev), "khoa_trung": int(ev.event_id.duplicated().sum()),
                 "ket_qua": "PASS"})
    for r in rows:  # khóa trùng: giữ dòng đầu để phép nối không nhân dòng; ghi cảnh báo, không dừng
        if r["ket_qua"] == "FAIL":
            n = r["bang"].replace(".csv", "")
            tables[n] = tables[n].drop_duplicates(KEYS[n], keep="first").reset_index(drop=True)
            r["ket_qua"] = "WARN"
            r["ghi_chu"] = f"đã giữ dòng đầu của {r['khoa_trung']} khóa trùng"
    return rows


def _snap(df):
    return len(df), int(df.record_id.nunique()), float((df.quantity * df.unit_price_vnd * (1 - df.discount_rate)).sum())


def enrich(clean, tables):
    """Trả về (bảng phân tích, danh sách kiểm tra từng phép nối, ghi chú suy ra cột)."""
    t = {k: v.copy() for k, v in tables.items()}
    notes = []
    if "channel" not in t["parties"].columns:
        if "src_channel" not in clean.columns:
            t["parties"]["channel"] = "N/A"
            notes.append("Không có cột kênh: ghi N/A")
            m = None
        else:
            m = None
        if m is None and "src_channel" in clean.columns:
            m = clean[clean.src_channel.fillna("") != ""].groupby("party_id").src_channel.agg(lambda v: v.mode().iat[0])
        if m is not None:
            t["parties"]["channel"] = t["parties"].party_id.map(m)
            notes.append("Kênh lấy từ cột channel trong giao dịch (giá trị phổ biến nhất của từng đại lý)")
    if "segment" not in t["parties"].columns:
        t["parties"]["segment"] = "N/A"
        notes.append("parties.csv không có segment: ghi N/A")
    if "unit_cost_vnd" not in t["items"].columns:
        if "src_unit_cost" not in clean.columns:
            t["items"]["unit_cost_vnd"] = np.nan
            notes.append("Không có giá vốn: lợi nhuận gộp để trống")
        else:
            m = pd.to_numeric(clean.src_unit_cost, errors="coerce").groupby(clean.item_id).median()
            t["items"]["unit_cost_vnd"] = t["items"].item_id.map(m)
            notes.append("Giá vốn lấy từ cột unit_cost trong giao dịch (trung vị từng sản phẩm)")
    if "list_price_vnd" not in t["items"].columns:
        t["items"]["list_price_vnd"] = np.nan
    ev = t["events"]
    ev["record_id"] = ev.record_id.str.strip().str.upper()
    ev["event_score"] = pd.to_numeric(ev.event_score, errors="coerce")
    ev_rows = len(ev)
    ev = ev.drop_duplicates("event_id")
    agg = ev.groupby("record_id").agg(event_count=("event_id", "size"), event_score_mean=("event_score", "mean")).reset_index()
    steps = [("items", t["items"][["item_id", "category", "unit_cost_vnd", "list_price_vnd"]], "item_id", "category"),
             ("parties", t["parties"][["party_id", "channel", "segment"]], "party_id", "channel"),
             ("units", t["units"][["unit_id", "region"]], "unit_id", "region"),
             ("events (đã gộp 1 dòng/record_id)", agg, "record_id", "event_count")]
    j, checks = clean.copy(), []
    base = _snap(j)
    for name, right, key, probe in steps:
        before = _snap(j)
        j = j.merge(right, on=key, how="left", validate="many_to_one")
        after = _snap(j)
        unmatched = int(j[probe].isna().sum())
        ok = before == after
        checks.append({"phep_noi": f"+ {name}", "khoa": key, "dong_truoc": before[0], "dong_sau": after[0],
                       "record_id_truoc": before[1], "record_id_sau": after[1],
                       "doanh_thu_truoc": before[2], "doanh_thu_sau": after[2], "dong_khong_khop_khoa": unmatched,
                       "ket_qua": "PASS" if ok else "FAIL"})
        if not ok:
            raise GateError(f"Phép nối {name} làm thay đổi số dòng/doanh thu: {before} -> {after}",
                            blocks=[{"type": "table", "title": "Kiểm tra từng phép nối", "rows": checks}])
    for c in ["category", "channel", "segment", "region"]:  # thiếu danh mục: ghi N/A để vẫn phân tích được
        j[c] = j[c].replace("", np.nan).fillna("N/A")
    j["month"] = j.date.str[:7]
    ctx = t["context"]
    for c in ["avg_temp_c", "holiday_flag", "competitor_promo_index"]:
        ctx[c] = pd.to_numeric(ctx[c], errors="coerce")
    before = _snap(j)
    j = j.merge(ctx[["month", "region", "avg_temp_c", "holiday_flag", "competitor_promo_index"]], on=["month", "region"], how="left", validate="many_to_one")
    after = _snap(j)
    checks.append({"phep_noi": "+ context (tháng x vùng)", "khoa": "month+region", "dong_truoc": before[0], "dong_sau": after[0],
                   "record_id_truoc": before[1], "record_id_sau": after[1], "doanh_thu_truoc": before[2], "doanh_thu_sau": after[2],
                   "dong_khong_khop_khoa": int(j.avg_temp_c.isna().sum()), "ket_qua": "PASS" if before == after else "FAIL"})
    if before != after:
        raise GateError("Phép nối context làm thay đổi số dòng/doanh thu", blocks=[{"type": "table", "title": "Kiểm tra từng phép nối", "rows": checks}])
    for c in ["unit_cost_vnd", "list_price_vnd"]:
        j[c] = pd.to_numeric(j[c], errors="coerce")
    j["quarter"] = pd.to_datetime(j.date).dt.to_period("Q").astype(str)
    j["revenue"] = j.quantity * j.unit_price_vnd * (1 - j.discount_rate)
    j["cogs"] = j.quantity * j.unit_cost_vnd
    j["gross_profit"] = j.revenue - j.cogs
    j["lead_group"] = pd.cut(j.lead_days, [-1, 2, 4, 6, np.inf], labels=["1-2", "3-4", "5-6", ">=7"]).astype(str)
    if len(j) != base[0] or abs(j.revenue.sum() - base[2]) > 1:
        raise GateError("Bảng phân tích cuối khác dữ liệu sạch ban đầu")
    meta = {"events_dong": ev_rows, "events_duy_nhat": len(ev), "events_gop": len(agg), "ghi_chu": notes,
            "thieu_gia_von": int(j.unit_cost_vnd.isna().sum())}
    return j, checks, meta


def target_cells(tables, data):
    """Thực tế COMPLETED gộp về tháng x đơn vị, đối chiếu chỉ tiêu. Giữ mọi ô có chỉ tiêu (kể cả không có giao dịch);
    chỉ tiêu thiếu giữ NaN, không đổi thành 0."""
    tg = tables["targets"].copy()
    tg["target"] = pd.to_numeric(tg.target_revenue_vnd, errors="coerce")
    tg = tg[["month", "unit_id", "target"]].drop_duplicates(["month", "unit_id"])
    done = data[data.status == "COMPLETED"].groupby(["month", "unit_id"]).agg(actual=("revenue", "sum"), n_hoan_tat=("record_id", "size")).reset_index()
    cells = tg.merge(done, on=["month", "unit_id"], how="outer", validate="one_to_one", indicator=True)
    reg = tables["units"].set_index("unit_id")["region"]
    cells["region"] = cells.unit_id.map(reg).fillna("N/A")
    cells["quarter"] = pd.to_datetime(cells.month + "-01", errors="coerce").dt.to_period("Q").astype(str)
    cells["co_giao_dich"] = cells.n_hoan_tat.notna()
    cells["actual"] = cells.actual.fillna(0.0)
    cells["n_hoan_tat"] = cells.n_hoan_tat.fillna(0).astype(int)
    cells["ghi_chu"] = np.select(
        [cells._merge.eq("right_only"), cells.target.isna(), ~cells.co_giao_dich],
        ["có giao dịch nhưng không có dòng chỉ tiêu", "chỉ tiêu trống: không tính hoàn thành", "có chỉ tiêu nhưng không có giao dịch COMPLETED"], "")
    cells["hoan_thanh_pct"] = np.where(cells.target.notna() & cells.target.ne(0), cells.actual / cells.target * 100, np.nan)
    return cells.drop(columns="_merge").sort_values(["month", "unit_id"]).reset_index(drop=True)


def run(clean, tables, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    kc = key_checks(tables)
    data, jc, meta = enrich(clean, tables)
    cells = target_cells(tables, data)
    pd.DataFrame(kc).to_csv(out / "key_checks.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(jc).to_csv(out / "integration_checks.csv", index=False, encoding="utf-8-sig")
    cells.to_csv(out / "month_unit_vs_target.csv", index=False, encoding="utf-8-sig")
    data.to_csv(out / "analytic_table.csv", index=False, encoding="utf-8-sig")
    meta["o_chi_tieu"] = int(cells.target.notna().sum())
    meta["o_khong_giao_dich"] = int((cells.target.notna() & ~cells.co_giao_dich).sum())
    meta["o_thieu_chi_tieu"] = int(cells.target.isna().sum())
    return {"data": data, "cells": cells, "key_checks": kc, "join_checks": jc, "meta": meta,
            "outputs": ["key_checks.csv", "integration_checks.csv", "month_unit_vs_target.csv", "analytic_table.csv"]}
