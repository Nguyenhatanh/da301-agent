"""Agent điều phối: gọi 4 Skills theo thứ tự, kiểm tra chốt, quyết định đi tiếp hay dừng."""
import argparse, json, shutil, sys, time, zipfile
from datetime import datetime
from pathlib import Path
import pandas as pd
import report, skill_diagnose, skill_eda, skill_kpi, skill_prepare
from skill_prepare import GateError

REVIEW_LIMIT = 0.05  # tỷ lệ cách ly tối đa Agent tự đi tiếp


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(v) for v in o]
    if hasattr(o, "item"):
        o = o.item()
    return None if isinstance(o, float) and o != o else o


def run_pipeline(data_dir, out_dir, approve_review=False, log=print):
    """Ghi vào thư mục tạm; chỉ thay kết quả cũ khi mọi chốt đạt."""
    out, tmp = Path(out_dir), Path(str(out_dir) + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    trace, t0 = [], time.perf_counter()

    def gate(name, status, detail):
        entry = {"time": datetime.now().isoformat(timespec="seconds"), "gate": name, "status": status,
                 "detail": detail, "elapsed_s": round(time.perf_counter() - t0, 2)}
        trace.append(entry)
        log(f"[{status}] {name}: {detail}")

    result, stage = {"status": "STOPPED"}, "G1 Đầu vào, lược đồ, đối soát số dòng, phép nối"
    try:
        data, tables, prep = skill_prepare.run(data_dir, tmp)
        gate("G1 Lược đồ và đối soát số dòng", "PASS", json.dumps(prep["reconciliation"], ensure_ascii=False))
        gate("G2 Phép nối không tăng dòng/doanh thu", "PASS", f"{prep['join_check']['dong_sau_noi']} dòng")
        if prep["quarantine_rate"] > REVIEW_LIMIT and not approve_review:
            gate("G3 Tỷ lệ cách ly", "REVIEW", f"{prep['quarantine_rate']:.2%} > {REVIEW_LIMIT:.0%}: cần người duyệt")
            result["status"] = "NEEDS_REVIEW"
        else:
            note = " (người dùng đã duyệt)" if prep["quarantine_rate"] > REVIEW_LIMIT else ""
            gate("G3 Tỷ lệ cách ly", "PASS", f"{prep['quarantine_rate']:.2%}{note}")
            stage = "Skill EDA"
            eda = skill_eda.run(data, tmp)
            gate("G4 EDA đủ quan sát", "PASS", f"{eda['stats']['n']} giao dịch COMPLETED, {eda['correlation']['so_cap']} cặp tương quan")
            stage = "G5 KPI kiểm tra độc lập"
            kpi = skill_kpi.run(data, tables, tmp)
            gate(stage, "PASS", "12/12 giá trị khớp")
            stage = "G6 Đối soát đóng góp"
            diag = skill_diagnose.run(data, kpi, tmp)
            gate(stage, "PASS", f"4 chiều đều khớp biến động {diag['total_change']/1e9:+.3f} tỷ VND")
            gate("G7 Phê duyệt hành động", "REVIEW", "3 insight mức tin cậy Trung bình: người quản lý duyệt trước khi thực thi")
            result = {"status": "COMPLETED", "prepare": prep, "eda": eda, "kpi": kpi, "diagnosis": diag}
            data.to_csv(tmp / "analytic_table.csv", index=False, encoding="utf-8-sig")
    except GateError as exc:
        gate(stage, "STOP", str(exc))
        result["error"] = str(exc)
    except Exception as exc:  # lỗi ngoài dự kiến cũng phải dừng và giữ kết quả cũ
        gate(stage, "STOP", f"Lỗi không dự kiến {type(exc).__name__}: {exc}")
        result["error"] = str(exc)
    result["trace"] = trace
    result["seconds"] = round(time.perf_counter() - t0, 2)
    result = clean_json(result)
    if result["status"] == "COMPLETED":
        (tmp / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        report.write(result, tmp)
        pd.DataFrame(trace).to_csv(tmp / "run_log.csv", index=False, encoding="utf-8-sig")
        shutil.rmtree(out, ignore_errors=True)
        tmp.rename(out)
        with zipfile.ZipFile(str(out) + ".zip", "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(out.iterdir()):
                z.write(f, f.name)
    else:
        shutil.rmtree(tmp, ignore_errors=True)  # kết quả hợp lệ trước đó được giữ nguyên
    return result


def replay(data_dir, state_dir, batch_path, log=print):
    """Nạp lô vào BẢN SAO trạng thái. Khóa đã có + giống hệt -> bản dư; khác giá trị -> cách ly."""
    state_dir = Path(state_dir)
    mapping, tables = skill_prepare.load_inputs(data_dir)
    state_file = state_dir / "clean.csv"
    state = skill_prepare.read_csv(state_file)
    # Thiếu cột -> GateError phát sinh ở đây, trước mọi thao tác ghi
    batch = skill_prepare.standardize(batch_path, None, Path(batch_path).name)
    good, quarantine, dups = skill_prepare.split(batch, tables)
    for c in ["quantity", "unit_price_vnd", "discount_rate", "lead_days"]:
        state[c] = pd.to_numeric(state[c])
    old = state.set_index("record_id")
    known = good.record_id.isin(old.index)
    cols = [c for c in skill_prepare.CANON if c != "record_id"]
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
    info = {"lo": len(batch), "them_moi": len(added), "ban_du": len(dups), "cach_ly": len(quarantine),
            "tong_trang_thai": len(new_state), "khoa_duy_nhat": int(new_state.record_id.nunique())}
    log(f"Nạp lại: {info}")
    return info


def find_data(root):
    """Thư mục chứa tệp giao dịch (source*.csv) và đủ 6 bảng tham chiếu."""
    for d in sorted({f.parent for f in Path(root).rglob("*.csv") if "__MACOSX" not in f.parts}):
        names = {skill_prepare._norm(f.stem) for f in d.glob("*.csv")}
        if any(n.startswith("source") for n in names) and set(skill_prepare.TABLES) <= names:
            return d
    raise GateError("Không tìm thấy thư mục có tệp source*.csv cùng units, items, parties, targets, context, events")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Data Analytics Agent - DA301 Đề 03")
    ap.add_argument("data_dir")
    ap.add_argument("--out", default="outputs/run")
    ap.add_argument("--approve", action="store_true", help="duyệt khi chốt REVIEW chặn")
    args = ap.parse_args()
    res = run_pipeline(args.data_dir, args.out, args.approve)
    sys.exit(0 if res["status"] == "COMPLETED" else 1)
