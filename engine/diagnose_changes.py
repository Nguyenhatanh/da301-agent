"""Skill 4 - Phân tích chẩn đoán: phân rã, ma trận loại trừ, F-C-A-I."""
from pathlib import Path
import pandas as pd
from prepare_data import GateError, Blocked

Q0, Q1 = "2025Q3", "2025Q4"
DIMS = {"region": "Vùng", "channel": "Kênh", "category": "Nhóm sản phẩm", "segment": "Phân khúc"}


def revenue_bridge(data, dim):
    done = data[(data.status == "COMPLETED") & data.quarter.isin([Q0, Q1])]
    t = done.pivot_table(index=dim, columns="quarter", values="revenue", aggfunc="sum", fill_value=0)
    t["bien_dong"] = t[Q1] - t[Q0]
    total = t.bien_dong.sum()
    t["bien_dong_pct"] = t.bien_dong / t[Q0].replace(0, float("nan")) * 100
    t["dong_gop_pct_tong"] = t.bien_dong / total * 100 if total else float("nan")
    return t.sort_values("bien_dong").rename_axis("nhom").reset_index().assign(chieu=DIMS[dim])


def return_bridge(data, dim):
    """Thay đổi tỷ lệ trả = hiệu ứng tỷ lệ (trong nhóm) + hiệu ứng cơ cấu (tỷ trọng nhóm)."""
    d = data[(data.status != "CANCELLED") & data.quarter.isin([Q0, Q1])].assign(r=lambda x: x.status.eq("RETURNED"))
    g = d.groupby([dim, "quarter"]).r.agg(["sum", "size"]).unstack(fill_value=0)
    n0, n1, k0, k1 = g[("size", Q0)], g[("size", Q1)], g[("sum", Q0)], g[("sum", Q1)]
    w0, w1 = n0 / n0.sum(), n1 / n1.sum()
    p0, p1 = (k0 / n0.where(n0 > 0)).fillna(0), (k1 / n1.where(n1 > 0)).fillna(0)
    base = k0.sum() / n0.sum()
    t = pd.DataFrame({"ty_le_q3_pct": p0 * 100, "ty_le_q4_pct": p1 * 100, "mau_q3": n0, "mau_q4": n1,
                      "hieu_ung_ty_le_diem": w1 * (p1 - p0) * 100, "hieu_ung_co_cau_diem": (w1 - w0) * (p0 - base) * 100})
    t["dong_gop_diem"] = t.hieu_ung_ty_le_diem + t.hieu_ung_co_cau_diem
    actual = (k1.sum() / n1.sum() - base) * 100
    if abs(t.dong_gop_diem.sum() - actual) > 1e-8:
        raise GateError(f"Phân rã tỷ lệ trả theo {dim} không khớp tổng")
    return t.sort_values("dong_gop_diem", ascending=False).rename_axis("nhom").reset_index().assign(chieu=DIMS[dim])


def factor_bridge(k):
    """Thay thế liên hoàn: Doanh thu = Số GD x SP/GD x Giá thuần. Tổng 3 hiệu ứng = biến động."""
    a, b = k["driver_tree"][Q0], k["driver_tree"][Q1]
    n0, n1, s0, s1, p0, p1 = (a["so_giao_dich"], b["so_giao_dich"], a["sp_moi_giao_dich"], b["sp_moi_giao_dich"],
                              a["gia_thuan_bq"], b["gia_thuan_bq"])
    return {"so_giao_dich": (n1 - n0) * s0 * p0, "san_luong_moi_giao_dich": n1 * (s1 - s0) * p0,
            "gia_thuan_va_co_cau": n1 * s1 * (p1 - p0)}


def two_period(data):
    d = data[data.quarter.isin([Q0, Q1])]
    c = d[d.status == "COMPLETED"]
    f = lambda s: (s.get(Q0), s.get(Q1))
    return {
        "gia_so_niem_yet_pct": f((c.unit_price_vnd / c.list_price_vnd - 1).groupby(c.quarter).mean() * 100),
        "chiet_khau_pct": f(c.groupby("quarter").discount_rate.mean() * 100),
        "so_giao_dich": f(c.groupby("quarter").size()),
        "sp_moi_gd": f(c.groupby("quarter").quantity.mean()),
        "lead_days": f(d.groupby("quarter").lead_days.mean()),
        "doi_thu_km": f(d.groupby("quarter").competitor_promo_index.mean()),
        "ngay_le": f(d.groupby("quarter").holiday_flag.mean()),
        "nhiet_do": f(d.groupby("quarter").avg_temp_c.mean()),
    }


def elimination_matrix(data, kpi, fb):
    m, total = two_period(data), kpi["q4"]["doanh_thu"] - kpi["q3"]["doanh_thu"]
    share = lambda v: v / total * 100 if total else 0
    rows = []

    def add(h, metric, evidence, verdict):
        a, b = m[metric]
        rows.append({"gia_thuyet": h, "chi_so": metric, "q3": a, "q4": b, "bang_chung": evidence, "ket_luan": verdict})

    for h, metric, key in [("Số giao dịch hoàn tất giảm", "so_giao_dich", "so_giao_dich"),
                           ("Sản lượng mỗi giao dịch giảm", "sp_moi_gd", "san_luong_moi_giao_dich")]:
        s = share(fb[key])
        add(h, metric, f"Hiệu ứng {fb[key]/1e9:.3f} tỷ VND = {s:.0f}% biến động",
            "Xác nhận (phân rã toán học)" if s >= 25 else "Bác bỏ (không cùng chiều hoặc < 25%)")
    a, b = m["gia_so_niem_yet_pct"]
    add("Đơn giá bán thay đổi so niêm yết", "gia_so_niem_yet_pct", f"Lệch {b-a:+.2f} điểm %",
        "Bác bỏ (< 1 điểm %)" if abs(b - a) < 1 else "Cần kiểm tra thêm")
    a, b = m["chiet_khau_pct"]
    cost = ((data.quarter == Q1) & (data.status == "COMPLETED"))
    impact = float((data[cost].quantity * data[cost].unit_price_vnd).sum() * (b - a) / 100)
    add("Chiết khấu tăng làm giảm doanh thu thuần", "chiet_khau_pct",
        f"{b-a:+.2f} điểm %, tương đương khoảng {impact/1e9:.3f} tỷ VND nếu giữ nguyên sản lượng",
        "Xác nhận (tác động giá thuần)" if b - a >= .5 else "Bác bỏ")
    for h, metric, unit, th in [("Thời gian giao kéo dài", "lead_days", "ngày", .25),
                                ("Đối thủ tăng khuyến mãi", "doi_thu_km", "điểm chỉ số", .01),
                                ("Mùa lễ khác nhau", "ngay_le", "tỷ lệ", .1),
                                ("Thời tiết thay đổi", "nhiet_do", "°C", 1.0)]:
        a, b = m[metric]
        add(h, metric, f"Thay đổi {b-a:+.3f} {unit}",
            "Chưa đủ bằng chứng (có thay đổi, chưa chứng minh tác động)" if abs(b - a) >= th else "Bác bỏ (thay đổi nhỏ)")
    return pd.DataFrame(rows)


def hypotheses(data):
    d = data[data.quarter.isin([Q0, Q1])]
    # H1: chiết khấu tăng ở một kênh, kéo biên lợi nhuận giảm
    c = d[d.status == "COMPLETED"]
    h1 = c.groupby(["channel", "quarter"]).agg(ck=("discount_rate", "mean"), rev=("revenue", "sum"),
                                               gp=("gross_profit", "sum"), n=("record_id", "size")).reset_index()
    h1["ck_pct"], h1["bien_pct"] = h1.ck * 100, h1.gp / h1.rev * 100
    # H2: tỷ lệ trả tăng theo nhóm sản phẩm ngay cả khi cố định nhóm thời gian giao
    r = d[d.status != "CANCELLED"].assign(r=lambda x: x.status.eq("RETURNED"))
    h2 = r.groupby(["category", "lead_group", "quarter"]).r.agg(["mean", "size"]).reset_index()
    h2["ty_le_pct"] = h2["mean"] * 100
    return h1.drop(columns="ck"), h2.drop(columns="mean")


def return_compare(data):
    d = data[(data.status != "CANCELLED") & data.quarter.isin([Q0, Q1])].assign(r=lambda x: x.status.eq("RETURNED"))
    out = []
    for dim in ["category", "lead_group"]:
        g = d.groupby([dim, "quarter"]).r.agg(so_tra="sum", mau="size").reset_index().rename(columns={dim: "nhom"})
        out.append(g.assign(chieu=dim))
    t = pd.concat(out)
    t["ty_le_pct"] = t.so_tra / t.mau * 100
    return t


def insights(data, kpi, rev, ret, h1, h2):
    q3, q4 = kpi["q3"], kpi["q4"]
    delta = q4["doanh_thu"] - q3["doanh_thu"]
    sign = 1 if delta >= 0 else -1
    pool = rev[rev.bien_dong * sign > 0]
    lead = pool.loc[pool.groupby("chieu").bien_dong.apply(lambda s: s.abs().idxmax())]
    top = lead.loc[lead.bien_dong.abs().idxmax()]
    reg = lead[lead.chieu == "Vùng"].iloc[0]
    cat = ret[ret.chieu == "Nhóm sản phẩm"].iloc[0]
    sub = data[(data.category == cat.nhom) & (data.quarter == Q1) & (data.status != "CANCELLED")]
    avoid = max(0, (cat.ty_le_q4_pct - cat.ty_le_q3_pct) / 100 * len(sub))
    avg = float(sub.revenue[sub.status == "RETURNED"].mean()) if (sub.status == "RETURNED").any() else 0
    strata = h2[h2.category == cat.nhom].pivot_table(index="lead_group", columns="quarter", values="ty_le_pct")
    up = int((strata[Q1] > strata[Q0]).sum())
    ch = h1.pivot_table(index="channel", columns="quarter", values="ck_pct")
    cname = (ch[Q1] - ch[Q0]).idxmax()
    mg = h1[h1.channel == cname].set_index("quarter")
    save_ck = float(mg.loc[Q1, "rev"] / (1 - mg.loc[Q1, "ck_pct"] / 100) * (ch.loc[cname, Q1] - ch.loc[cname, Q0]) / 100)
    return [
        {"tieu_de": "Biến động doanh thu Q3→Q4",
         "finding": f"Doanh thu {q3['doanh_thu']/1e9:.2f} → {q4['doanh_thu']/1e9:.2f} tỷ VND ({delta/1e9:+.2f} tỷ). "
                    f"Nhóm đóng góp lớn nhất: {top.chieu} '{top.nhom}' {top.bien_dong/1e9:+.2f} tỷ. "
                    f"Vùng đóng góp lớn nhất: '{reg.nhom}' {reg.bien_dong/1e9:+.2f} tỷ ({reg.dong_gop_pct_tong:.0f}% biến động ròng).",
         "cause": "Phân rã cho biết nơi biến động xảy ra, chưa chứng minh nguyên nhân. Xem ma trận loại trừ cho số giao dịch, sản lượng và giá thuần.",
         "action": f"Giám sát Bán hàng vùng {reg.nhom} rà soát đại lý giảm sản lượng, lập kế hoạch viếng thăm trong 4 tuần; thử trên 1 chi nhánh trước.",
         "impact": f"Kịch bản: thu hồi 25-50% phần giảm của vùng ≈ {abs(reg.bien_dong)*.25/1e9:.2f}-{abs(reg.bien_dong)*.5/1e9:.2f} tỷ VND/quý (giả định, chưa kiểm chứng).",
         "kpi_theo_doi": "Doanh thu, số đại lý hoạt động, drop size, tỷ lệ hoàn thành chỉ tiêu", "doi_tuong": f"Đại lý vùng {reg.nhom}",
         "gioi_han": "Không có dữ liệu tồn kho, viếng thăm, giá đối thủ.", "tin_cay": "Trung bình"},
        {"tieu_de": f"Trả hàng tăng ở nhóm {cat.nhom}",
         "finding": f"Tỷ lệ trả toàn bộ {q3['ty_le_tra_lai_pct']:.2f}% → {q4['ty_le_tra_lai_pct']:.2f}%. {cat.nhom}: {cat.ty_le_q3_pct:.2f}% → {cat.ty_le_q4_pct:.2f}% "
                    f"(n={int(cat.mau_q3)}/{int(cat.mau_q4)}), đóng góp {cat.dong_gop_diem:+.2f} điểm %.",
         "cause": f"Cố định nhóm thời gian giao, tỷ lệ trả của {cat.nhom} vẫn tăng ở {up}/{len(strata)} nhóm. Điều này không đủ để kết luận giao chậm gây trả hàng; "
                  "nguyên nhân (hạn dùng, bảo quản, lô sản xuất) chưa có dữ liệu.",
         "action": f"Phòng Chất lượng phối hợp Bán hàng ghi mã lý do trả và lô/hạn dùng cho mọi đơn {cat.nhom} trong 6 tuần; kiểm tra chuỗi lạnh ở chi nhánh có tỷ lệ cao.",
         "impact": f"Nếu đưa tỷ lệ về mức Q3: tránh khoảng {avoid:.0f} giao dịch trả/quý ≈ {avoid*avg/1e6:.0f} triệu VND (ước tính).",
         "kpi_theo_doi": "Tỷ lệ giao dịch trả lại theo nhóm và chi nhánh", "doi_tuong": f"Đại lý nhận hàng {cat.nhom}",
         "gioi_han": "Không có lý do trả hàng; mẫu theo tầng nhỏ hơn mẫu tổng.", "tin_cay": "Trung bình"},
        {"tieu_de": f"Chiết khấu tăng mạnh nhất ở kênh {cname}",
         "finding": f"Chiết khấu bình quân {cname}: {ch.loc[cname, Q0]:.2f}% → {ch.loc[cname, Q1]:.2f}%; biên gộp {mg.loc[Q0, 'bien_pct']:.2f}% → {mg.loc[Q1, 'bien_pct']:.2f}%.",
         "cause": "Chiết khấu cao hơn trực tiếp làm giảm giá thuần và biên gộp (quan hệ công thức). Chưa biết chiết khấu có tạo thêm sản lượng hay không.",
         "action": f"Tài chính đặt ngưỡng duyệt chiết khấu cho kênh {cname}; A/B test 4 tuần giữa hai nhóm đại lý tương đồng.",
         "impact": f"Đưa chiết khấu về mức Q3 tương đương tối đa {save_ck/1e6:.0f} triệu VND doanh thu thuần/quý nếu sản lượng không đổi.",
         "kpi_theo_doi": "Biên gộp, chiết khấu bình quân, sản lượng theo đại lý", "doi_tuong": f"Chương trình phân phối kênh {cname}",
         "gioi_han": "Giả định sản lượng không phản ứng với chiết khấu.", "tin_cay": "Trung bình"},
    ]


def verdicts(data, h1, h2):
    """Kết luận từng giả thuyết theo số liệu, gồm cả trường hợp không ủng hộ."""
    ch = h1.pivot_table(index="channel", columns="quarter", values=["ck_pct", "bien_pct"])
    dck = (ch["ck_pct"][Q1] - ch["ck_pct"][Q0])
    cname = dck.idxmax()
    dm = ch["bien_pct"].loc[cname, Q1] - ch["bien_pct"].loc[cname, Q0]
    v1 = "ỦNG HỘ" if dck[cname] > 0 and dm < 0 else "KHÔNG ỦNG HỘ"
    rb = h2[h2.quarter.isin([Q0, Q1])].pivot_table(index=["category", "lead_group"], columns="quarter", values="ty_le_pct").dropna()
    up = (rb[Q1] > rb[Q0]).groupby(level="category").agg(["sum", "size"])
    cat = (rb[Q1] - rb[Q0]).groupby(level="category").mean().idxmax()
    n_up, n_all = int(up.loc[cat, "sum"]), int(up.loc[cat, "size"])
    v2 = "ỦNG HỘ" if n_up * 2 > n_all else "KHÔNG ỦNG HỘ"
    return [{"gia_thuyet": "H1: chiết khấu tăng ở một kênh làm giảm biên gộp", "doi_tuong": f"kênh {cname}",
             "bang_chung": f"chiết khấu {dck[cname]:+.2f} điểm %, biên gộp {dm:+.2f} điểm %", "ket_luan": v1},
            {"gia_thuyet": "H2: tỷ lệ trả tăng ở một nhóm sản phẩm ngay cả khi cố định nhóm thời gian giao", "doi_tuong": f"nhóm {cat}",
             "bang_chung": f"tỷ lệ trả tăng ở {n_up}/{n_all} nhóm thời gian giao", "ket_luan": v2}]


def run(data, kpi, out_dir):
    out = Path(out_dir)
    rev = pd.concat([revenue_bridge(data, d) for d in DIMS], ignore_index=True)
    total = kpi["q4"]["doanh_thu"] - kpi["q3"]["doanh_thu"]
    recon = rev.groupby("chieu").bien_dong.sum()
    if (recon - total).abs().max() > 1:
        raise GateError("Tổng đóng góp theo chiều không khớp biến động tổng")
    ret = pd.concat([return_bridge(data, d) for d in DIMS], ignore_index=True)
    fb = factor_bridge(kpi)
    matrix = elimination_matrix(data, kpi, fb)
    h1, h2 = hypotheses(data)
    for name, t in [("contribution_revenue", rev), ("contribution_return", ret), ("elimination_matrix", matrix),
                    ("hypothesis_discount_channel", h1), ("hypothesis_return_lead", h2),
                    ("return_compare", return_compare(data))]:
        t.to_csv(out / f"{name}.csv", index=False, encoding="utf-8-sig")
    vd = verdicts(data, h1, h2)
    pd.DataFrame(vd).to_csv(out / "hypothesis_verdicts.csv", index=False, encoding="utf-8-sig")
    ins = insights(data, kpi, rev, ret, h1, h2)
    actions = [{"hanh_dong": f"Hành động {i}", "tu_insight": x["tieu_de"], "doi_tuong": x["doi_tuong"], "cach_lam": x["action"],
                "kpi_theo_doi": x["kpi_theo_doi"], "gioi_han": x["gioi_han"], "muc_tieu_tac_dong": x["impact"]}
               for i, x in enumerate(ins[1:], 1)]
    return {"hypothesis_verdicts": vd, "actions": actions,
            "outputs": ["contribution_revenue.csv", "contribution_return.csv", "elimination_matrix.csv", "hypothesis_discount_channel.csv",
                        "hypothesis_return_lead.csv", "return_compare.csv", "hypothesis_verdicts.csv"],
            "total_change": total, "reconciliation_by_dim": recon.to_dict(), "factor_bridge": fb,
            "matrix": matrix.to_dict("records"), "revenue_bridge": rev.to_dict("records"),
            "return_bridge": ret.to_dict("records"), "insights": ins}
