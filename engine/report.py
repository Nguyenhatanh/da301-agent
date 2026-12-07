"""Sinh báo cáo HTML tự chứa (biểu đồ nhúng base64)."""
import base64, html
from pathlib import Path
import pandas as pd

def fmt(v):
    if v is None or (isinstance(v, float) and v != v):
        return "N/A"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.3f}".rstrip("0").rstrip(".")
    return html.escape(str(v))


def _raw(v):
    if v is None or (isinstance(v, float) and v != v):
        return "N/A"
    return f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else (f"{v:,.6f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v))


def table(rows):
    if not rows:
        return "<p>Không có dữ liệu.</p>"
    from coldesc import tip
    cols = list(rows[0])
    head = "".join(f"<th data-tip=\"{html.escape(c + chr(10) + tip(c), quote=True)}\">{html.escape(c)}</th>" for c in cols)

    def cell(r, c):
        label = f"{cols[0]}: {_raw(r.get(cols[0]))}" if c != cols[0] else ""
        t = f"{c}" + (f" ({tip(c)})" if tip(c) else "") + f"\nGiá trị: {_raw(r.get(c))}" + (f"\nDòng: {label}" if label else "")
        return f"<td data-tip=\"{html.escape(t, quote=True)}\">{fmt(r.get(c))}</td>"
    body = "".join("<tr>" + "".join(cell(r, c) for c in cols) + "</tr>" for r in rows)
    return f"<div class='scroll'><table><tr>{head}</tr>{body}</table></div>"


def fmt3(v):
    try:
        return 'n/a' if v is None or v != v else f'{v:.3f}'
    except TypeError:
        return 'n/a'


def write(res, out):
    out = Path(out)
    p, e, k, d = res["prepare"], res["eda"], res["kpi"], res["diagnosis"]
    s = e["stats"]
    def img(n):
        sv = out / n.replace(".png", ".svg")
        if sv.exists():
            return f"<div class='chart'>{sv.read_text(encoding='utf-8')}</div>"
        return f"<img src='data:image/png;base64,{base64.b64encode((out / n).read_bytes()).decode()}' alt='{n}'>"
    kimg = lambda n: img(n) if (out / n).exists() else ""
    kpi_rows = k["definitions"]
    cmp_rows = [{"KPI": key, **v} for key, v in k["compare"].items()]
    meaning = [
        f"n = {s['n']:,} giao dịch COMPLETED (mỗi dòng = giao một sản phẩm), toàn kỳ.",
        f"Mean {s['mean']:,.0f} VND so với median {s['median']:,.0f} VND ({s['mean']/s['median']:.1f} lần): skewness {s['skewness']:.1f} ({'lệch phải, ít đơn rất lớn kéo mean lên' if s['skewness'] > 0.5 else 'không lệch phải rõ rệt'}). Median mô tả giao dịch điển hình tốt hơn.",
        f"Độ lệch chuẩn mẫu (ddof=1) {s['std_mau_ddof1']:,.0f} VND, bằng {s['std_mau_ddof1']/s['mean']:.1f} lần mean: giá trị giao dịch phân tán rất mạnh.",
        f"50% giao dịch ở giữa nằm trong {s['p25']:,.0f} – {s['p75']:,.0f} VND (IQR {s['iqr']:,.0f}); min {s['min']:,.0f}, max {s['max']:,.0f} VND.",
        f"{e['outlier_count']:,} giao dịch vượt ngưỡng P75 + 1,5×IQR = {e['outlier_fence']:,.0f} VND. Tất cả được giữ lại.",
    ]
    c = e["correlation"]
    ins = "".join(
        f"<section class='card'><h3>{i+1}. {html.escape(x['tieu_de'])}</h3>"
        + "".join(f"<p><b>{lab}:</b> {html.escape(x[key])}</p>" for lab, key in
                  [("Finding", "finding"), ("Cause", "cause"), ("Action", "action"), ("Impact", "impact"),
                   ("Đối tượng", "doi_tuong"), ("KPI theo dõi", "kpi_theo_doi"), ("Giới hạn", "gioi_han"), ("Độ tin cậy", "tin_cay")])
        + "</section>" for i, x in enumerate(d["insights"]))
    outl = [{key: r[key] for key in ["record_id", "source_file", "source_row", "quantity", "median_dai_ly", "revenue", "ket_luan"]}
            for r in e["outliers_checked"]]
    csv = lambda n: pd.read_csv(out / n, encoding="utf-8-sig").to_dict("records")
    body = f"""<!doctype html><html lang='vi'><meta charset='utf-8'><title>Báo cáo chẩn đoán - Đề 03</title>
<style>body{{font:15px system-ui;max-width:1100px;margin:auto;padding:20px}}table{{border-collapse:collapse;font-size:13px}}
td,th{{border:1px solid #ccc;padding:4px 8px}}tr:hover td{{background:#eef6f0}}.chart svg{{max-width:100%;height:auto}}.tip:hover *{{filter:brightness(1.15)}}#tipbox{{position:fixed;z-index:9;background:#1d2b24;color:#fff;padding:6px 10px;border-radius:6px;font-size:12px;white-space:pre-line;pointer-events:none;display:none;max-width:360px}}img{{max-width:100%}}.scroll{{overflow-x:auto}}.card{{border:1px solid #ccc;border-radius:8px;padding:0 16px;margin:12px 0}}</style>
<h1>Chẩn đoán doanh thu và hàng trả lại: Q3 → Q4/2025</h1><p>Run <b>{res.get("run_id", "")}</b>. Mọi số liệu tính từ dữ liệu đã nạp, bằng mã Python.</p>
<h2>0. Hợp đồng dữ liệu</h2>{table(res["contract"]["quy_tac"])}<p>Điểm chưa xác định: {html.escape("; ".join(res["contract"]["diem_chua_xac_dinh"]) or "không có")}</p>
<h2>1. Chất lượng dữ liệu</h2>{table([p['reconciliation']])}{table(csv('quality_report.csv'))}{table(csv('quarantine_reasons.csv'))}
<h3>Tích hợp: kiểm tra từng phép nối</h3>{table(res["integration"]["join_checks"])}<h3>Thực tế tháng x đơn vị so với chỉ tiêu (30 dòng đầu)</h3>{table(csv('month_unit_vs_target.csv')[:30])}
<h2>2. EDA (4 giai đoạn)</h2><h3>GĐ1 Cấu trúc</h3>{table(csv('eda_structure.csv'))}
<h3>GĐ2 Đơn biến: doanh thu mỗi giao dịch (VND)</h3>{table([s])}<ul>{''.join(f'<li>{html.escape(m)}</li>' for m in meaning)}</ul>
<h3>GĐ3 Đa biến</h3><p>lead_days và event_score_mean: Spearman {fmt3(c['spearman'])} (Pearson {fmt3(c['pearson'])}), {c['so_cap']:,} cặp. {html.escape(c['ly_do'])} {html.escape(c['gioi_han'])}</p>
{img('01_phan_phoi.png')}{img('02_xu_huong.png')}{img('03_so_sanh_nhom.png')}{img('04_lead_vs_score.png')}
<h3>Ngoại lai đã kiểm tra</h3>{table(outl)}<h3>Phân khúc: lượng mua so với chiết khấu và trả hàng</h3>{table(csv('eda_segment.csv'))}
<h3>GĐ4 Giả thuyết</h3><ol><li>H1: Chiết khấu Q4 tăng ở một số kênh và làm giảm biên gộp. Kiểm chứng: so chiết khấu, biên theo kênh.</li>
<li>H2: Tỷ lệ trả tăng tập trung ở một nhóm sản phẩm, kể cả khi cố định nhóm thời gian giao. Kiểm chứng: phân tầng category × lead_group.</li></ol>
<h2>3. KPI</h2>{table(kpi_rows)}<p>Mẫu số bằng 0: trả N/A.</p><h3>So sánh QoQ và YoY (Q4/2025)</h3>{table(cmp_rows)}
<h3>Biểu đồ KPI</h3>{kimg('05_kpi_xu_huong_quy.png')}{kimg('06_kpi_qoq_yoy.png')}
<h3>KPI Driver Tree</h3>{table(csv('kpi_driver_tree.csv'))}{kimg('07_kpi_driver_tree.png')}<h3>Benchmark vùng</h3>{table(csv('kpi_benchmark_region.csv'))}{kimg('11_benchmark_vung.png')}
<h2>4. Chẩn đoán</h2><h3>Đóng góp vào biến động doanh thu (mỗi chiều tự khớp tổng {d['total_change']:,.0f} VND)</h3>{table(d['revenue_bridge'])}
{kimg('08_cau_doanh_thu.png')}<h3>Phân rã nhân tố</h3>{table([d['factor_bridge']])}{kimg('10_phan_ra_nhan_to.png')}<h3>Đóng góp vào thay đổi tỷ lệ trả lại (điểm %)</h3>{table(d['return_bridge'])}{kimg('09_cau_ty_le_tra.png')}
<h3>Trả lại theo nhóm sản phẩm và thời gian giao</h3>{table(csv('return_compare.csv'))}<p><b>So sánh này không chứng minh giao chậm gây trả hàng.</b></p>
<h3>Kiểm tra H1</h3>{table(csv('hypothesis_discount_channel.csv'))}<h3>Kiểm tra H2</h3>{table(csv('hypothesis_return_lead.csv'))}
<h3>Ma trận loại trừ nguyên nhân</h3>{table(d['matrix'])}
<h2>5. Kết luận hai giả thuyết</h2>{table(d["hypothesis_verdicts"])}
<h2>6. Ba insight (F-C-A-I)</h2>{ins}<h2>7. Hai hành động ưu tiên</h2>{table(res["actions"])}
<h2>8. Kiểm thử và xác nhận độc lập</h2>{table(res["validation"]["tests"])}<h3>Nạp lại lô 2 lần</h3>{table(res["validation"]["replay"])}
<h3>Thời gian hai lần chạy</h3>{table(res["validation"]["timing"])}<h3>Lỗi đã sửa</h3><p>Trước: {html.escape(str(res["validation"]["bug"].get("truoc","")))}. Sau: {html.escape(str(res["validation"]["bug"].get("sau","")))}</p>
<h2>9. Bảng phân công thành viên</h2><p>Điền theo số thành viên thực tế của nhóm (xem docs/PHAN_CONG.md).</p>
<h2>Nhật ký Agent</h2>{table(res['trace'])}<div id='tipbox'></div>
<script>(function(){{var b=document.getElementById('tipbox');document.addEventListener('mousemove',function(e){{var t=e.target.closest&&e.target.closest('[data-tip]');if(!t){{b.style.display='none';return}}b.textContent=t.getAttribute('data-tip');b.style.display='block';var x=e.clientX+14,y=e.clientY+14;if(x+b.offsetWidth>innerWidth)x=e.clientX-b.offsetWidth-10;if(y+b.offsetHeight>innerHeight)y=e.clientY-b.offsetHeight-10;b.style.left=x+'px';b.style.top=y+'px'}});}})();</script></html>"""
    (out / "report.html").write_text(body, encoding="utf-8")
