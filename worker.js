// Chạy engine Python (Pyodide) trong Web Worker: dữ liệu không rời trình duyệt.
const V = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/";
importScripts(V + "pyodide.js");
const say = (text) => postMessage({ type: "log", text });
const ENGINE = ["pipeline", "report", "prepare_data", "data_contract", "integrate_data", "explore_data", "calculate_kpis", "diagnose_changes", "validate_publish", "export_docs", "kpi_charts", "tipsvg", "coldesc"];
const DOCS = ["README.md", "requirements.txt", "cau_hinh.json", "PHAN_CONG.md", "BUG_LOG.md", "slides_outline.md",
  ...["prepare_data", "integrate_data", "explore_data", "calculate_kpis", "diagnose_changes", "validate_publish"].map((s) => `skills/${s}/SKILL.md`)];
const get = async (url) => { const r = await fetch(`${url}?v=${Date.now()}`, { cache: "no-store" }); if (!r.ok) throw new Error(`Không tải được ${url}`); return r; };
const ready = (async () => {
  say("Đang tải môi trường Python (lần đầu mất khoảng 30-60 giây)...");
  const py = await loadPyodide({ indexURL: V });
  await py.loadPackage(["pandas", "matplotlib"]);
  py.FS.mkdirTree("/app/engine");
  for (const f of ENGINE) py.FS.writeFile(`/app/engine/${f}.py`, await (await get(`engine/${f}.py`)).text());
  for (const f of DOCS) {
    const path = `/app/docs/${f}`;
    py.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
    py.FS.writeFile(path, await (await get(`docs/${f}`)).text());
  }
  py.runPython(`
import sys, json, shutil, zipfile
from pathlib import Path
sys.path.insert(0, "/app/engine")
import pipeline
from prepare_data import GateError
R = None
def prepare():
    shutil.rmtree("/data", ignore_errors=True); Path("/data").mkdir()
    for f in Path("/up").iterdir():
        if f.suffix.lower() == ".zip": zipfile.ZipFile(f).extractall("/data")
        else: shutil.copy(f, "/data")
def start(user):
    global R
    prepare()
    Path("/out").mkdir(exist_ok=True)
    R = pipeline.Run(pipeline.find_data("/data"), "/out", "/app/docs", user)
    return R.run_id
def call(key):
    return json.dumps(R.run(key), default=str, ensure_ascii=False)
`);
  say("Sẵn sàng.");
  return py;
})();

onmessage = async ({ data: m }) => {
  try {
    const py = await ready;
    if (m.type === "start") {
      py.runPython(`shutil.rmtree("/up", ignore_errors=True); Path("/up").mkdir()`);
      for (const f of m.files) py.FS.writeFile(`/up/${f.name.replace(/[\\/]/g, "_")}`, new Uint8Array(f.buf));
      py.globals.set("a_user", m.user || "");
      const id = py.runPython("start(a_user)");
      postMessage({ type: "started", id });
    } else if (m.type === "confirm") {
      py.runPython("R.confirm_assumptions()");
      postMessage({ type: "result", req: m.req, res: { ok: true } });
    } else if (m.type === "file") {
      py.globals.set("a_name", m.name);
      const path = py.runPython("str(R.dir / a_name)");
      postMessage({ type: "result", req: m.req, data: py.FS.readFile(path) });
    } else if (m.type === "call") {
      py.globals.set("a_key", m.key);
      const res = JSON.parse(py.runPython("call(a_key)"));
      const out = { type: "result", req: m.req, key: m.key, res };
      const sf = res.step_files;
      if (sf && sf.zip) out.stepZip = py.FS.readFile("/out/" + sf.zip);
      if (m.key === "G" && (res.status === "PASS" || res.status === "WARN")) {
        out.report = py.FS.readFile("/out/published/report.html", { encoding: "utf8" });
        out.zip = py.FS.readFile("/out/published.zip");
        out.docx = py.FS.readFile("/out/published/report.docx");
        out.pdf = py.FS.readFile("/out/published/report.pdf");
      }
      postMessage(out);
    }
  } catch (e) {
    postMessage({ type: "error", req: m.req, text: String(e.message || e).split("\n").filter(Boolean).pop() });
  }
};
