"""Data Analytics Agent (Sữa Đồng Xanh) chạy trên Streamlit.
Dùng lại nguyên engine/ (7 bước A-G). Mỗi bước một trang, bắt buộc bấm xác nhận mới sang bước tiếp, đầu ra mỗi bước tải về được."""
import base64, shutil, sys, tempfile, zipfile
from pathlib import Path
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "engine"))
import pipeline  # noqa: E402
from coldesc import COLS  # noqa: E402

st.set_page_config(page_title="Data Analytics Agent - Sữa Đồng Xanh", page_icon="🥛", layout="wide")
KEYS = [k for k, _, _ in pipeline.STEPS]
NAMES = {k: n for k, n, _ in pipeline.STEPS}
SKILL_VI = {"prepare_data": "kỹ năng chuẩn bị dữ liệu", "integrate_data": "kỹ năng tích hợp dữ liệu", "explore_data": "kỹ năng khám phá dữ liệu",
            "calculate_kpis + diagnose_changes": "kỹ năng tính KPI và chẩn đoán biến động", "validate_publish": "kỹ năng kiểm thử và công bố"}
ICON = {"PASS": "🟢", "WARN": "🟡", "FAIL": "🔴", "BLOCKED": "🟠"}
TIP_JS = """<div id=tb style="position:fixed;display:none;z-index:9;background:#1d2b24;color:#fff;padding:6px 10px;border-radius:6px;font:12.5px sans-serif;white-space:pre-line;pointer-events:none;max-width:340px"></div>
<script>const b=document.getElementById('tb');document.addEventListener('mousemove',e=>{const t=e.target.closest&&e.target.closest('[data-tip]');
if(!t){b.style.display='none';return}b.textContent=t.getAttribute('data-tip');b.style.display='block';let x=e.clientX+14,y=e.clientY+14;
if(x+b.offsetWidth>innerWidth)x=e.clientX-b.offsetWidth-10;if(y+b.offsetHeight>innerHeight)y=e.clientY-b.offsetHeight-10;b.style.left=x+'px';b.style.top=y+'px'});</script>
<style>svg{max-width:100%;height:auto}.tip:hover *{filter:brightness(1.18)}</style>"""


# ---------------------------------------------------------------- đăng nhập (tùy chọn)
def gate():
    try:
        pw = st.secrets["APP_PASSWORD"]
    except Exception:
        pw = None
    if not pw or st.session_state.get("auth"):
        return
    st.title("🥛 Sữa Đồng Xanh · Business Analyst")
    with st.form("login"):
        p = st.text_input("Mật khẩu", type="password")
        if st.form_submit_button("Đăng nhập"):
            if p == pw:
                st.session_state.auth = True
                st.rerun()
            st.error("Sai mật khẩu")
    st.stop()


# ---------------------------------------------------------------- hiển thị khối nội dung
def show_table(rows, title):
    if not rows:
        st.caption("Không có dòng nào.")
        return
    df = pd.DataFrame(rows)
    cfg = {c: st.column_config.Column(c, help=COLS.get(c) or None) for c in df.columns}
    st.dataframe(df, use_container_width=True, hide_index=True, column_config=cfg, height=min(420, 38 + 35 * len(df)))


def show_block(b):
    with st.expander(b["title"], expanded=b["type"] in ("text", "insights", "img", "svg")):
        t = b["type"]
        if t == "table":
            show_table(b["rows"], b["title"])
        elif t == "text":
            st.markdown("\n".join(f"- {x}" for x in b["items"]))
        elif t == "img":
            st.image(base64.b64decode(b["b64"]))
        elif t == "svg":
            components.html(TIP_JS + b["svg"], height=520, scrolling=True)
        elif t == "insights":
            for i, x in enumerate(b["items"], 1):
                st.markdown(f"**{i}. {x['tieu_de']}** (tin cậy: {x['tin_cay']})")
                for lab, key in [("Finding", "finding"), ("Cause", "cause"), ("Action", "action"), ("Impact", "impact"),
                                 ("Đối tượng", "doi_tuong"), ("KPI theo dõi", "kpi_theo_doi"), ("Giới hạn", "gioi_han")]:
                    st.markdown(f"- **{lab}:** {x.get(key, '')}")


def show_step(run, r):
    k = r["step"]
    st.subheader(f"Bước {k}: {NAMES[k]}  {ICON.get(r['status'], '')} {r['status']}")
    st.caption(f"{SKILL_VI.get(r['skill'], r['skill'])} · {r.get('giay', '')} giây · run_id: {r['run_id']}")
    st.write(r["detail"])
    c1, c2 = st.columns(2)
    if r.get("rows_in") is not None:
        c1.metric("Dòng vào", f"{r['rows_in']:,}")
    if r.get("rows_out") is not None:
        c2.metric("Dòng ra", f"{r['rows_out']:,}")
    if r["checks"]:
        with st.expander("Kiểm tra đã thực hiện", expanded=True):
            df = pd.DataFrame([{"Kiểm tra": c["kiem_tra"], "Kết quả": c["ok"], "Chi tiết": c["chi_tiet"]} for c in r["checks"]])
            st.dataframe(df, use_container_width=True, hide_index=True)
    sf = r.get("step_files") or {}
    if sf.get("zip"):
        st.markdown("**Đầu ra của bước này (đã lưu):**")
        zp = run.base / sf["zip"]
        st.download_button("⬇️ Tải tất cả (.zip)", zp.read_bytes(), file_name=zp.name, mime="application/zip", key=f"zip{k}")
        with st.expander("Tải từng tệp"):
            cols = st.columns(3)
            for i, n in enumerate(sf["files"]):
                f = run.dir / n
                if f.is_file():
                    cols[i % 3].download_button(n, f.read_bytes(), file_name=n, key=f"f{k}{n}")
    if r["issues"]:
        st.warning("Vấn đề còn tồn tại:\n" + "\n".join(f"- {x}" for x in r["issues"][:12]))
    st.caption("Điều kiện sang bước tiếp: " + r["next"])
    for b in r["blocks"]:
        show_block(b)


# ---------------------------------------------------------------- nạp dữ liệu
def start_run(files, user):
    work = Path(tempfile.mkdtemp(prefix="agent_"))
    data = work / "data"
    data.mkdir()
    for f in files:
        p = data / Path(f.name).name
        p.write_bytes(f.getvalue())
        if p.suffix.lower() == ".zip":
            with zipfile.ZipFile(p) as z:
                z.extractall(data)
            p.unlink()
    run = pipeline.Run(pipeline.find_data(data), work / "out", ROOT / "docs", user)
    return run


def reset():
    for k in ("run", "results", "last", "view"):
        st.session_state.pop(k, None)


def run_step(k):
    run = st.session_state.run
    with st.spinner(f"Đang chạy bước {k}: {NAMES[k]}..."):
        r = run.run(k)
    st.session_state.results[k] = r
    for x in KEYS[KEYS.index(k) + 1:]:
        st.session_state.results.pop(x, None)
    st.session_state.last = k
    st.session_state.view = k


# ---------------------------------------------------------------- giao diện
gate()
st.title("🥛 Data Analytics Agent · Sữa Đồng Xanh")
st.caption("Chẩn đoán doanh thu và hàng trả lại trong phân phối (DA301, Đề 03). Agent chạy 7 bước A-G; sau mỗi bước bạn xem kết quả, tải đầu ra rồi bấm xác nhận mới sang bước tiếp.")
tab_run, tab_intro = st.tabs(["🤖 Chạy Agent", "🏠 Tổng quan"])

with tab_intro:
    st.markdown("""
**Bài toán:** doanh thu Q4/2025 giảm so với Q3 trong khi tỷ lệ hàng trả lại tăng. Agent tìm nguyên nhân từ dữ liệu giao dịch, danh mục và chỉ tiêu.

**7 bước:** A Hợp đồng dữ liệu → B Chuẩn bị dữ liệu → C Tích hợp dữ liệu → D Khám phá dữ liệu → E KPI và chẩn đoán → F Kiểm thử → G Công bố (báo cáo Word, PDF, HTML).

**Dữ liệu cần tải lên:** tệp giao dịch (CSV) và các bảng units, items, parties, targets, context, events; kèm DATA_DICTIONARY.md nếu có. Không yêu cầu tên tệp hay tên cột cố định.
""")

with tab_run:
    if "run" not in st.session_state:
        files = st.file_uploader("Tải lên tệp .zip hoặc các tệp CSV (có thể chọn nhiều tệp)", accept_multiple_files=True, type=["zip", "csv", "json", "md"])
        if st.button("Bắt đầu", type="primary", disabled=not files):
            try:
                st.session_state.run = start_run(files, "BA")
                st.session_state.results = {}
                run_step("A")
                st.rerun()
            except Exception as exc:  # lỗi đầu vào: báo rõ, không sập
                reset()
                st.error(f"Không bắt đầu được: {exc}")
    else:
        run = st.session_state.run
        res, last = st.session_state.results, st.session_state.last
        view = st.session_state.get("view", last)
        done = [k for k in KEYS if k in res]
        view = st.radio("Trang", done, index=done.index(view) if view in done else len(done) - 1, horizontal=True,
                        format_func=lambda k: f"{ICON.get(res[k]['status'], '')} {k}. {NAMES[k]}", label_visibility="collapsed")
        st.session_state.view = view
        st.caption(f"Trang {KEYS.index(view) + 1}/{len(KEYS)}" + ("" if view == last else "  (đang xem lại bước đã chạy)"))
        show_step(run, res[view])
        if view == last:
            st.divider()
            r = res[last]
            ok = r["status"] in ("PASS", "WARN")
            if last == "G" and ok:
                st.success("Hoàn tất. Kết quả đã được công bố.")
                pub = run.base / "published"
                c = st.columns(4)
                for col, (label, name, mime) in zip(c, [("📄 Báo cáo Word (.docx)", "report.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
                                                         ("📕 Báo cáo PDF", "report.pdf", "application/pdf"), ("🌐 Báo cáo HTML", "report.html", "text/html")]):
                    col.download_button(label, (pub / name).read_bytes(), file_name=name, mime=mime, key="pub" + name)
                c[3].download_button("📦 Toàn bộ kết quả (.zip)", (run.base / "published.zip").read_bytes(), file_name="ket_qua_agent.zip", mime="application/zip", key="pubzip")
                components.html((pub / "report.html").read_text(encoding="utf-8"), height=700, scrolling=True)
            elif ok:
                nxt = KEYS[KEYS.index(last) + 1]
                st.info(f"Bước {last} đã xong và đầu ra đã được lưu. Agent chỉ chạy bước tiếp khi bạn xác nhận.")
                if st.button(f"✅ Xác nhận bước {last} và chạy bước {nxt}: {NAMES[nxt]}", type="primary"):
                    run_step(nxt)
                    st.rerun()
            else:
                st.error(f"Trạng thái {r['status']}: {r['next']}")
            b1, b2 = st.columns(2)
            if b1.button("🔁 Chạy lại bước này"):
                run_step(last)
                st.rerun()
            if b2.button("📂 Nạp dữ liệu khác"):
                reset()
                st.rerun()
        else:
            if st.button("↩️ Về bước đang làm"):
                st.session_state.view = last
                st.rerun()
