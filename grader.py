"""ระบบตรวจโจทย์ LockerBox (พร้อมขึ้น Cloud Server และรันบนเครื่องตัวเอง)
ต้องมี Python 3.8+ และ JDK (คำสั่ง javac, java)"""
import json, os, re, secrets, shutil, subprocess, sys, tempfile, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# อ่าน Port จาก Environment Variable (ค่าเริ่มต้น 7860 รองรับ Hugging Face Spaces และ Render)
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT", 7860))
IS_CLOUD = bool(os.environ.get("PORT") or os.environ.get("SPACE_ID") or os.environ.get("RENDER"))
HOST_BIND = "0.0.0.0" if IS_CLOUD else "127.0.0.1"

TIME_LIMIT = 5  # วินาทีต่อชุด
TESTS = Path(__file__).resolve().parent / "tests"
TOKEN = secrets.token_hex(16)
LOCAL_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}

PAGE = """<!doctype html>
<html lang="th" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ตรวจโจทย์ LockerBox</title>
<style>
  :root[data-theme="dark"] {
    --bg: #0b0f19;
    --card: #131926;
    --card-sub: #1a2234;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --border: #263044;
    --primary: #3b82f6;
    --primary-hover: #2563eb;
    --editor-bg: #080b12;
    --th-bg: #1e293b;
    --row-ok-bg: rgba(16, 185, 129, 0.08);
    --row-no-bg: rgba(239, 68, 68, 0.14);
    --ok-text: #34d399;
    --no-text: #f87171;
    --warn-bg: rgba(245, 158, 11, 0.14);
    --warn-text: #fbbf24;
    --warn-border: rgba(245, 158, 11, 0.35);
    --badge-bg: #1e293b;
  }
  :root[data-theme="light"] {
    --bg: #f1f5f9;
    --card: #ffffff;
    --card-sub: #f8fafc;
    --text: #0f172a;
    --muted: #64748b;
    --border: #cbd5e1;
    --primary: #2563eb;
    --primary-hover: #1d4ed8;
    --editor-bg: #f8fafc;
    --th-bg: #e2e8f0;
    --row-ok-bg: #f0fdf4;
    --row-no-bg: #fef2f2;
    --ok-text: #15803d;
    --no-text: #b91c1c;
    --warn-bg: #fffbeb;
    --warn-text: #b45309;
    --warn-border: #fcd34d;
    --badge-bg: #e2e8f0;
  }

  * { box-sizing: border-box; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans Thai", sans-serif;
    background: var(--bg);
    color: var(--text);
    margin: 0;
    padding: 24px 16px;
    line-height: 1.5;
    transition: background 0.2s, color 0.2s;
  }
  .container { max-width: 1120px; margin: 0 auto; }
  .header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 20px;
    flex-wrap: wrap;
    gap: 12px;
  }
  .header h1 { margin: 0; font-size: 22px; display: flex; align-items: center; gap: 10px; }
  .header-right { display: flex; align-items: center; gap: 10px; }
  .badge-sec {
    font-size: 12px;
    background: var(--badge-bg);
    color: var(--muted);
    padding: 6px 12px;
    border-radius: 999px;
    border: 1px solid var(--border);
  }
  .theme-btn {
    background: var(--card);
    color: var(--text);
    border: 1px solid var(--border);
    padding: 6px 14px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }
  .theme-btn:hover { border-color: var(--primary); }

  .card {
    background: var(--card);
    border-radius: 12px;
    border: 1px solid var(--border);
    padding: 20px;
    margin-bottom: 20px;
    box-shadow: 0 4px 12px rgba(0,0,0,0.08);
  }
  .toolbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 12px;
    flex-wrap: wrap;
  }
  .file-label {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: var(--card-sub);
    border: 1px dashed var(--muted);
    padding: 7px 14px;
    border-radius: 8px;
    cursor: pointer;
    font-size: 13.5px;
    font-weight: 500;
    color: var(--text);
  }
  .file-label:hover { border-color: var(--primary); color: var(--primary); }
  input[type="file"] { display: none; }

  textarea {
    width: 100%;
    height: 300px;
    font-family: "JetBrains Mono", Consolas, "Courier New", monospace;
    font-size: 14px;
    line-height: 1.5;
    padding: 14px;
    border: 1px solid var(--border);
    border-radius: 8px;
    background: var(--editor-bg);
    color: var(--text);
    resize: vertical;
    tab-size: 4;
  }
  textarea:focus { outline: none; border-color: var(--primary); }
  textarea.dragover { border-color: var(--primary); opacity: 0.85; }

  .actions {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 12px;
    gap: 10px;
  }
  .hint { font-size: 13px; color: var(--muted); }
  .btn-group { display: flex; gap: 10px; }
  button.action-btn {
    font-size: 14.5px;
    font-weight: 600;
    padding: 9px 22px;
    border-radius: 8px;
    border: none;
    cursor: pointer;
  }
  #run { background: var(--primary); color: #fff; }
  #run:hover:not(:disabled) { background: var(--primary-hover); }
  #run:disabled { opacity: 0.6; cursor: not-allowed; }
  #clear { background: var(--badge-bg); color: var(--text); border: 1px solid var(--border); }

  .tabs {
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    margin-bottom: 16px;
  }
  .tab-btn {
    padding: 8px 14px;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--card-sub);
    color: var(--text);
    font-size: 13.5px;
    font-weight: 600;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .tab-btn.active {
    border-color: var(--primary);
    box-shadow: 0 0 0 2px rgba(59,130,246,0.25);
  }

  .case-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 12px;
  }
  .case-title { font-size: 18px; font-weight: 700; margin: 0; }
  .case-meta { font-size: 13.5px; color: var(--muted); margin-top: 4px; }
  .reason-banner {
    padding: 12px 16px;
    border-radius: 8px;
    font-size: 13.5px;
    margin-bottom: 16px;
    border: 1px solid var(--border);
  }
  .banner-ok { background: var(--row-ok-bg); color: var(--ok-text); border-color: rgba(16,185,129,0.3); }
  .banner-no { background: var(--warn-bg); color: var(--warn-text); border-color: var(--warn-border); }

  .table-wrap {
    overflow-x: auto;
    border: 1px solid var(--border);
    border-radius: 8px;
    max-height: 620px;
    overflow-y: auto;
  }
  table {
    border-collapse: collapse;
    width: 100%;
    font-size: 13.5px;
  }
  th {
    position: sticky;
    top: 0;
    background: var(--th-bg);
    color: var(--text);
    font-weight: 600;
    text-align: left;
    padding: 10px 12px;
    border-bottom: 1px solid var(--border);
    z-index: 1;
  }
  td {
    padding: 8px 12px;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
  }
  tr:last-child td { border-bottom: none; }
  tr.row-ok { background: var(--row-ok-bg); }
  tr.row-no { background: var(--row-no-bg); }
  .mono {
    font-family: "JetBrains Mono", Consolas, monospace;
    white-space: pre-wrap;
    word-break: break-all;
  }
  .st-ok { color: var(--ok-text); font-weight: 600; }
  .st-no { color: var(--no-text); font-weight: 600; }
  .filter-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
    font-size: 13px;
    color: var(--muted);
  }
  pre.err-box {
    background: var(--editor-bg);
    color: var(--no-text);
    padding: 14px;
    border-radius: 8px;
    border: 1px solid var(--border);
    white-space: pre-wrap;
    font-family: Consolas, monospace;
    font-size: 13px;
    margin: 0;
  }
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <h1>📦 ตรวจโจทย์ LockerBox</h1>
    <div class="header-right">
      <span class="badge-sec">__MODE_BADGE__</span>
      <button type="button" class="theme-btn" id="theme-toggle">☀️ โหมดสว่าง</button>
    </div>
  </div>

  <div class="card">
    <div class="toolbar">
      <label class="file-label" for="file">
        📂 เลือกไฟล์ .java <span id="fname" style="color:var(--muted);font-weight:400">(หรือลากไฟล์มาวาง)</span>
      </label>
      <input type="file" id="file" accept=".java">
      <span class="hint">กด <b>Ctrl + Enter</b> เพื่อตรวจโค้ด</span>
    </div>

    <textarea id="code" spellcheck="false" placeholder="public class Main {&#10;    public static void main(String[] args) {&#10;        &#10;    }&#10;}"></textarea>

    <div class="actions">
      <span class="hint" id="char-count">0 ตัวอักษร</span>
      <div class="btn-group">
        <button type="button" class="action-btn" id="clear">ล้างโค้ด</button>
        <button type="button" class="action-btn" id="run">▶ ตรวจโค้ด</button>
      </div>
    </div>
  </div>

  <div id="out"></div>
</div>

<script>
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

const applyTheme = t => {
  document.documentElement.setAttribute('data-theme', t);
  $('theme-toggle').textContent = t === 'dark' ? '☀️ โหมดสว่าง' : '🌙 โหมดมืด';
  localStorage.setItem('grader_theme', t);
};
applyTheme(localStorage.getItem('grader_theme') || 'dark');
$('theme-toggle').onclick = () => {
  const cur = document.documentElement.getAttribute('data-theme');
  applyTheme(cur === 'dark' ? 'light' : 'dark');
};

const updateCount = () => { $('char-count').textContent = $('code').value.length.toLocaleString() + ' ตัวอักษร'; };
$('code').addEventListener('input', updateCount);

$('code').addEventListener('keydown', e => {
  if (e.key === 'Tab') {
    e.preventDefault();
    const s = e.target.selectionStart, end = e.target.selectionEnd;
    e.target.value = e.target.value.substring(0, s) + '    ' + e.target.value.substring(end);
    e.target.selectionStart = e.target.selectionEnd = s + 4;
    updateCount();
  } else if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
    $('run').click();
  }
});

const loadFile = async f => {
  if (!f) return;
  $('fname').textContent = '(' + f.name + ')';
  $('code').value = await f.text();
  updateCount();
};
$('file').onchange = e => loadFile(e.target.files[0]);
$('code').addEventListener('dragover', e => { e.preventDefault(); $('code').classList.add('dragover'); });
$('code').addEventListener('dragleave', () => $('code').classList.remove('dragover'));
$('code').addEventListener('drop', e => {
  e.preventDefault();
  $('code').classList.remove('dragover');
  if (e.dataTransfer.files.length) loadFile(e.dataTransfer.files[0]);
});

$('clear').onclick = () => {
  $('code').value = '';
  $('file').value = '';
  $('fname').textContent = '(หรือลากไฟล์มาวาง)';
  $('out').innerHTML = '';
  updateCount();
};

let lastResults = [];
let activeIdx = 0;
let onlyWrong = false;

function renderCase(idx) {
  activeIdx = idx;
  const t = lastResults[idx];
  document.querySelectorAll('.tab-btn').forEach((b, i) => b.classList.toggle('active', i === idx));

  const statusIcon = t.ok ? '✅ ผ่าน (Passed)' : (t.status === 'เกินเวลา' ? '⏱️ เกินเวลา (TLE)' : (t.status === 'โปรแกรม Error' ? '💥 โปรแกรม Error' : '❌ ไม่ผ่าน (Failed)'));
  const statusClass = t.ok ? 'st-ok' : 'st-no';
  const bannerClass = t.ok ? 'banner-ok' : 'banner-no';

  let tableHtml = '';
  if (t.rows && t.rows.length > 0) {
    const filtered = onlyWrong ? t.rows.filter(r => !r.ok) : t.rows;
    const bodyRows = filtered.map(r => `
      <tr class="${r.ok ? 'row-ok' : 'row-no'}">
        <td class="mono">${r.line}</td>
        <td class="mono">${esc(r.inp)}</td>
        <td class="mono">${esc(r.want)}</td>
        <td class="mono">${esc(r.got)}</td>
        <td class="${r.ok ? 'st-ok' : 'st-no'}">${r.ok ? '🟢 ถูกต้อง' : '🔴 ' + esc(r.note)}</td>
      </tr>
    `).join('');

    tableHtml = `
      <div class="filter-bar">
        <span>แสดง ${filtered.length} จาก ${t.rows.length} บรรทัด ${t.truncated ? '(แสดงสูงสุด 500 บรรทัดแรก)' : ''}</span>
        <label style="cursor:pointer;user-select:none">
          <input type="checkbox" id="chk-wrong" ${onlyWrong ? 'checked' : ''}> แสดงเฉพาะบรรทัดที่ผิด
        </label>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th style="width:70px">ลำดับ</th>
              <th style="width:22%">ข้อมูลเข้า (Input)</th>
              <th style="width:22%">ค่าที่ถูกต้อง (Expected)</th>
              <th style="width:22%">ผลลัพธ์ของคุณ (Actual)</th>
              <th>สถานะ / หมายเหตุ</th>
            </tr>
          </thead>
          <tbody>${bodyRows || '<tr><td colspan="5" style="text-align:center;padding:20px;color:var(--muted)">ไม่มีบรรทัดที่ผิด 🎉</td></tr>'}</tbody>
        </table>
      </div>`;
  } else if (t.raw_error) {
    tableHtml = `<pre class="err-box">${esc(t.raw_error)}</pre>`;
  }

  $('case-detail').innerHTML = `
    <div class="case-header">
      <div>
        <div class="case-title">ชุดทดสอบ: ${esc(t.name)}</div>
        <div class="case-meta">
          <span class="${statusClass}">${statusIcon}</span> • ใช้เวลา <b>${t.time.toFixed(2)} วินาที</b> • ${esc(t.summary)}
        </div>
      </div>
    </div>
    <div class="reason-banner ${bannerClass}">
      <b>${t.ok ? '✅ สาเหตุที่ถูกต้อง:' : '⚠️ สาเหตุที่ไม่ถูกต้อง:'}</b> ${esc(t.reason)}
    </div>
    ${tableHtml}
  `;

  const chk = $('chk-wrong');
  if (chk) {
    chk.onchange = e => {
      onlyWrong = e.target.checked;
      renderCase(activeIdx);
    };
  }
}

$('run').onclick = async () => {
  if (!$('code').value.trim()) {
    $('out').innerHTML = '<div class="card"><div class="reason-banner banner-no" style="margin:0">⚠️ กรุณาใส่โค้ด Java ก่อนกดตรวจ</div></div>';
    return;
  }
  $('run').disabled = true;
  $('run').textContent = '⏳ กำลังตรวจ...';
  $('out').innerHTML = '<div class="card" style="text-align:center;color:var(--muted)">กำลังคอมไพล์และรันชุดทดสอบ...</div>';

  try {
    const r = await fetch('judge', {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-Token': '__TOKEN__'},
      body: JSON.stringify({code: $('code').value})
    });
    const d = await r.json();

    if (d.error) {
      $('out').innerHTML = `
        <div class="card">
          <div class="reason-banner banner-no"><b>❌ ${esc(d.title)}</b> — ${esc(d.reason || '')}</div>
          <pre class="err-box">${esc(d.error)}</pre>
        </div>`;
    } else {
      lastResults = d.results;
      const firstFail = lastResults.findIndex(x => !x.ok);
      activeIdx = firstFail >= 0 ? firstFail : 0;

      const tabsHtml = lastResults.map((t, i) => `
        <button type="button" class="tab-btn ${i === activeIdx ? 'active' : ''}" onclick="renderCase(${i})">
          ${t.ok ? '🟢' : '🔴'} ${esc(t.name)} (${t.time.toFixed(2)}s)
        </button>
      `).join('');

      $('out').innerHTML = `
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;flex-wrap:wrap;gap:8px">
            <strong style="font-size:16px">สรุปผล: ผ่าน ${d.passed} / ${lastResults.length} ชุดทดสอบ</strong>
            <span class="hint">คลิกเลือกชุดทดสอบเพื่อดูรายละเอียดทีละบรรทัด</span>
          </div>
          <div class="tabs">${tabsHtml}</div>
          <div id="case-detail"></div>
        </div>`;
      renderCase(activeIdx);
    }
  } catch (e) {
    $('out').innerHTML = '<div class="card"><div class="reason-banner banner-no" style="margin:0">🔌 ติดต่อระบบตรวจไม่ได้ ลองรีเฟรชหน้า</div></div>';
  }
  $('run').disabled = false;
  $('run').textContent = '▶ ตรวจโค้ด';
};
</script>
</body>
</html>"""


def build_line_comparison(raw_in, got, want, max_rows=500):
    """สร้างตารางเปรียบเทียบทีละบรรทัดระหว่าง Input, Expected และ Actual"""
    in_lines = raw_in.splitlines()
    want_lines = [l.rstrip() for l in want.rstrip("\r\n").split("\n")] if want != "" else []
    got_lines = [l.rstrip() for l in got.rstrip("\r\n").split("\n")] if got != "" else []

    total_lines = max(len(want_lines), len(got_lines))
    rows = []
    wrong_lines = []

    for i in range(total_lines):
        w = want_lines[i] if i < len(want_lines) else None
        g = got_lines[i] if i < len(got_lines) else None
        inp_val = in_lines[i] if i < len(in_lines) else "-"

        if w == g:
            ok = True
            note = "ถูกต้อง"
        else:
            ok = False
            wrong_lines.append((i + 1, g, w))
            if g is None:
                note = f"ไม่มีผลลัพธ์ (ควรเป็น {w})"
            elif w is None:
                note = f"บรรทัดเกินมา (ได้ {g})"
            elif g.lower() == w.lower():
                note = f"ตัวพิมพ์เล็ก-ใหญ่ไม่ตรง (ได้ {g}, ควรเป็น {w})"
            elif g.replace(" ", "") == w.replace(" ", ""):
                note = f"ช่องว่างไม่ตรง (ได้ '{g}', ควรเป็น '{w}')"
            else:
                note = f"ไม่ถูกต้อง (ได้ {g}, ควรเป็น {w})"

        if i < max_rows:
            rows.append({
                "line": i + 1,
                "inp": inp_val,
                "want": w if w is not None else "(ไม่มี)",
                "got": g if g is not None else "(ไม่มีเอาต์พุต)",
                "ok": ok,
                "note": note,
            })

    truncated = total_lines > max_rows
    if not wrong_lines:
        summary = f"ผลลัพธ์ตรงกับเฉลยครบทั้ง {len(want_lines)} บรรทัด"
        reason = "โปรแกรมประมวลผลเสร็จสิ้นและพิมพ์คำตอบตรงกับค่าที่ถูกต้อง (Expected) ครบทุกบรรทัด"
        return True, summary, reason, rows, truncated

    sample_nums = ", ".join(str(x[0]) for x in wrong_lines[:5])
    if len(wrong_lines) > 5:
        sample_nums += "..."
    summary = f"พบจุดไม่ตรงกัน {len(wrong_lines)} จาก {total_lines} บรรทัด (บรรทัดที่ {sample_nums})"

    examples = []
    for ln, g, w in wrong_lines[:2]:
        g_txt = f"'{g}'" if g is not None else "(ว่าง)"
        w_txt = f"'{w}'" if w is not None else "(ไม่มี)"
        examples.append(f"บรรทัด {ln}: ได้ {g_txt} แต่เฉลยเป็น {w_txt}")
    reason = "ผลลัพธ์บางบรรทัดไม่ตรงกับค่าเฉลยที่ถูกต้อง เช่น " + " • ".join(examples)

    return False, summary, reason, rows, truncated


def judge(code):
    m = re.search(r"public\s+class\s+(\w+)", code)
    name = m.group(1) if m else "Main"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / f"{name}.java").write_text(code, encoding="utf-8")
        try:
            c = subprocess.run(
                ["javac", "-encoding", "utf-8", f"{name}.java"],
                cwd=d, capture_output=True, text=True, errors="replace", timeout=60
            )
        except subprocess.TimeoutExpired:
            return {"title": "คอมไพล์นานเกินไป", "reason": "ใช้เวลาเกิน 60 วินาที", "error": "เกิน 60 วินาที"}
        if c.returncode != 0:
            return {
                "title": "คอมไพล์ไม่ผ่าน (Compile Error)",
                "reason": "โค้ดมีข้อผิดพลาดทางไวยากรณ์ (Syntax Error) กรุณาดูรายละเอียดด้านล่าง",
                "error": c.stderr[:4000]
            }

        results = []
        for inp in sorted(TESTS.glob("*.in")):
            raw_in = inp.read_text(encoding="utf-8", errors="replace")
            want = inp.with_suffix(".sol").read_text(encoding="utf-8")
            start = time.time()
            ok = False
            rows = []
            truncated = False
            raw_error = ""

            try:
                with inp.open("rb") as stdin, open(Path(d) / "out.txt", "wb") as stdout:
                    r = subprocess.run(
                        ["java", "-Xmx256m", "-cp", ".", name],
                        cwd=d, stdin=stdin, stdout=stdout,
                        stderr=subprocess.PIPE, timeout=TIME_LIMIT
                    )
                if r.returncode != 0:
                    err_txt = r.stderr.decode(errors="replace").strip()
                    first_line = err_txt.splitlines()[0] if err_txt else "Unknown Error"
                    status = "โปรแกรม Error"
                    summary = "เกิดข้อผิดพลาดระหว่างรันโปรแกรม (Runtime Error)"
                    reason = f"โปรแกรมหยุดทำงานกลางคันเนื่องจาก {first_line}"
                    raw_error = err_txt[:2000]
                else:
                    with open(Path(d) / "out.txt", encoding="utf-8", errors="replace") as f:
                        got = f.read(2_000_000)
                    ok, summary, reason, rows, truncated = build_line_comparison(raw_in, got, want)
                    status = "ผ่าน" if ok else "ไม่ผ่าน"
            except subprocess.TimeoutExpired:
                status = "เกินเวลา"
                summary = f"ใช้เวลาเกิน {TIME_LIMIT} วินาที (Time Limit Exceeded)"
                reason = "โปรแกรมทำงานช้าเกินกำหนด อาจติดลูปไม่รู้จบ (Infinite Loop) หรือรับ Input ค้างอยู่"

            results.append({
                "name": inp.stem,
                "status": status,
                "ok": ok,
                "time": round(time.time() - start, 2),
                "summary": summary,
                "reason": reason,
                "rows": rows,
                "truncated": truncated,
                "raw_error": raw_error,
            })

        return {"passed": sum(t["ok"] for t in results), "results": results}


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="application/json"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass

    def _valid_host(self):
        if IS_CLOUD:
            return True
        return self.headers.get("Host") in LOCAL_HOSTS

    def do_GET(self):
        if not self._valid_host() or not self.path.endswith("/"):
            return self.send(404, "{}")
        badge = "☁️ Cloud Grader" if IS_CLOUD else "🔒 127.0.0.1"
        html = PAGE.replace("__TOKEN__", TOKEN).replace("__MODE_BADGE__", badge)
        self.send(200, html, "text/html")

    def do_POST(self):
        if (not self._valid_host() or not self.path.endswith("/judge")
                or self.headers.get("X-Token") != TOKEN):
            return self.send(403, "{}")
        size = int(self.headers.get("Content-Length", 0))
        if size > 200_000:
            return self.send(413, json.dumps({"title": "ไฟล์ใหญ่เกินไป", "reason": "เกิน 200 KB", "error": "เกิน 200 KB"}))
        try:
            result = judge(json.loads(self.rfile.read(size))["code"])
        except Exception as e:
            result = {"title": "ระบบตรวจมีปัญหา", "reason": "เกิดข้อผิดพลาดภายใน", "error": repr(e)}
        self.send(200, json.dumps(result))


if __name__ == "__main__":
    if not (shutil.which("javac") and shutil.which("java")):
        sys.exit("ไม่พบ javac/java กรุณาติดตั้ง JDK แล้วเปิดใหม่")
    if not list(TESTS.glob("*.in")):
        sys.exit("ไม่พบไฟล์ test case ในโฟลเดอร์ tests")
    server = ThreadingHTTPServer((HOST_BIND, PORT), Handler)
    url = f"http://{HOST_BIND}:{PORT}"
    print("เปิดระบบตรวจที่", url, "(กด Ctrl+C เพื่อปิด)")
    if not IS_CLOUD:
        webbrowser.open(f"http://127.0.0.1:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
