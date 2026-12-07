"""Biểu đồ cho bước E (KPI và chẩn đoán): xu hướng KPI, QoQ/YoY, driver tree, cầu doanh thu, cầu tỷ lệ trả, benchmark vùng."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

GREEN, RED, GREY, BLUE = "#2e7d4f", "#c0392b", "#9aa5a0", "#2f6fa8"
vnd_bn = lambda v: v / 1e9


from tipsvg import Tips, save as tsave


def _save(fig, out, name, tips):
    tsave(fig, Path(out) / name[:-4], tips)
    return name


def trend(out):
    q = pd.read_csv(Path(out) / "kpi_by_quarter.csv")
    x = q["quy"].astype(str)
    fig, ax = plt.subplots(2, 2, figsize=(11, 6.5))
    last = len(q) - 1
    tp = Tips()
    bars = ax[0, 0].bar(x, vnd_bn(q["doanh_thu"]), color=[GREEN if i < last - 0 else BLUE for i in range(len(q))])
    tp.bars(bars, [f"Quý {a}\nDoanh thu thuần: {b:,.0f} VND ({vnd_bn(b):,.2f} tỷ)\nLợi nhuận gộp: {c:,.0f} VND" for a, b, c in zip(x, q["doanh_thu"], q["loi_nhuan_gop"])])
    ax[0, 0].set_title("Doanh thu thuần (tỷ VND)")
    ax[0, 1].plot(x, q["bien_ln_gop_pct"], marker="o", color=GREEN)
    ax[0, 1].set_title("Biên lợi nhuận gộp (%)")
    ax[1, 0].plot(x, q["ty_le_tra_lai_pct"], marker="o", color=RED)
    ax[1, 0].set_title("Tỷ lệ trả lại (%)")
    ax[1, 1].plot(x, q["hoan_thanh_chi_tieu_pct"], marker="o", color=BLUE)
    ax[1, 1].axhline(100, color=GREY, ls="--", lw=1)
    ax[1, 1].set_title("Hoàn thành chỉ tiêu (%)")
    for a_, col, fmt_ in ((ax[0, 1], "bien_ln_gop_pct", "Biên lợi nhuận gộp: {:.2f}%"), (ax[1, 0], "ty_le_tra_lai_pct", "Tỷ lệ trả lại: {:.2f}%"), (ax[1, 1], "hoan_thanh_chi_tieu_pct", "Hoàn thành chỉ tiêu: {:.2f}%")):
        tp.points(a_, list(x), q[col].values, [f"Quý {n}\n" + fmt_.format(v) for n, v in zip(x, q[col].values)])
    for i, a in enumerate(ax.ravel()):
        a.tick_params(axis="x", rotation=30)
        a.grid(axis="y", alpha=.3)
    fig.suptitle("Xu hướng KPI theo quý (cột xanh dương/điểm cuối = quý so sánh)", y=1.0)
    return _save(fig, out, "05_kpi_xu_huong_quy.png", tp)


def compare(kp, out):
    rows = []
    for k, v in kp["compare"].items():
        a = v.get("QoQ_pct", v.get("QoQ_diem_pct"))
        b = v.get("YoY_pct", v.get("YoY_diem_pct"))
        unit = "%" if "QoQ_pct" in v else " điểm %"
        rows.append((k, a, b, unit))
    names = [r[0] + ("" if r[3] == "%" else " (điểm %)") for r in rows]
    qoq = [np.nan if r[1] is None else r[1] for r in rows]
    yoy = [np.nan if r[2] is None else r[2] for r in rows]
    y = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(10, 5.2))
    tp = Tips()
    b1 = ax.barh(y - .2, qoq, .4, label="QoQ (so Q3/2025)", color=GREEN)
    b2 = ax.barh(y + .2, yoy, .4, label="YoY (so Q4/2024)", color=BLUE)
    tp.bars(b1, [f"{n}\nQoQ (so với Q3/2025): {v:+.2f}{r[3]}" if v == v else f"{n}\nQoQ: không có dữ liệu" for n, v, r in zip(names, qoq, rows)])
    tp.bars(b2, [f"{n}\nYoY (so với Q4/2024): {v:+.2f}{r[3]}" if v == v else f"{n}\nYoY: không có dữ liệu" for n, v, r in zip(names, yoy, rows)])
    ax.axvline(0, color="black", lw=.8)
    ax.set_yticks(y); ax.set_yticklabels(names); ax.invert_yaxis()
    ax.set_title("Biến động KPI Q4/2025: QoQ và YoY")
    ax.legend(); ax.grid(axis="x", alpha=.3)
    return _save(fig, out, "06_kpi_qoq_yoy.png", tp)


def driver(out):
    t = pd.read_csv(Path(out) / "kpi_driver_tree.csv", encoding="utf-8-sig")
    cols = [c for c in t.columns if c != "chi_so"]
    a, b = cols[0], cols[-1]
    t = t.assign(pct=(t[b] - t[a]) / t[a].replace(0, np.nan) * 100)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    tp = Tips()
    bars = ax.barh(t["chi_so"], t["pct"], color=[GREEN if v >= 0 else RED for v in t["pct"].fillna(0)])
    tp.bars(bars, [f"{n}\n{a}: {va:,.2f}\n{b}: {vb:,.2f}\nThay đổi: " + (f"{p_:+.2f}%" if p_ == p_ else "không tính được") for n, va, vb, p_ in zip(t["chi_so"], t[a], t[b], t["pct"])])
    ax.axvline(0, color="black", lw=.8)
    ax.invert_yaxis()
    ax.set_title(f"KPI Driver Tree: % thay đổi của từng động lực ({a} → {b})")
    for i, v in enumerate(t["pct"]):
        if v == v:
            ax.text(v, i, f" {v:+.1f}%", va="center", ha="left" if v >= 0 else "right", fontsize=9)
    ax.grid(axis="x", alpha=.3)
    return _save(fig, out, "07_kpi_driver_tree.png", tp)


def waterfall(dg, out):
    """Cầu doanh thu: đóng góp của từng chiều vào biến động tổng; mỗi chiều tự khớp tổng."""
    br = pd.DataFrame(dg["revenue_bridge"])
    dims = list(dict.fromkeys(br["chieu"]))[:4]
    tp = Tips()
    fig, axes = plt.subplots(1, len(dims), figsize=(4.2 * len(dims), 4.8), squeeze=False)
    for ax, dname in zip(axes[0], dims):
        s = br[br["chieu"] == dname].sort_values("bien_dong")
        v = vnd_bn(s["bien_dong"]).tolist()
        cum = np.cumsum([0] + v[:-1])
        bars = ax.bar(s["nhom"], v, bottom=cum, color=[GREEN if x >= 0 else RED for x in v])
        tp.bars(bars, [f"{dname}: {r.nhom}\nQ3: {r['2025Q3']:,.0f} VND\nQ4: {r['2025Q4']:,.0f} VND\nBiến động: {r.bien_dong:,.0f} VND ({r.bien_dong_pct:+.2f}%)\nChiếm {r.dong_gop_pct_tong:.1f}% tổng biến động" for _, r in s.iterrows()])
        tot = ax.bar(["Tổng"], [sum(v)], color=GREY)
        tp.bars(tot, [f"Tổng biến động theo {dname.lower()}: {sum(v) * 1e9:,.0f} VND"])
        ax.set_title(f"Theo {dname.lower()}")
        ax.tick_params(axis="x", rotation=40)
        ax.axhline(0, color="black", lw=.6)
        ax.grid(axis="y", alpha=.3)
    axes[0][0].set_ylabel("tỷ VND")
    fig.suptitle(f"Cầu doanh thu Q3 → Q4: đóng góp vào biến động {vnd_bn(dg['total_change']):,.2f} tỷ VND (mỗi chiều tự khớp tổng)", y=1.0)
    return _save(fig, out, "08_cau_doanh_thu.png", tp)


def return_bridge(dg, out):
    br = pd.DataFrame(dg["return_bridge"])
    dims = list(dict.fromkeys(br["chieu"]))[:4]
    tp = Tips()
    fig, axes = plt.subplots(1, len(dims), figsize=(4.2 * len(dims), 4.6), squeeze=False)
    for ax, dname in zip(axes[0], dims):
        s = br[br["chieu"] == dname].sort_values("dong_gop_diem")
        bars = ax.barh(s["nhom"], s["dong_gop_diem"], color=[RED if x > 0 else GREEN for x in s["dong_gop_diem"]])
        tp.bars(bars, [f"{dname}: {r.nhom}\nTỷ lệ trả Q3: {r.ty_le_q3_pct:.2f}%, Q4: {r.ty_le_q4_pct:.2f}%\nĐóng góp vào thay đổi tỷ lệ chung: {r.dong_gop_diem:+.3f} điểm %\n(hiệu ứng tỷ lệ {r.hieu_ung_ty_le_diem:+.3f}, hiệu ứng cơ cấu {r.hieu_ung_co_cau_diem:+.3f})" for _, r in s.iterrows()])
        ax.axvline(0, color="black", lw=.6)
        ax.set_title(f"Theo {dname.lower()}")
        ax.grid(axis="x", alpha=.3)
    axes[0][0].set_xlabel("điểm %")
    fig.suptitle("Đóng góp vào thay đổi tỷ lệ trả lại (điểm %; đỏ = làm tỷ lệ trả tăng)", y=1.0)
    return _save(fig, out, "09_cau_ty_le_tra.png", tp)


def factors(dg, out):
    f = dg["factor_bridge"]
    names = {"so_giao_dich": "Số giao dịch", "san_luong_moi_giao_dich": "Sản lượng/giao dịch", "gia_thuan_va_co_cau": "Giá thuần & cơ cấu"}
    keys = [k for k in names if k in f]
    v = [vnd_bn(f[k]) for k in keys]
    cum = np.cumsum([0] + v[:-1])
    fig, ax = plt.subplots(figsize=(8, 4.6))
    tp = Tips()
    bars = ax.bar([names[k] for k in keys], v, bottom=cum, color=[GREEN if x >= 0 else RED for x in v])
    tp.bars(bars, [f"{names[k]}\nTác động lên doanh thu: {f[k]:,.0f} VND ({vnd_bn(f[k]):+,.2f} tỷ)" for k in keys])
    tot = ax.bar(["Tổng"], [sum(v)], color=GREY)
    tp.bars(tot, [f"Tổng biến động doanh thu: {sum(f[k] for k in keys):,.0f} VND"])
    ax.axhline(0, color="black", lw=.6)
    ax.set_ylabel("tỷ VND"); ax.set_title("Phân rã nhân tố của biến động doanh thu")
    ax.grid(axis="y", alpha=.3)
    return _save(fig, out, "10_phan_ra_nhan_to.png", tp)


def benchmark(out):
    b = pd.read_csv(Path(out) / "kpi_benchmark_region.csv", encoding="utf-8-sig")
    qs = sorted(b["quy"].unique())
    q3, q4 = qs[0], qs[-1]
    metrics = [("bien_ln_gop_pct", "Biên LN gộp (%)"), ("ty_le_tra_lai_pct", "Tỷ lệ trả lại (%)"), ("hoan_thanh_chi_tieu_pct", "Hoàn thành chỉ tiêu (%)")]
    tp = Tips()
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4))
    for ax, (m, title) in zip(axes, metrics):
        p = b.pivot(index="vung", columns="quy", values=m)
        x = np.arange(len(p))
        b3 = ax.bar(x - .2, p[q3], .4, label=q3, color=GREY)
        b4 = ax.bar(x + .2, p[q4], .4, label=q4, color=GREEN)
        tp.bars(b3, [f"{v_}\n{title} {q3}: {val:.2f}" for v_, val in zip(p.index, p[q3])])
        tp.bars(b4, [f"{v_}\n{title} {q4}: {val:.2f}\nSo với {q3}: {val - p.loc[v_, q3]:+.2f}" for v_, val in zip(p.index, p[q4])])
        ax.set_xticks(x); ax.set_xticklabels(p.index, rotation=25)
        ax.set_title(title); ax.grid(axis="y", alpha=.3); ax.legend()
    fig.suptitle("Benchmark theo vùng: quý trước và quý so sánh", y=1.0)
    return _save(fig, out, "11_benchmark_vung.png", tp)


def run(kp, dg, out):
    made, fails = [], []
    for name, fn in [("trend", lambda: trend(out)), ("compare", lambda: compare(kp, out)), ("driver", lambda: driver(out)), ("waterfall", lambda: waterfall(dg, out)),
                     ("return_bridge", lambda: return_bridge(dg, out)), ("factors", lambda: factors(dg, out)), ("benchmark", lambda: benchmark(out))]:
        try:
            made.append(fn())
        except Exception as exc:  # một biểu đồ lỗi không làm hỏng cả bước
            plt.close("all")
            fails.append(f"{name}: {type(exc).__name__}: {exc}")
    return made, fails
