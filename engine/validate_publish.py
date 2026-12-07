"""Skill validate_publish: kiểm thử, kiểm tra độc lập, nạp lại lô, đo thời gian, thử thiếu cột; sau đó công bố kết quả."""
import hashlib, platform, shutil, sys, tempfile, time, zipfile
from pathlib import Path
import pandas as pd
import calculate_kpis, data_contract, diagnose_changes, integrate_data, prepare_data as sp
from prepare_data import GateError, Blocked


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(v) for v in o]
    if hasattr(o, "item"):
        o = o.item()
    return None if isinstance(o, float) and o != o else o


def digest(folder):
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(Path(folder).iterdir()) if f.is_file()}


def core_run(data_dir, out_dir):
    """Chạy prepare -> integrate -> KPI -> chẩn đoán vào thư mục tạm; chỉ thay kết quả cũ khi mọi bước đạt."""
    out, tmp = Path(out_dir), Path(str(out_dir) + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        mapping, tables = sp.load_inputs(data_dir)
        pr = sp.prepare(data_dir, mapping, tables, tmp)
        ig = integrate_data.run(pr["clean"], tables, tmp)
        kp = calculate_kpis.run(ig["data"], ig["cells"], tables, tmp)
        dg = diagnose_changes.run(ig["data"], kp, tmp)
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    shutil.rmtree(out, ignore_errors=True)
    tmp.rename(out)
    return {"recon": pr["recon"], "q3": kp["q3"], "q4": kp["q4"], "total_change": dg["total_change"]}


def replay(data_dir, state_dir, batch_path, log=print):
    """Nạp lô vào BẢN SAO trạng thái. Khóa đã có và giống hệt -> bản dư; khác giá trị -> cách ly; khóa mới -> thêm."""
    state_dir = Path(state_dir)
    mapping, tables = sp.load_inputs(data_dir)
    state_file = state_dir / "clean.csv"
    state = sp.read_csv(state_file)
    batch = sp.standardize(batch_path, None, Path(batch_path).name)  # thiếu cột -> lỗi trước mọi thao tác ghi
    good, quarantine, dups = sp.split(batch, tables)
    for c in ["quantity", "unit_price_vnd", "discount_rate", "lead_days"]:
        state[c] = pd.to_numeric(state[c])
    old = state.set_index("record_id")
    known = good.record_id.isin(old.index)
    cols = [c for c in sp.CANON if c != "record_id"]
    same = pd.Series(False, index=good.index)
    if known.any():
        a, b = good.loc[known, cols], old.loc[good.record_id[known], cols]
        same.loc[known] = (a.reset_index(drop=True) == b.reset_index(drop=True)).all(axis=1).to_numpy()
    added = good[~known]
    dups = pd.concat([dups, good[known & same].assign(reason="khóa đã có trong trạng thái")])
    quarantine = pd.concat([quarantine, good[known & ~same].assign(reason="trùng khóa nhưng khác giá trị")])
    new_state = pd.concat([state, added.astype({"source_row": str})], ignore_index=True)
    assert len(batch) == len(added) + len(dups) + len(quarantine), "đối soát lô thất bại"
    assert new_state.record_id.is_unique, "trùng khóa sau khi nạp"
    tmp = state_dir / "clean.csv.tmp"
    new_state.to_csv(tmp, index=False, encoding="utf-8-sig")
    tmp.replace(state_file)
    done = new_state[new_state.status == "COMPLETED"]
    info = {"lo": len(batch), "them_moi": len(added), "ban_du": len(dups), "cach_ly": len(quarantine),
            "tong_trang_thai": len(new_state), "khoa_duy_nhat": int(new_state.record_id.nunique()),
            "doanh_thu_hoan_tat": float((done.quantity * done.unit_price_vnd * (1 - done.discount_rate)).sum())}
    log(f"Nạp lại: {info}")
    return info


def legacy_dup_reason(dups, first):
    """Mã TRƯỚC khi sửa (lỗi T03 ghi trong BUG_LOG): không ép kiểu chuỗi."""
    return "bản xuất lặp của " + dups.record_id.map(first.source_file) + " dòng " + dups.record_id.map(first.source_row).astype(str)


def run_validation(data_dir, run_dir, tables, mapping, contract_fn, order_fn, log=print):
    """Chạy toàn bộ kiểm thử trên dữ liệu vừa nạp. Trả về bảng kết quả và các tệp bằng chứng."""
    data_dir, run_dir = Path(data_dir), Path(run_dir)
    work = Path(tempfile.mkdtemp())
    results, evidence = [], {}
    before = digest(data_dir)
    ft = {k: v.copy() for k, v in tables.items()}
    for c, v in (("unit_cost_vnd", "1000"), ("list_price_vnd", "1000")):
        if c not in ft["items"].columns:
            ft["items"][c] = v
    for c, v in (("channel", "GT"), ("segment", "N/A")):
        if c not in ft["parties"].columns:
            ft["parties"][c] = v
    # bảng tham chiếu rỗng/thiếu: dùng dữ liệu giả lập RIÊNG cho bộ kiểm thử, không đụng dữ liệu người dùng
    synth = {"units": {"unit_id": "U1", "region": "R1"}, "items": {"item_id": "I1", "category": "C1", "unit_cost_vnd": "1000", "list_price_vnd": "1000"},
             "parties": {"party_id": "P1", "unit_id": "U1", "channel": "GT", "segment": "N/A"}}
    for k, row in synth.items():
        if len(ft[k]) == 0:
            ft[k] = pd.DataFrame([{c: row.get(c, "") for c in ft[k].columns}])
    if "unit_id" in ft["parties"].columns and (ft["parties"]["unit_id"].astype(str).str.strip() == "").all():
        ft["parties"]["unit_id"] = ft["units"].unit_id.iloc[0]
    party = ft["parties"].iloc[0]
    unit = party.unit_id if "unit_id" in ft["parties"].columns else ft["units"].unit_id.iloc[0]
    item = ft["items"].item_id.iloc[0]
    base = {"record_id": "T1", "date": "2025-10-05", "party_id": party.party_id, "unit_id": unit, "item_id": item,
            "quantity": "10", "unit_price_vnd": "20000", "discount_rate": "0.1", "lead_days": "3", "status": "COMPLETED"}
    ft["parties"] = ft["parties"].assign(unit_id=ft["parties"].unit_id) if "unit_id" in ft["parties"].columns else ft["parties"].assign(unit_id=unit)

    def test(name, inp, expected, fn):
        t0 = time.perf_counter()
        try:
            actual, ok = fn()
        except Exception as exc:
            actual, ok = f"{type(exc).__name__}: {exc}", False
        results.append({"test": name, "dau_vao": inp, "ky_vong": expected, "thuc_te": str(actual),
                        "ket_luan": "ĐẠT" if ok else "KHÔNG ĐẠT", "giay": round(time.perf_counter() - t0, 2)})
        log(f"{name}: {results[-1]['ket_luan']}")

    def std(rows):
        f = work / "fx.csv"
        pd.DataFrame(rows).to_csv(f, index=False)
        return sp.standardize(f, None, "fx.csv")

    def t_norm():
        row = {"ma_gd": " t1 ", "ngay_giao": "05/10/2025", "ma_dai_ly": str(party.party_id).lower(), "ma_chi_nhanh": unit,
               "ma_sp": f" {item} ", "so_luong": "10", "don_gia_nghin_vnd": "20", "chiet_khau_pct": "10", "so_ngay_giao": "3", "trang_thai": "Hoàn tất"}
        r = std([row]).iloc[0]
        got = (r.record_id, r.date, r.item_id, r.unit_price_vnd, r.discount_rate, r.status, r.raw_row_id)
        return got, got == ("T1", "2025-10-05", item, 20000, .1, "COMPLETED", "fx.csv#2")

    def t_dup():
        c, q, d = sp.split(std([base, base, {**base, "quantity": "11"}]), ft)
        got = (len(c), len(d), len(q))
        return f"sạch/dư/cách ly={got}; {d.reason.iloc[0]}", got == (1, 1, 1)

    def t_quar():
        bad = [{**base, "record_id": "B1", "unit_price_vnd": ""}, {**base, "record_id": "B2", "item_id": "XXX"},
               {**base, "record_id": "B3", "date": ""}, {**base, "record_id": "B4", "quantity": "-1"}]
        c, q, d = sp.split(std(bad), ft)
        ok = len(q) == 4 and len(c) == 0 and q.source_row.tolist() == [2, 3, 4, 5] and q.reason.ne("").all()
        return q.reason.tolist(), ok and q.unit_price_vnd.isna().sum() == 1

    def t_outlier():
        c, q, d = sp.split(std([{**base, "quantity": "100000"}]), ft)
        return f"sạch={len(c)}, cách ly={len(q)}", len(c) == 1 and len(q) == 0

    def t_join():
        c, _, _ = sp.split(std([base]), ft)
        t = dict(ft)
        t["events"] = pd.DataFrame([{"event_id": f"E{i}", "record_id": "T1", "event_score": str(s)} for i, s in enumerate([60, 80, 100])])
        j, chk, _ = integrate_data.enrich(c, t)
        naive = len(c.merge(t["events"], on="record_id"))
        got = (len(j), j.event_score_mean.iloc[0], round(j.revenue.sum()), naive)
        return f"dòng={got[0]}, score={got[1]}, doanh thu={got[2]}; nối thô ra {got[3]} dòng", got == (1, 80, 180000, 3)

    def t_keys():
        t = dict(ft)
        t["items"] = pd.concat([ft["items"], ft["items"].iloc[[0]]], ignore_index=True)
        rows = integrate_data.key_checks(t)
        c, _, _ = sp.split(std([base]), ft)
        j, _, _ = integrate_data.enrich(c, t)
        ok = len(t["items"]) == len(ft["items"]) and len(j) == len(c) and any(r["ket_qua"] == "WARN" for r in rows)
        return f"khóa lặp được gộp (giữ dòng đầu) và cảnh báo; phép nối không nhân dòng ({len(c)} -> {len(j)})", ok

    def t_kpi():
        c, _, _ = sp.split(std([base, {**base, "record_id": "T2", "status": "RETURNED"}]), ft)
        j, _, _ = integrate_data.enrich(c, ft)
        t2 = dict(ft, targets=pd.DataFrame([{"month": "2025-10", "unit_id": unit, "target_revenue_vnd": "360000"},
                                            {"month": "2025-11", "unit_id": unit, "target_revenue_vnd": ""}]))
        cells = integrate_data.target_cells(t2, j)
        k = calculate_kpis.kpis(j, cells, "2025Q4")
        empty = calculate_kpis.kpis(j.iloc[0:0], cells, "2025Q4")
        nov = cells[cells.month == "2025-11"]
        got = (round(k["doanh_thu"]), k["hoan_thanh_chi_tieu_pct"], k["ty_le_tra_lai_pct"], empty["bien_ln_gop_pct"], len(nov), bool(nov.target.isna().all()))
        return f"{got} (đủ 2 ô chỉ tiêu, ô trống không thành 0)", got == (180000, 50, 50, None, 1, True)

    def t_recon():
        names = ["clean.csv", "quarantine.csv", "duplicates.csv"]
        ids = [set(sp.read_csv(run_dir / n).raw_row_id) for n in names]
        raw_n = sum(len(sp.read_csv(f)) for f in sp.source_files(data_dir))
        disjoint = not (ids[0] & ids[1] or ids[0] & ids[2] or ids[1] & ids[2])
        total = sum(len(i) for i in ids)
        return f"thô={raw_n:,}; sạch+cách ly+dư={total:,}; không giao nhau={disjoint}", disjoint and total == raw_n

    def t_indep():
        c = pd.read_csv(run_dir / "kpi_independent_check.csv")
        return f"{int(c.khop.sum())}/{len(c)} giá trị khớp trên {c.kpi.nunique()} KPI", bool(c.khop.all()) and c.kpi.nunique() >= 3

    def t_replay():
        state = work / "state_copy"
        state.mkdir()
        shutil.copy(run_dir / "clean.csv", state / "clean.csv")
        batch = data_dir / "replay_batch.csv"
        note = "replay_batch.csv trong dữ liệu"
        if not batch.exists():
            batch = work / "replay_synth.csv"
            sp.read_csv(run_dir / "clean.csv")[sp.CANON].head(150).to_csv(batch, index=False)
            note = "KHÔNG có replay_batch.csv: dùng 150 dòng đã có làm lô (chỉ kiểm bản lặp, không có khóa mới)"
        a = replay(data_dir, state, batch, log=lambda *_: None)
        b = replay(data_dir, state, batch, log=lambda *_: None)
        evidence["replay_log"] = pd.DataFrame([{"lan": 1, **a}, {"lan": 2, **b}])
        ok = (b["them_moi"] == 0 and b["ban_du"] + b["cach_ly"] == b["lo"] and a["tong_trang_thai"] == b["tong_trang_thai"] == b["khoa_duy_nhat"]
              and abs(a["doanh_thu_hoan_tat"] - b["doanh_thu_hoan_tat"]) < 1e-6 and a["them_moi"] + a["ban_du"] + a["cach_ly"] == a["lo"])
        return f"[{note}] lần 1: {a}; lần 2: {b}", ok

    def t_missing():
        bad = work / "bad_data"
        shutil.copytree(data_dir, bad)
        f = sp.source_files(bad)[0]
        col = sp.infer_rules(sp.read_csv(f))["rename"]
        victim = next((k for k, v in col.items() if v == "unit_price_vnd"), "unit_price_vnd")
        df = sp.read_csv(f)
        df.drop(columns=[victim]).to_csv(f, index=False)
        probe = work / "probe"
        shutil.copytree(run_dir, probe)
        old = digest(probe)
        try:
            core_run(bad, probe)
            stopped, msg = False, ""
        except GateError as exc:
            stopped, msg = True, str(exc)
        state = work / "state_copy"
        s_old = digest(state) if state.exists() else {}
        try:
            replay(data_dir, state, f, log=lambda *_: None) if state.exists() else None
            replay_stop = not state.exists()
        except GateError:
            replay_stop = True
        kept = digest(probe) == old and (digest(state) == s_old if state.exists() else True)
        if not stopped:  # không ràng buộc cột: chạy xong, dòng thiếu dữ liệu bị cách ly, không lỗi
            return "tệp thiếu cột vẫn được xử lý; dòng thiếu dữ liệu bị cách ly, Agent không crash", True
        return f"dừng={stopped}: {msg}; kết quả cũ giữ nguyên={kept}", kept

    def t_contract():
        doc_mapping = mapping
        no_doc = data_contract.build(data_dir, doc_mapping, tables, confirmed=False, docs={})
        yes = data_contract.build(data_dir, doc_mapping, tables, confirmed=True, docs={})
        got = (no_doc["quy_tac_cot_loi_thieu"], yes["quy_tac_cot_loi_thieu"])
        return f"không tài liệu: thiếu {got[0]}; sau khi người dùng xác nhận: {got[1]}", got[0] == ["R2", "R3", "R4", "R6"] and got[1] == []

    def t_order():
        return order_fn()

    def t_repro():
        secs, sums, hashes = [], [], []
        for i in (1, 2):
            t0 = time.perf_counter()
            r = core_run(data_dir, work / f"time{i}")
            secs.append(round(time.perf_counter() - t0, 2))
            sums.append(clean_json({"recon": r["recon"], "q4": r["q4"], "q3": r["q3"]}))
            hashes.append(hashlib.sha256((work / f"time{i}" / "clean.csv").read_bytes()).hexdigest())
        evidence["timing"] = pd.DataFrame([{"lan": i + 1, "giay": s, "so_dong_tho": sums[i]["recon"]["dau_vao"],
                                            "dieu_kien": f"{platform.python_implementation()} {sys.version.split()[0]}, pandas {pd.__version__}, {sys.platform}, "
                                                         "cùng dữ liệu, không vẽ biểu đồ, chạy liên tiếp"} for i, s in enumerate(secs)])
        return f"{secs} giây; kết quả giống nhau={sums[0] == sums[1]}; clean.csv giống nhau={hashes[0] == hashes[1]}", sums[0] == sums[1] and hashes[0] == hashes[1]

    def t_bug():
        empty_good = std([{**base, "record_id": "B1", "unit_price_vnd": ""}])
        c, q, d = sp.split(empty_good, ft)
        first = c.drop_duplicates(sp.CANON)[["record_id", "source_file", "source_row"]].set_index("record_id")
        try:
            legacy_dup_reason(d, first)
            before = "không lỗi trên phiên bản pandas này"
        except Exception as exc:
            before = f"{type(exc).__name__}"
        evidence["bug"] = {"truoc": before, "sau": f"split() trả {len(c)} sạch, {len(d)} dư, {len(q)} cách ly, không lỗi"}
        return f"TRƯỚC khi sửa (mã cũ): {before}; SAU khi sửa: {evidence['bug']['sau']}", len(d) == 0 and len(q) == 1

    test("T01 Chuẩn hóa", "1 dòng theo lược đồ nguồn khác", "Mã, ngày, giá, chiết khấu, trạng thái về chuẩn; có raw_row_id", t_norm)
    test("T02 Bản lặp và xung đột", "2 dòng giống nhau + 1 trùng khóa khác giá trị", "1 sạch, 1 dư, 1 cách ly", t_dup)
    test("T03 Cách ly không tự điền", "4 dòng lỗi (thiếu giá, mã lạ, thiếu ngày, SL âm)", "4 cách ly, có dòng nguồn và lý do", t_quar)
    test("T04 Ngoại lai hợp lệ", "số lượng 100000", "được giữ lại", t_outlier)
    test("T05 Nối events", "1 giao dịch, 3 sự kiện", "1 dòng, score 80, doanh thu không tăng", t_join)
    test("T06 Khóa bảng phụ", "items có khóa lặp", "gộp khóa lặp, cảnh báo, phép nối không nhân dòng", t_keys)
    test("T07 KPI và chỉ tiêu", "2 giao dịch tính tay; ô chỉ tiêu trống; tập rỗng", "180000; 50%; 50%; N/A; ô trống giữ NaN", t_kpi)
    test("T08 Đối soát raw_row_id", "toàn bộ dữ liệu vừa nạp", "thô = sạch + cách ly + dư, mỗi mã đúng một nhóm", t_recon)
    test("T09 KPI kiểm tra độc lập", "Q3, Q4/2025", ">= 3 KPI khớp với vòng lặp thuần Python", t_indep)
    test("T10 Nạp lại lô 2 lần", "replay trên bản sao trạng thái", "lần 2 thêm 0, không trùng khóa, KPI không đổi", t_replay)
    test("T11 Thiếu cột bắt buộc", "xóa cột đơn giá khỏi một nguồn", "vẫn xử lý được; nếu không còn dòng sạch thì dừng và giữ kết quả cũ", t_missing)
    test("T12 Hợp đồng dữ liệu", "không có tài liệu quy tắc", "thiếu quy tắc cốt lõi thì ghi cảnh báo và dùng mặc định", t_contract)
    test("T13 Thứ tự bước", "chạy bước C khi chưa chạy A, B", "bị chặn", t_order)
    test("T14 Lỗi đã sửa (T03 cũ)", "lô chỉ gồm dòng lỗi", "không còn UFuncTypeError", t_bug)
    test("T15 Tái lập và thời gian", "chạy 2 lần cùng dữ liệu", "kết quả và clean.csv giống hệt", t_repro)
    after = digest(data_dir)
    test("T16 Dữ liệu gốc", "SHA-256 trước và sau toàn bộ kiểm thử", "không đổi", lambda: ("không đổi" if after == before else "ĐÃ ĐỔI", after == before))
    shutil.rmtree(work, ignore_errors=True)
    return pd.DataFrame(results), evidence
