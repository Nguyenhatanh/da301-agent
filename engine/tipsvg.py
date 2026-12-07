"""Lưu biểu đồ matplotlib thành PNG (cho Word/PDF) và SVG tương tác: rê chuột vào cột/điểm sẽ hiện số liệu.
Mỗi phần tử gắn nhãn bằng Tips.tag(); lúc lưu, nhóm SVG tương ứng được thêm thuộc tính data-tip."""
from html import escape
from io import StringIO
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

matplotlib.rcParams["svg.fonttype"] = "path"
matplotlib.rcParams["svg.hashsalt"] = "dongxanh"  # id ổn định giữa các lần chạy


class Tips:
    def __init__(self):
        self.t = {}

    def tag(self, artist, text):
        gid = f"tip{len(self.t)}"
        artist.set_gid(gid)
        self.t[gid] = text
        return artist

    def bars(self, patches, texts):
        for p, t in zip(patches, texts):
            self.tag(p, t)

    def points(self, ax, xs, ys, texts, size=14):
        """Điểm trong suốt phủ lên đường/marker để có vùng rê chuột."""
        for x, y, t in zip(xs, ys, texts):
            ln, = ax.plot([x], [y], "o", ms=size, alpha=0.02, color="black", zorder=5)
            self.tag(ln, t)

    def band(self, ax, x0, x1, y0, y1, text):
        r = Rectangle((x0, y0), x1 - x0, y1 - y0, alpha=0.02, color="black", zorder=0)
        ax.add_patch(r)
        self.tag(r, text)


def save(fig, base, tips):
    """base: đường dẫn không đuôi. Ghi base.png và base.svg."""
    base = Path(base)
    fig.tight_layout()
    fig.savefig(base.with_suffix(".png"), dpi=110)
    buf = StringIO()
    fig.savefig(buf, format="svg")
    svg = buf.getvalue()
    for gid, text in tips.t.items():
        svg = svg.replace(f'<g id="{gid}"', f'<g class="tip" data-tip="{escape(text, quote=True)}"', 1)
    start = svg.find("<svg")
    base.with_suffix(".svg").write_text(svg[start:], encoding="utf-8")
    plt.close(fig)
