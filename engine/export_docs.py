"""Xuất báo cáo cuối thành Word (.docx) và PDF, không cần thư viện ngoài (chỉ stdlib + matplotlib).
Cả hai định dạng dùng chung một danh sách khối nội dung do blocks() dựng từ kết quả chạy."""
import struct, textwrap, zipfile
from pathlib import Path
from xml.sax.saxutils import escape
import pandas as pd

MAX_ROWS = 40  # số dòng tối đa mỗi bảng trong Word/PDF; bản đầy đủ nằm ở CSV và report.html


def txt(v):
    if v is None or (isinstance(v, float) and v != v):
        return "N/A"
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int, float)):
        return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.3f}".rstrip("0").rstrip(".")
    return str(v)


def _csv(out, name):
    try:
        return pd.read_csv(Path(out) / name, encoding="utf-8-sig").to_dict("records")
    except Exception:
        return []


def blocks(res, out):
    """Danh sách khối: ('h1'|'h2'|'h3'|'p'|'ul'|'table'|'img', nội dung)."""
    out = Path(out)
    e, k, d = res["eda"], res["kpi"], res["diagnosis"]
    s, c = e["stats"], e["correlation"]
    B = []
    h1 = lambda t: B.append(("h1", t)); h2 = lambda t: B.append(("h2", t)); h3 = lambda t: B.append(("h3", t))
    p = lambda t: B.append(("p", t)); ul = lambda t: B.append(("ul", [str(x) for x in t])); tb = lambda r, cap=None: B.append(("table", (cap, r)))
    def im(n):
        if (out / n).exists():
            B.append(("img", str(out / n)))
    h1("Chẩn đoán doanh thu và hàng trả lại: Q3 → Q4/2025")
    p(f"Mã lần chạy (run_id): {res.get('run_id', '')}. Mọi số liệu được tính từ dữ liệu đã nạp bằng mã Python.")
    h2("0. Hợp đồng dữ liệu")
    tb(res["contract"]["quy_tac"])
    p("Điểm chưa xác định: " + ("; ".join(res["contract"]["diem_chua_xac_dinh"]) or "không có"))
    h2("1. Chất lượng dữ liệu")
    tb([res["prepare"]["reconciliation"]], "Đối soát dòng thô")
    tb(_csv(out, "quality_report.csv"), "Chất lượng theo cột")
    tb(_csv(out, "quarantine_reasons.csv"), "Lý do cách ly")
    tb(res["integration"]["join_checks"], "Kiểm tra từng phép nối")
    tb(_csv(out, "month_unit_vs_target.csv"), "Thực tế tháng × đơn vị so với chỉ tiêu")
    h2("2. EDA")
    tb(_csv(out, "eda_structure.csv"), "Giai đoạn 1: cấu trúc")
    tb([s], "Giai đoạn 2: doanh thu mỗi giao dịch (VND)")
    ul([f"n = {s['n']:,} giao dịch COMPLETED.",
        f"Mean {s['mean']:,.0f} VND, median {s['median']:,.0f} VND, skewness {s['skewness']:.1f}.",
        f"Độ lệch chuẩn mẫu (ddof=1) {s['std_mau_ddof1']:,.0f} VND.",
        f"{e['outlier_count']:,} giao dịch vượt ngưỡng {e['outlier_fence']:,.0f} VND, tất cả được giữ lại."])
    sp = c.get("spearman")
    p("Giai đoạn 3: lead_days và event_score_mean, Spearman " + ("n/a" if sp is None or sp != sp else f"{sp:.3f}") + f", {c['so_cap']:,} cặp. {c.get('ly_do', '')} {c.get('gioi_han', '')}")
    for n in ["01_phan_phoi.png", "02_xu_huong.png", "03_so_sanh_nhom.png", "04_lead_vs_score.png"]:
        if (out / n).exists():
            B.append(("img", str(out / n)))
    tb([{kk: r.get(kk) for kk in ["record_id", "source_file", "source_row", "quantity", "median_dai_ly", "revenue", "ket_luan"]} for r in e["outliers_checked"]], "Ngoại lai đã kiểm tra")
    tb(_csv(out, "eda_segment.csv"), "Phân khúc")
    h2("3. KPI")
    tb(k["definitions"])
    im("05_kpi_xu_huong_quy.png"); im("06_kpi_qoq_yoy.png")
    tb([{"KPI": key, **v} for key, v in k["compare"].items()], "So sánh QoQ và YoY")
    tb(_csv(out, "kpi_driver_tree.csv"), "KPI Driver Tree")
    im("07_kpi_driver_tree.png")
    tb(_csv(out, "kpi_benchmark_region.csv"), "Benchmark vùng")
    im("11_benchmark_vung.png")
    h2("4. Chẩn đoán")
    p(f"Tổng biến động doanh thu {d['total_change']:,.0f} VND; mỗi chiều phân rã tự khớp tổng.")
    im("08_cau_doanh_thu.png")
    tb(d["revenue_bridge"], "Đóng góp vào biến động doanh thu")
    im("10_phan_ra_nhan_to.png")
    tb([d["factor_bridge"]], "Phân rã nhân tố")
    im("09_cau_ty_le_tra.png")
    tb(d["return_bridge"], "Đóng góp vào thay đổi tỷ lệ trả lại (điểm %)")
    tb(_csv(out, "return_compare.csv"), "Trả lại theo nhóm sản phẩm và thời gian giao")
    p("So sánh này không chứng minh giao chậm gây trả hàng.")
    tb(_csv(out, "hypothesis_discount_channel.csv"), "Kiểm tra giả thuyết H1")
    tb(_csv(out, "hypothesis_return_lead.csv"), "Kiểm tra giả thuyết H2")
    tb(d["matrix"], "Ma trận loại trừ nguyên nhân")
    h2("5. Kết luận hai giả thuyết")
    tb(d["hypothesis_verdicts"])
    h2("6. Ba insight (Finding - Cause - Action - Impact)")
    for i, x in enumerate(d["insights"], 1):
        h3(f"{i}. {x['tieu_de']}")
        ul([f"{lab}: {x.get(key, '')}" for lab, key in [("Finding", "finding"), ("Cause", "cause"), ("Action", "action"), ("Impact", "impact"),
                                                      ("Đối tượng", "doi_tuong"), ("KPI theo dõi", "kpi_theo_doi"), ("Giới hạn", "gioi_han"), ("Độ tin cậy", "tin_cay")]])
    h2("7. Hai hành động ưu tiên")
    tb(res["actions"])
    h2("8. Kiểm thử và xác nhận độc lập")
    tb(res["validation"]["tests"])
    tb(res["validation"]["replay"], "Nạp lại lô 2 lần")
    tb(res["validation"]["timing"], "Thời gian hai lần chạy")
    h2("9. Nhật ký Agent")
    tb(res["trace"])
    return B


# ---------------------------------------------------------------- DOCX
def _png_size(path):
    with open(path, "rb") as f:
        h = f.read(24)
    return struct.unpack(">II", h[16:24])


def _run(t, bold=False, size=None):
    pr = ("<w:b/>" if bold else "") + (f'<w:sz w:val="{size}"/>' if size else "")
    return f'<w:r><w:rPr>{pr}</w:rPr><w:t xml:space="preserve">{escape(t)}</w:t></w:r>'


def _para(t, style=None, bold=False, size=None):
    st = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{st}{_run(t, bold, size)}</w:p>"


def build_docx(B, path):
    body, media, rels = [], [], []
    for kind, val in B:
        if kind in ("h1", "h2", "h3"):
            body.append(_para(val, {"h1": "Heading1", "h2": "Heading2", "h3": "Heading3"}[kind]))
        elif kind == "p":
            body.append(_para(val))
        elif kind == "ul":
            body += [_para("• " + t) for t in val]
        elif kind == "table":
            cap, rows = val
            if cap:
                body.append(_para(cap, bold=True))
            if not rows:
                body.append(_para("Không có dữ liệu."))
                continue
            cols = list(rows[0])
            shown = rows[:MAX_ROWS]
            w = max(900, int(14400 / len(cols)))  # trang ngang: ~14400 twips chiều rộng dùng được
            grid = "".join(f'<w:gridCol w:w="{w}"/>' for _ in cols)

            def cell(t, bold=False):
                return (f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr>'
                        f'<w:p><w:pPr><w:spacing w:after="0"/></w:pPr>{_run(t, bold, 16)}</w:p></w:tc>')
            trs = "<w:tr><w:trPr><w:tblHeader/></w:trPr>" + "".join(cell(str(c), True) for c in cols) + "</w:tr>"
            trs += "".join("<w:tr>" + "".join(cell(txt(r.get(c))) for c in cols) + "</w:tr>" for r in shown)
            body.append(f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="0" w:type="auto"/><w:tblLayout w:type="fixed"/></w:tblPr>'
                        f"<w:tblGrid>{grid}</w:tblGrid>{trs}</w:tbl>")
            if len(rows) > MAX_ROWS:
                body.append(_para(f"(Hiển thị {MAX_ROWS}/{len(rows)} dòng; bản đầy đủ nằm trong các tệp CSV và report.html.)", size=16))
            body.append(_para(""))
        elif kind == "img":
            n = len(media) + 1
            wpx, hpx = _png_size(val)
            cx = 7200000  # ~20 cm
            cy = int(cx * hpx / wpx)
            media.append(val)
            rels.append(f'<Relationship Id="rIdImg{n}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image{n}.png"/>')
            body.append(
                f'<w:p><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
                f'<wp:docPr id="{n}" name="Hinh{n}"/><a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                f'<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                f'<pic:nvPicPr><pic:cNvPr id="{n}" name="image{n}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
                f'<pic:blipFill><a:blip r:embed="rIdImg{n}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
                f"</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>")
    ns = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
          'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"')
    sect = '<w:sectPr><w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/><w:pgMar w:top="1000" w:right="1200" w:bottom="1000" w:left="1200" w:header="500" w:footer="500" w:gutter="0"/></w:sectPr>'
    document = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {ns}><w:body>{"".join(body)}{sect}</w:body></w:document>'
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
              '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri" w:eastAsia="Calibri"/><w:sz w:val="21"/><w:lang w:val="vi-VN"/></w:rPr></w:rPrDefault>'
              '<w:pPrDefault><w:pPr><w:spacing w:after="100"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
              + "".join(f'<w:style w:type="paragraph" w:styleId="Heading{i}"><w:name w:val="heading {i}"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
                        f'<w:pPr><w:keepNext/><w:spacing w:before="{300 - 60 * i}" w:after="100"/><w:outlineLvl w:val="{i - 1}"/></w:pPr>'
                        f'<w:rPr><w:b/><w:color w:val="1F5F3A"/><w:sz w:val="{[36, 28, 24][i - 1]}"/></w:rPr></w:style>' for i in (1, 2, 3))
              + '<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/><w:tblPr><w:tblBorders>'
              + "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="999999"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
              + '</w:tblBorders></w:tblPr></w:style></w:styles>')
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
          '<Default Extension="png" ContentType="image/png"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>')
    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rIdSt" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>' + "".join(rels) + "</Relationships>")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("word/document.xml", document)
        z.writestr("word/styles.xml", styles)
        z.writestr("word/_rels/document.xml.rels", doc_rels)
        for i, m in enumerate(media, 1):
            z.write(m, f"word/media/image{i}.png")


# ---------------------------------------------------------------- PDF
def build_pdf(B, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Rectangle
    W, H, M = 842.0, 595.0, 36.0  # A4 ngang, đơn vị điểm
    FONT = "DejaVu Sans"  # có sẵn trong matplotlib, đủ dấu tiếng Việt
    cw = lambda size: size * 0.6  # độ rộng ký tự ước lượng

    class Page:
        def __init__(self, pdf):
            self.pdf = pdf
            self.n = 0
            self.new()

        def new(self):
            self.fig = plt.figure(figsize=(W / 72, H / 72))
            self.ax = self.fig.add_axes([0, 0, 1, 1])
            self.ax.set_xlim(0, W); self.ax.set_ylim(H, 0); self.ax.axis("off")
            self.y = M
            self.n += 1
            self.ax.text(W - M, H - 14, f"Trang {self.n}", ha="right", fontsize=7, color="#888", family=FONT)

        def flush(self):
            self.pdf.savefig(self.fig)
            plt.close(self.fig)

        def need(self, h):
            if self.y + h > H - M:
                self.flush(); self.new()

        def text(self, t, size=9, bold=False, color="black", indent=0):
            width = int((W - 2 * M - indent) / cw(size))
            for line in (textwrap.wrap(t, width) or [""]):
                self.need(size * 1.45)
                self.ax.text(M + indent, self.y, line, fontsize=size, va="top", family=FONT, weight="bold" if bold else "normal", color=color)
                self.y += size * 1.45

        def table(self, rows):
            cols = list(rows[0])
            size = 6.5
            lens = [max([len(str(c))] + [len(txt(r.get(c))) for r in rows[:MAX_ROWS]]) for c in cols]
            lens = [min(max(l, 4), 38) for l in lens]
            total = sum(lens)
            avail = W - 2 * M
            widths = [avail * l / total for l in lens]
            wrap = lambda t, w: textwrap.wrap(t, max(int(w / cw(size)) - 1, 2), break_long_words=True) or [""]

            def draw(vals, bold, fill):
                cells = [wrap(v, w) for v, w in zip(vals, widths)]
                h = max(len(c) for c in cells) * size * 1.35 + 4
                self.need(h)
                x = M
                for lines, w in zip(cells, widths):
                    self.ax.add_patch(Rectangle((x, self.y), w, h, fill=fill is not None, fc=fill or "none", ec="#999", lw=0.4))
                    for i, ln in enumerate(lines):
                        self.ax.text(x + 2, self.y + 2 + i * size * 1.35, ln, fontsize=size, va="top", family=FONT, weight="bold" if bold else "normal")
                    x += w
                self.y += h
            draw([str(c) for c in cols], True, "#e5efe8")
            for r in rows[:MAX_ROWS]:
                draw([txt(r.get(c)) for c in cols], False, None)
            if len(rows) > MAX_ROWS:
                self.text(f"(Hiển thị {MAX_ROWS}/{len(rows)} dòng; bản đầy đủ nằm trong các tệp CSV và report.html.)", 7, color="#666")
            self.y += 6

        def image(self, f):
            img = plt.imread(f)
            ih, iw = img.shape[:2]
            w = min(W - 2 * M, 560.0)
            h = w * ih / iw
            if h > H - 2 * M:
                h = H - 2 * M; w = h * iw / ih
            self.need(h)
            self.ax.imshow(img, extent=(M, M + w, self.y + h, self.y), aspect="auto", zorder=1)
            self.ax.set_xlim(0, W); self.ax.set_ylim(H, 0)
            self.y += h + 8

    with PdfPages(path) as pdf:
        pg = Page(pdf)
        for kind, val in B:
            if kind == "h1":
                pg.text(val, 15, True, "#1f5f3a"); pg.y += 4
            elif kind == "h2":
                pg.y += 6; pg.need(40); pg.text(val, 12, True, "#1f5f3a")
            elif kind == "h3":
                pg.y += 3; pg.need(30); pg.text(val, 10, True)
            elif kind == "p":
                pg.text(val, 9)
            elif kind == "ul":
                for t in val:
                    pg.text("• " + t, 8.5, indent=8)
            elif kind == "table":
                cap, rows = val
                if cap:
                    pg.need(30); pg.text(cap, 9, True)
                if rows:
                    pg.table(rows)
                else:
                    pg.text("Không có dữ liệu.", 8)
            elif kind == "img":
                pg.image(val)
        pg.flush()


def write(res, out):
    out = Path(out)
    B = blocks(res, out)
    build_docx(B, out / "report.docx")
    build_pdf(B, out / "report.pdf")
    return ["report.docx", "report.pdf"]
