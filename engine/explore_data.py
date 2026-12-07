"""Skill 2 - EDA Workflow 4 giai đoạn."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from prepare_data import GateError, Blocked


def describe(s):
    """Độ lệch chuẩn mẫu (ddof=1)."""
    q1, q3 = s.quantile(.25), s.quantile(.75)
    return {"n": int(s.count()), "mean": s.mean(), "median": s.median(), "std_mau_ddof1": s.std(ddof=1),
            "min": s.min(), "max": s.max(), "p25": q1, "p75": q3, "iqr": q3 - q1, "skewness": s.skew()}


def charts(data, done, out):
    from tipsvg import Tips, save as tsave
    out = Path(out)
    # 1. Phân phối doanh thu mỗi giao dịch
    tp = Tips()
    fig, ax = plt.subplots(figsize=(8, 4))
    cnt, edges, patches = ax.hist(np.log10(done.revenue), bins=60, color="#2a6f97")
    tot = cnt.sum()
    tp.bars(patches, [f"Doanh thu mỗi giao dịch khoảng {10 ** a:,.0f} đến {10 ** b:,.0f} VND\n{int(c):,} giao dịch ({c / tot:.1%} tổng)" for a, b, c in zip(edges[:-1], edges[1:], cnt)])
    mean_l = ax.axvline(np.log10(done.revenue.mean()), color="#d1495b", label="Trung bình (mean)")
    med_l = ax.axvline(np.log10(done.revenue.median()), color="#222", ls="--", label="Trung vị (median)")
    tp.tag(mean_l, f"Trung bình (mean): {done.revenue.mean():,.0f} VND mỗi giao dịch")
    tp.tag(med_l, f"Trung vị (median): {done.revenue.median():,.0f} VND mỗi giao dịch")
    ax.set(title="Phân phối doanh thu/giao dịch (COMPLETED)", xlabel="log10(VND)", ylabel="Số giao dịch")
    ax.legend()
    tsave(fig, out / "01_phan_phoi", tp)
    # 2. Xu hướng tháng
    m = done.groupby("month").revenue.sum() / 1e9
    ma = m.rolling(3).mean()
    tp = Tips()
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(m.index, m.values, marker="o", label="Doanh thu tháng")
    ax.plot(m.index, ma.values, ls="--", label="Trung bình động 3 tháng")
    tp.points(ax, list(m.index), m.values, [f"Tháng {i}\nDoanh thu: {v:,.2f} tỷ VND\nTrung bình động 3 tháng: " + ("chưa đủ 3 tháng" if w != w else f"{w:,.2f} tỷ VND") for i, v, w in zip(m.index, m.values, ma.values)])
    ax.tick_params(axis="x", rotation=60)
    ax.set(title="Xu hướng doanh thu tháng", ylabel="Tỷ VND")
    ax.legend()
    tsave(fig, out / "02_xu_huong", tp)
    # 3. So sánh nhóm Q3 và Q4
    tp = Tips()
    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    for ax, dim, title in zip(axes, ["region", "channel", "category"], ["Vùng", "Kênh", "Nhóm sản phẩm"]):
        t = done[done.quarter.isin(["2025Q3", "2025Q4"])].pivot_table(index=dim, columns="quarter", values="revenue", aggfunc="sum") / 1e9
        t.plot.barh(ax=ax)
        ax.set(title=title, xlabel="Tỷ VND", ylabel="")
        k = 0
        for qcol in t.columns:  # mỗi cột quý là một nhóm cột ngang theo thứ tự chỉ mục
            for name, v in zip(t.index, t[qcol].values):
                p = ax.patches[k]; k += 1
                tot = t[qcol].sum()
                tp.tag(p, f"{title}: {name}\n{qcol}: {v:,.2f} tỷ VND ({v / tot:.1%} tổng quý)")
    tsave(fig, out / "03_so_sanh_nhom", tp)
    # 4. lead_days và điểm sự kiện
    pair = done.dropna(subset=["lead_days", "event_score_mean"])
    keys = sorted(pair.lead_days.clip(upper=10).unique())
    groups = [pair.event_score_mean[pair.lead_days.clip(upper=10) == k] for k in keys]
    tp = Tips()
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.boxplot(groups)
    ax.set_xticks(range(1, len(keys) + 1), [str(int(k)) if k < 10 else ">=10" for k in keys])
    ax.set(title="Thời gian giao và điểm sự kiện", xlabel="lead_days (ngày)", ylabel="event_score_mean")
    for i, (k, g) in enumerate(zip(keys, groups), 1):
        if len(g):
            tp.band(ax, i - 0.4, i + 0.4, g.min(), g.max(),
                    f"Giao {'từ 10 ngày trở lên' if k >= 10 else f'{int(k)} ngày'}: {len(g):,} giao dịch\nĐiểm sự kiện trung vị {g.median():.1f}; trung bình {g.mean():.1f}\nTứ phân vị P25-P75: {g.quantile(.25):.1f} đến {g.quantile(.75):.1f}\nNhỏ nhất {g.min():.1f}, lớn nhất {g.max():.1f}")
    tsave(fig, out / "04_lead_vs_score", tp)


def run(data, out_dir):
    out = Path(out_dir)
    done = data[data.status == "COMPLETED"].copy()
    if len(done) < 30:
        raise GateError("Quá ít giao dịch COMPLETED để làm EDA (< 30)")
    stats = describe(done.revenue)
    pd.DataFrame([stats]).to_csv(out / "eda_revenue_stats.csv", index=False)
    pair = done.dropna(subset=["lead_days", "event_score_mean"])
    corr = {"so_cap": len(pair), "pearson": pair.lead_days.corr(pair.event_score_mean),
            "spearman": pair.lead_days.rank().corr(pair.event_score_mean.rank()),
            "chon": "Spearman",
            "ly_do": "lead_days là số nguyên rời rạc, lệch phải, nhiều hạng trùng; Spearman đo quan hệ đơn điệu và ít nhạy ngoại lai.",
            "gioi_han": "Hệ số không chứng minh nhân quả; không phản ánh quan hệ phi đơn điệu; bỏ giao dịch không có sự kiện."}
    q1, q3 = stats["p25"], stats["p75"]
    fence = q3 + 1.5 * (q3 - q1)
    done["median_dai_ly"] = done.groupby("party_id").quantity.transform("median")
    top = done[done.revenue > fence].nlargest(10, "revenue")[
        ["record_id", "source_file", "source_row", "date", "party_id", "segment", "category", "quantity",
         "median_dai_ly", "unit_price_vnd", "list_price_vnd", "discount_rate", "revenue"]].copy()
    top["gia_tren_niem_yet"] = top.unit_price_vnd / top.list_price_vnd
    top["ket_luan"] = np.where(top.gia_tren_niem_yet.between(.8, 1.2),
                               "Giữ lại: giá khớp niêm yết, giá trị lớn do số lượng; cần Bán hàng xác nhận đơn",
                               "Giữ lại nhưng cần kiểm tra đơn giá")
    top.to_csv(out / "outliers_top10.csv", index=False, encoding="utf-8-sig")
    structure = pd.DataFrame({"cot": data.columns, "dtype": data.dtypes.astype(str).values,
                              "khuyet_pct": (data.isna().mean() * 100).round(3).values})
    structure.to_csv(out / "eda_structure.csv", index=False, encoding="utf-8-sig")
    seg = (data[data.quarter.isin(["2025Q3", "2025Q4"])].groupby(["quarter", "segment"]).apply(
        lambda g: pd.Series({
            "doanh_thu": g.revenue[g.status == "COMPLETED"].sum(),
            "bien_ln_pct": g.gross_profit[g.status == "COMPLETED"].sum() / g.revenue[g.status == "COMPLETED"].sum() * 100,
            "chiet_khau_tb_pct": g.discount_rate[g.status == "COMPLETED"].mean() * 100,
            "ty_le_tra_pct": (g.status == "RETURNED").sum() / max((g.status != "CANCELLED").sum(), 1) * 100,
        }), include_groups=False)).reset_index()
    seg.to_csv(out / "eda_segment.csv", index=False, encoding="utf-8-sig")
    charts(data, done, out)
    return {"stats": stats, "correlation": corr, "outlier_fence": fence,
            "outlier_count": int((done.revenue > fence).sum()), "outliers_checked": top.head(2).to_dict("records"),
            "charts": sorted(f.name for f in out.glob("0*.png")),
            "outputs": ["eda_revenue_stats.csv", "eda_structure.csv", "eda_segment.csv", "outliers_top10.csv"] + sorted(f.name for f in out.glob("0*.png")) + sorted(f.name for f in out.glob("0*.svg"))}
