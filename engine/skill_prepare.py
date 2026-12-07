"""Skill 1 - Chuẩn bị và hợp nhất dữ liệu."""
import json, re
from pathlib import Path
import numpy as np
import pandas as pd

TABLES = {
    "units": ["unit_id", "region"],
    "items": ["item_id", "category", "unit_cost_vnd", "list_price_vnd"],
    "parties": ["party_id", "unit_id", "channel", "segment"],
    "targets": ["month", "unit_id", "target_revenue_vnd"],
    "context": ["month", "region", "avg_temp_c", "holiday_flag", "competitor_promo_index"],
    "events": ["event_id", "record_id", "event_score"],
}
TABLE_KEYS = {  # cột bắt buộc theo bảng; cột còn lại trong TABLES là cột mềm (có thể thiếu nếu suy ra được)
    "units": ["unit_id", "region"], "items": ["item_id", "category"], "parties": ["party_id"],
    "targets": ["month", "unit_id", "target_revenue_vnd"], "context": ["month", "region"],
    "events": ["event_id", "record_id", "event_score"],
}
TABLE_KW = {  # canon: (từ khóa nhận, từ khóa loại trừ)
    "unit_id": (["unit", "branch", "store", "warehouse", "depot", "chi_nhanh", "don_vi", "kho"], ["region", "name", "ten"]),
    "region": (["region", "vung", "area", "zone", "khu_vuc", "mien"], ["id"]),
    "item_id": (["item", "product", "sku", "san_pham", "sp", "goods"], ["price", "cost", "category", "name", "ten"]),
    "category": (["category", "nhom", "group", "loai", "nganh"], ["id"]),
    "unit_cost_vnd": (["cost", "gia_von", "von"], []),
    "list_price_vnd": (["list", "price", "gia_niem_yet", "gia_ban", "don_gia"], ["cost", "von"]),
    "party_id": (["party", "dealer", "customer", "agent", "dai_ly", "khach", "client", "distributor"], ["name", "ten"]),
    "channel": (["channel", "kenh"], []),
    "segment": (["segment", "phan_khuc", "tier", "hang"], []),
    "month": (["month", "thang", "period", "ky"], []),
    "target_revenue_vnd": (["target", "ke_hoach", "chi_tieu", "plan", "muc_tieu"], []),
    "avg_temp_c": (["temp", "nhiet"], []),
    "holiday_flag": (["holiday", "le", "tet"], []),
    "competitor_promo_index": (["competitor", "promo", "doi_thu", "khuyen_mai"], []),
    "event_id": (["event_id", "evt"], ["record", "order"]),
    "record_id": (["record", "order", "transaction", "txn", "gd", "don", "invoice"], ["event_id"]),
    "event_score": (["score", "diem", "rating"], []),
}
OPTIONAL_SRC = {"src_channel": (["channel", "kenh"], []), "src_unit_cost": (["cost", "gia_von", "von"], [])}
CANON = ["record_id", "date", "party_id", "unit_id", "item_id", "quantity", "unit_price_vnd",
         "discount_rate", "lead_days", "status"]
STATUSES = ["COMPLETED", "RETURNED", "CANCELLED"]


class GateError(Exception):
    """Chốt kiểm tra thất bại: Agent phải dừng để con người xem xét."""


def read_csv(path):
    path = Path(path)
    if not path.exists():
        raise GateError(f"Thiếu tệp bắt buộc: {path.name}")
    try:
        return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise GateError(f"Không đọc được {path.name}: {exc}") from exc


def require(df, cols, name):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise GateError(f"{name} thiếu cột bắt buộc: {', '.join(missing)}")



SYN = {
    "record_id": ["record_id", "ma_gd", "ma_giao_dich", "ma_don", "ma_don_hang", "order_id", "transaction_id", "id"],
    "date": ["date", "ngay", "ngay_giao", "ngay_gd", "ngay_giao_dich", "order_date", "delivery_date"],
    "party_id": ["party_id", "ma_dai_ly", "dai_ly", "customer_id", "dealer_id", "ma_khach_hang", "ma_kh"],
    "unit_id": ["unit_id", "ma_chi_nhanh", "ma_don_vi", "chi_nhanh", "branch_id", "ma_kho", "store_id"],
    "item_id": ["item_id", "ma_sp", "ma_san_pham", "san_pham", "sku", "product_id"],
    "quantity": ["quantity", "so_luong", "sl", "qty"],
    "unit_price_vnd": ["unit_price_vnd", "don_gia", "gia", "unit_price", "price", "don_gia_vnd", "don_gia_nghin_vnd", "don_gia_nghin", "don_gia_k"],
    "discount_rate": ["discount_rate", "chiet_khau", "chiet_khau_pct", "chiet_khau_phan_tram", "discount", "discount_pct", "ck"],
    "lead_days": ["lead_days", "so_ngay_giao", "thoi_gian_giao", "lead_time", "lead_time_days", "so_ngay"],
    "status": ["status", "trang_thai", "tinh_trang", "state"],
}
STATUS_SYN = {
    "COMPLETED": ["completed", "complete", "done", "delivered", "hoan tat", "hoan thanh", "da giao", "thanh cong"],
    "RETURNED": ["returned", "return", "tra hang", "hang tra lai", "tra lai", "hoan hang", "tra"],
    "CANCELLED": ["cancelled", "canceled", "cancel", "huy", "da huy"],
}
KEYWORDS = {  # canon: (từ khóa nhận, từ khóa loại trừ)
    "date": (["date", "ngay", "time", "thoi_diem"], ["lead", "so"]),
    "party_id": (["dealer", "party", "customer", "agent", "distributor", "dai_ly", "khach", "client", "buyer"], ["channel"]),
    "unit_id": (["unit", "branch", "store", "warehouse", "depot", "chi_nhanh", "don_vi", "kho", "region_id"], ["price", "cost"]),
    "item_id": (["item", "product", "sku", "san_pham", "sp", "goods"], ["price", "cost", "category"]),
    "quantity": (["quantity", "qty", "so_luong", "sl", "volume", "units_sold"], []),
    "unit_price_vnd": (["price", "gia", "don_gia"], ["cost", "list", "von"]),
    "discount_rate": (["discount", "chiet_khau", "ck", "giam_gia", "rebate"], []),
    "lead_days": (["lead", "giao", "delivery", "transit"], ["date", "ngay_giao_dich"]),
    "status": (["status", "trang_thai", "tinh_trang", "state", "outcome"], []),
    "record_id": (["record", "order", "transaction", "txn", "gd", "don", "invoice", "id"], ["party", "unit", "item", "dealer", "branch", "product", "customer", "date"]),
}
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y"]


def _norm(t):
    import unicodedata, re
    t = unicodedata.normalize("NFD", str(t).strip().lower().replace("đ", "d"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")


def infer_rules(raw):
    """Tự suy ra ánh xạ cột, định dạng ngày, đơn vị giá/chiết khấu, trạng thái cho một nguồn giao dịch.
    Không điền giá trị thiếu; giá trị không nhận ra sẽ bị cách ly ở bước kiểm tra."""
    cols = {_norm(c): c for c in raw.columns}
    rename, miss, used = {}, [], set()
    # 1) khớp đúng tên đã biết
    for canon, names in SYN.items():
        hit = next((cols[n] for n in names if n in cols), None)
        if hit is not None:
            used.add(hit)
            if hit != canon:
                rename[hit] = canon
    # 2) khớp theo từ khóa trong tên cột, với các cột chưa dùng
    for canon in SYN:
        if canon in rename.values() or canon in used:
            continue
        keys, bad = KEYWORDS[canon]
        cand = [c for n, c in cols.items() if c not in used and any(k in n.split("_") or (len(k) > 3 and k in n) for k in keys)
                and not any(x in n.split("_") for x in bad)]
        if cand:
            used.add(cand[0])
            rename[cand[0]] = canon
        else:
            miss.append(canon)
    if miss:
        raise GateError(f"Không nhận ra cột: {', '.join(miss)}. Cột có trong tệp: {', '.join(raw.columns)}. "
                        "Hãy thêm schema_mapping.json để chỉ rõ cột nào là cột nào.")
    for canon, spec in OPTIONAL_SRC.items():
        hit = _find({_norm(c): c for c in raw.columns}, canon, spec, set(rename) | {c for c in raw.columns if c in rename.values()})
        if hit and hit not in rename:
            rename[hit] = canon
    inv = {v: k for k, v in rename.items()}
    col = lambda c: inv.get(c, c)
    dates = raw[col("date")].str.strip()
    dates = dates[dates != ""].head(2000)
    best = max(DATE_FORMATS, key=lambda f: pd.to_datetime(dates, format=f, errors="coerce").notna().sum())
    price_name = _norm(col("unit_price_vnd"))
    mult = 1000 if re.search(r"nghin|thousand|(^|_)k($|_)", price_name) else 1
    disc = pd.to_numeric(raw[col("discount_rate")], errors="coerce").dropna()
    div = 100 if len(disc) and (disc.quantile(0.9) > 1 or "pct" in _norm(col("discount_rate")) or "phan_tram" in _norm(col("discount_rate"))) else 1
    status_map = {}
    for v in raw[col("status")].str.strip().unique():
        n = _norm(v).replace("_", " ")
        for canon, names in STATUS_SYN.items():
            if n in names or v.upper() == canon:
                if v != canon:
                    status_map[v] = canon
    return {"rename": rename, "date_format": best, "price_multiplier": mult, "discount_divisor": div, "status_map": status_map}


def source_files(data_dir):
    files = sorted(f for f in Path(data_dir).glob("*.csv") if _norm(f.stem).startswith("source"))
    if not files:
        raise GateError("Không thấy tệp giao dịch nào có tên bắt đầu bằng 'source' (ví dụ source_A.csv)")
    return files


def _find(cols, canon, spec, used):
    keys, bad = spec
    exact = next((c for n, c in cols.items() if n == canon and c not in used), None)
    if exact:
        return exact
    for n, c in cols.items():
        toks = n.split("_")
        if c not in used and any(k in toks or (len(k) > 3 and k in n) for k in keys) and not any(x in toks for x in bad):
            return c
    return None


def canon_table(df, name):
    """Đưa tên cột của bảng tham chiếu về tên chuẩn; ghi nhận cột đã đổi tên."""
    cols = {_norm(c): c for c in df.columns}
    used, ren = set(), {}
    for canon in TABLES[name]:
        hit = _find(cols, canon, TABLE_KW[canon], used)
        if hit:
            used.add(hit)
            if hit != canon:
                ren[hit] = canon
    df = df.rename(columns=ren)
    for c in df.columns:
        if c.endswith("_id") or c in ("month",):
            df[c] = df[c].astype(str).str.strip()
            if c.endswith("_id"):
                df[c] = df[c].str.upper()
    return df, ren


def load_inputs(data_dir):
    data_dir = Path(data_dir)
    try:
        mapping = json.loads((data_dir / "schema_mapping.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        mapping = {}  # không có tệp ánh xạ: Agent tự suy ra từ tiêu đề cột
    for f in source_files(data_dir):
        if f.stem not in mapping:
            mapping[f.stem] = infer_rules(read_csv(f))
    tables, self_notes = {}, {}
    files = {_norm(f.stem): f for f in data_dir.glob("*.csv")}
    for name, cols in TABLES.items():
        if name not in files:
            raise GateError(f"Thiếu tệp bảng tham chiếu: {name}.csv")
        tables[name], ren = canon_table(read_csv(files[name]), name)
        self_notes[name] = ren
        require(tables[name], TABLE_KEYS[name], f"{name}.csv")
        for c in cols:
            if c not in tables[name].columns and name == "context":
                tables[name][c] = ""  # thiếu cột bối cảnh: giữ trống, không tự điền
    mapping["_table_renames"] = self_notes
    for name, key in [("units", ["unit_id"]), ("items", ["item_id"]), ("parties", ["party_id"]),
                      ("targets", ["month", "unit_id"]), ("context", ["month", "region"])]:
        if tables[name].duplicated(key).any():
            raise GateError(f"{name}.csv trùng khóa {key}: phép nối sẽ làm tăng dòng")
    return mapping, tables


def standardize(path, rules, source_name):
    """Đọc một nguồn giao dịch và đưa về lược đồ chuẩn; giữ dấu vết tệp/dòng."""
    raw = read_csv(path)
    rules = rules or infer_rules(raw)
    inverse = {v: k for k, v in rules.get("rename", {}).items()}
    require(raw, [inverse.get(c, c) for c in CANON], source_name)
    x = raw.rename(columns=rules.get("rename", {}))
    x = x[CANON + [c for c in OPTIONAL_SRC if c in x.columns]].copy()
    x = x.apply(lambda s: s.str.strip())
    x["source_file"] = source_name
    x["source_row"] = np.arange(2, len(x) + 2)  # dòng 1 là tiêu đề
    for c in ["record_id", "party_id", "unit_id", "item_id"]:
        x[c] = x[c].str.upper()
    date = pd.to_datetime(x["date"], format=rules["date_format"], errors="coerce")
    x["date_bad"] = x["date"].ne("") & date.isna()
    x["date"] = date.dt.strftime("%Y-%m-%d").fillna("")
    for c in ["quantity", "unit_price_vnd", "discount_rate", "lead_days"]:
        x[c] = pd.to_numeric(x[c], errors="coerce")
    x["unit_price_vnd"] = (x["unit_price_vnd"] * rules.get("price_multiplier", 1)).round(2)
    x["discount_rate"] = (x["discount_rate"] / rules.get("discount_divisor", 1)).round(4)
    x["status"] = x["status"].replace(rules.get("status_map", {}))
    return x


def validate(x, tables):
    """Trả về chuỗi lý do cách ly cho từng dòng (rỗng = hợp lệ). Không tự điền giá trị."""
    party_unit = (x["party_id"].map(tables["parties"].set_index("party_id")["unit_id"])
                  if "unit_id" in tables["parties"].columns else pd.Series(np.nan, index=x.index))
    checks = [
        (x.record_id.eq(""), "thiếu record_id"),
        (x.date.eq("") & ~x.date_bad, "thiếu ngày"),
        (x.date_bad, "ngày không đọc được"),
        (x.party_id.eq(""), "thiếu mã đại lý"),
        (x.party_id.ne("") & ~x.party_id.isin(tables["parties"].party_id), "mã đại lý không có trong danh mục"),
        (x.item_id.eq(""), "thiếu mã sản phẩm"),
        (x.item_id.ne("") & ~x.item_id.isin(tables["items"].item_id), "mã sản phẩm không có trong danh mục"),
        (~x.unit_id.isin(tables["units"].unit_id), "mã chi nhánh không hợp lệ"),
        (party_unit.notna() & x.unit_id.ne(party_unit), "chi nhánh không khớp danh mục đại lý"),
        (x.unit_price_vnd.isna(), "thiếu/sai đơn giá"),
        (x.unit_price_vnd.le(0), "đơn giá <= 0"),
        (x.quantity.isna() | x.quantity.le(0) | (x.quantity % 1).ne(0), "số lượng không hợp lệ"),
        (~x.discount_rate.between(0, 0.5), "chiết khấu ngoài [0; 0,5]"),
        (x.lead_days.isna() | x.lead_days.lt(0), "lead_days không hợp lệ"),
        (~x.status.isin(STATUSES), "trạng thái không hợp lệ"),
    ]
    reason = pd.Series("", index=x.index)
    for mask, text in checks:
        mask = mask.fillna(True).astype(bool)
        reason[mask] = reason[mask] + text + "; "
    return reason.str.rstrip("; ")


def split(x, tables):
    """Chia thành sạch / cách ly / bản dư. Trùng khóa khác giá trị -> cách ly."""
    x = x.reset_index(drop=True)
    reason = validate(x, tables)
    quarantine = x[reason.ne("")].assign(reason=reason[reason.ne("")])
    good = x[reason.eq("")]
    is_dup = good.duplicated(CANON, keep="first")
    first = good.drop_duplicates(CANON)[["record_id", "source_file", "source_row"]].set_index("record_id")
    first = first[~first.index.duplicated()]
    dups = good[is_dup].copy()
    # ép kiểu str: tập rỗng sau map() có kiểu float64, cộng chuỗi sẽ gây UFuncTypeError
    dups["reason"] = ("bản xuất lặp của " + dups.record_id.map(first.source_file).astype(str) + " dòng "
                      + dups.record_id.map(first.source_row).astype(str))
    rest = good[~is_dup]
    conflict = rest.duplicated("record_id", keep="first")
    quarantine = pd.concat([quarantine, rest[conflict].assign(reason="trùng khóa nhưng khác giá trị")])
    drop = ["date_bad"]
    return (rest[~conflict].drop(columns=drop).reset_index(drop=True),
            quarantine.drop(columns=drop).reset_index(drop=True), dups.drop(columns=drop).reset_index(drop=True))


def quality_report(raw, clean):
    """Chất lượng trước/sau theo từng cột chuẩn."""
    rows = []
    for c in CANON:
        before = raw[c].isna() | raw[c].astype(str).eq("")
        after = clean[c].isna() | clean[c].astype(str).eq("")
        rows.append({"cot": c, "kieu": "định lượng" if c in ("quantity", "unit_price_vnd", "discount_rate", "lead_days")
                     else ("thời gian" if c == "date" else "phân loại"),
                     "khuyet_truoc": int(before.sum()), "ty_le_truoc_pct": round(before.mean() * 100, 3),
                     "khuyet_sau": int(after.sum()), "gia_tri_khac_nhau_sau": int(clean[c].nunique())})
    return pd.DataFrame(rows)


def enrich(clean, tables):
    """Nối danh mục đúng khóa; events tổng hợp 1 dòng/record_id trước khi nối."""
    t = {k: v.copy() for k, v in tables.items()}
    ev = t["events"]
    ev["record_id"] = ev.record_id.str.strip().str.upper()
    ev["event_score"] = pd.to_numeric(ev.event_score, errors="coerce")
    ev = ev.drop_duplicates("event_id")
    agg = ev.groupby("record_id").agg(event_count=("event_id", "size"),
                                      event_score_mean=("event_score", "mean")).reset_index()
    notes = []
    if "channel" not in t["parties"].columns:
        if "src_channel" not in clean.columns:
            raise GateError("parties.csv không có cột kênh (channel) và giao dịch cũng không có")
        m = clean[clean.src_channel.fillna("") != ""].groupby("party_id").src_channel.agg(lambda v: v.mode().iat[0])
        t["parties"]["channel"] = t["parties"].party_id.map(m)
        notes.append("Kênh lấy từ cột channel trong giao dịch (giá trị phổ biến nhất của từng đại lý)")
    if "segment" not in t["parties"].columns:
        t["parties"]["segment"] = "N/A"
    if "unit_cost_vnd" not in t["items"].columns:
        if "src_unit_cost" not in clean.columns:
            raise GateError("items.csv không có giá vốn (unit_cost) và giao dịch cũng không có")
        m = pd.to_numeric(clean.src_unit_cost, errors="coerce").groupby(clean.item_id).median()
        t["items"]["unit_cost_vnd"] = t["items"].item_id.map(m)
        notes.append("Giá vốn lấy từ cột unit_cost trong giao dịch (trung vị từng sản phẩm)")
    if "list_price_vnd" not in t["items"].columns:
        raise GateError("items.csv thiếu giá niêm yết (list_price); Agent không tự điền giá thiếu")
    j = (clean.merge(t["items"][["item_id", "category", "unit_cost_vnd", "list_price_vnd"]], on="item_id",
                     how="left", validate="many_to_one")
         .merge(t["parties"][["party_id", "channel", "segment"]], on="party_id", how="left", validate="many_to_one")
         .merge(t["units"][["unit_id", "region"]], on="unit_id", how="left", validate="many_to_one")
         .merge(agg, on="record_id", how="left", validate="many_to_one"))
    j["month"] = j.date.str[:7]
    ctx = t["context"]
    for c in ["avg_temp_c", "holiday_flag", "competitor_promo_index"]:
        ctx[c] = pd.to_numeric(ctx[c], errors="coerce")
    j = j.merge(ctx, on=["month", "region"], how="left", validate="many_to_one")
    for c in ["unit_cost_vnd", "list_price_vnd"]:
        j[c] = pd.to_numeric(j[c], errors="raise")
    j["quarter"] = pd.to_datetime(j.date).dt.to_period("Q").astype(str)
    j["revenue"] = j.quantity * j.unit_price_vnd * (1 - j.discount_rate)
    j["cogs"] = j.quantity * j.unit_cost_vnd
    j["gross_profit"] = j.revenue - j.cogs
    j["lead_group"] = pd.cut(j.lead_days, [-1, 2, 4, 6, np.inf], labels=["1-2", "3-4", "5-6", ">=7"]).astype(str)
    before = float((clean.quantity * clean.unit_price_vnd * (1 - clean.discount_rate)).sum())
    check = {"dong_truoc_noi": len(clean), "dong_sau_noi": len(j), "doanh_thu_truoc_noi": before,
             "doanh_thu_sau_noi": float(j.revenue.sum())}
    if len(j) != len(clean) or abs(before - j.revenue.sum()) > 1:
        raise GateError(f"Phép nối làm sai lệch dữ liệu: {check}")
    check["ghi_chu"] = "; ".join(notes) or "Không phải suy ra cột nào từ giao dịch"
    return j, check


def run(data_dir, out_dir):
    mapping, tables = load_inputs(data_dir)
    parts = [standardize(f, mapping[f.stem], f.name) for f in source_files(data_dir)]
    raw = pd.concat(parts, ignore_index=True)
    clean, quarantine, dups = split(raw, tables)
    recon = {"dau_vao": len(raw), "sach": len(clean), "cach_ly": len(quarantine), "ban_du": len(dups)}
    if recon["dau_vao"] != recon["sach"] + recon["cach_ly"] + recon["ban_du"]:
        raise GateError(f"Đối soát số dòng thất bại: {recon}")
    if clean.empty:
        raise GateError("Không còn dòng sạch nào")
    data, join_check = enrich(clean, tables)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    clean.to_csv(out / "clean.csv", index=False, encoding="utf-8-sig")
    quarantine.to_csv(out / "quarantine.csv", index=False, encoding="utf-8-sig")
    dups.to_csv(out / "duplicates.csv", index=False, encoding="utf-8-sig")
    quality_report(raw, clean).to_csv(out / "quality_report.csv", index=False, encoding="utf-8-sig")
    reasons = quarantine.reason.str.split("; ").explode().value_counts().rename_axis("ly_do").reset_index(name="so_dong")
    reasons.to_csv(out / "quarantine_reasons.csv", index=False, encoding="utf-8-sig")
    return data, tables, {"reconciliation": recon, "join_check": join_check,
                          "quarantine_rate": recon["cach_ly"] / recon["dau_vao"]}
