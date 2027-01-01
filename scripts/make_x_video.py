#!/usr/bin/env python3
"""Generate an animated, square author receipt card for X.

Dependencies: ffmpeg, Chrome/Chromium, playwright (pip install playwright).
Usage:
  python3 scripts/make_x_video.py --handle haider1 --data docs/data.json --out video.mp4 --cover-out cover.png
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
import make_x_card as card  # noqa: E402

SIZE = 1080
FPS = 30
DURATION = 9
COVER_HOLD = 1.2
TRANSITION = .35
# Start the main animation slightly in, so the transition never reveals a blank card.
MAIN_OFFSET = .65
HOLD_START = COVER_HOLD - MAIN_OFFSET + 5.95
MAX_BYTES = 15_000_000

VIDEO_CSS = """
html, body { width: 1080px; height: 1080px; }
.canvas { width: 1080px; height: 1080px; padding: 38px 48px 34px; justify-content: flex-start; gap: 18px; }
header { flex: none; }
.kicker { font-size: 20px; letter-spacing: .09em; display: flex; justify-content: space-between; align-items: center; gap: 20px; }
.kicker > span:first-child { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kicker .selection { flex: none; letter-spacing: .02em; text-transform: none; font-weight: 500; }
h1 { font-size: 62px; line-height: 1.12; margin-top: 12px; white-space: nowrap; }
.kpis { display: flex; flex: none; }
.kpi { display: flex; align-items: center; width: 100%; padding: 16px 30px; gap: 30px; height: 140px; }
.kpi .n { font-size: 100px; line-height: 1; width: 270px; flex: none; letter-spacing: -0.04em; }
.breakdown { flex: 1; min-width: 0; }
.kpi .l { font-size: 29px; font-weight: 700; color: #fff; margin: 0 0 15px; line-height: 1.15; }
.counts { display: flex; flex-wrap: wrap; gap: 8px 24px; font-size: 25px; color: #d4d4d8; }
.counts b { color: #fff; font-weight: 700; }
.counts b.g { color: #4ade80; }
.counts b.r { color: #f87171; }
.table-wrap { flex: 1; min-height: 0; display: flex; flex-direction: column; border-radius: 12px; overflow: visible; }
.table-head { flex: none; background: #111; color: #fff; font-size: 19px; padding: 12px 24px;
  display: flex; justify-content: space-between; letter-spacing: .06em; text-transform: uppercase;
  border-radius: 11px 11px 0 0; font-weight: 600; }
.rows { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.row { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; justify-content: center;
  gap: 7px; padding: 8px 24px; border-bottom: 1px solid #e4e4e0; background: #fff; }
.row:nth-child(even) { background: #fafaf9; }
.row:last-child { border-bottom: 0; border-radius: 0 0 11px 11px; }
.content { min-width: 0; display: grid; grid-template-columns: minmax(0, 1fr) 160px;
  grid-template-rows: auto auto; column-gap: 20px; row-gap: 10px; align-items: center; }
.claim { grid-column: 1 / -1; font-size: 30px; font-weight: 650; line-height: 1.18; color: #111; overflow-wrap: anywhere; text-wrap: pretty; }
.meta { grid-column: 1; grid-row: 2; display: flex; align-items: baseline; gap: 14px; font-size: 21px; line-height: 1.2; color: #525250; }
.deadline { white-space: nowrap; font-size: 20px; }
.note { min-width: 0; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.note::before { content: "·"; margin-right: 17px; color: #a1a1aa; }
.stamp-cell { grid-column: 1 / -1; grid-row: 2; justify-self: end; display: flex; align-items: center; height: 36px; }
.pill { border: 3px solid currentColor; padding: 4px 12px; font-size: 24px; line-height: 1;
  letter-spacing: .02em; border-radius: 6px; text-align: center; opacity: 0; }
.pill-wrong { color: #dc2626; background: #fff1f2; }
.pill-right { color: #15803d; background: #f0fdf4; }
.pill-open { color: #52525b; background: #f4f4f5; }
.footer { flex: none; height: 54px; padding-top: 14px; justify-content: center; }
.footer .url { font-family: "Inter", "DejaVu Sans", sans-serif; font-size: 28px; font-weight: 700;
  letter-spacing: -.015em; white-space: nowrap; display: inline-block; }

.cover { position: fixed; inset: 0; z-index: 20; width: 1080px; height: 1080px;
  background: #fff; color: #111; padding: 52px 60px 56px; display: flex; flex-direction: column; }
.cover-label { flex: none; font-family: "IBM Plex Mono", "DejaVu Sans Mono", monospace;
  font-size: 25px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase;
  padding-bottom: 20px; border-bottom: 3px solid #111; }
.cover-handle { flex: none; margin-top: 30px; font-size: 140px; font-weight: 900;
  line-height: 1.04; letter-spacing: -.035em; white-space: nowrap; }
.cover-main { flex: 1; min-height: 0; display: flex; flex-direction: column; margin: 28px 0 32px; }
.cover-claim-area { flex: 1; min-height: 0; display: flex; align-items: center; }
.cover-claim { width: 100%; flex: none; font-size: 108px; font-weight: 900; line-height: 1.07;
  letter-spacing: -.035em; overflow-wrap: normal; word-break: normal; text-wrap: pretty; }
.cover-verdict { flex: none; height: 166px; margin-top: 20px; display: flex; align-items: center;
  justify-content: space-between; gap: 24px; }
.cover-deadline { font-size: 38px; line-height: 1.15; font-weight: 700; color: #333; max-width: 400px; }
.cover-overdue { display: block; font-size: 27px; line-height: 1.15; font-weight: 500; margin-top: 10px; }
.cover-stamp { flex: none; margin-right: 24px; border: 10px solid currentColor; border-radius: 16px;
  padding: 14px 30px 10px; font-size: 98px; line-height: 1; font-weight: 900;
  letter-spacing: -.015em; transform: rotate(-7deg); background: #fff; }
.cover-stamp.wrong { color: #dc2626; }
.cover-stamp.right { color: #15803d; }
.cover-stamp.late { color: #b45309; }
.cover-stamp.open { color: #52525b; }
.cover-stamp.unclear { color: #52525b; font-size: 76px; padding: 18px 24px; }
.cover-score { flex: none; background: #111; color: #fff; border-radius: 16px;
  padding: 30px 36px; font-size: 66px; font-weight: 900; line-height: 1.05;
  letter-spacing: -.035em; white-space: nowrap; }
[data-anim] { opacity: 0; }
"""

ANIMATION_JS = r"""
const cfg = window.VIDEO_CONFIG;
const clamp = x => Math.max(0, Math.min(1, x));
const prog = (t, start, duration) => clamp((t - start) / duration);
const ease = x => 1 - Math.pow(1 - x, 3);
const rows = [...document.querySelectorAll('.row')];
const header = document.querySelector('header');
const table = document.querySelector('.table-wrap');
const stats = document.querySelector('.kpis');
const footer = document.querySelector('.footer');
const accuracy = document.getElementById('accuracy');

function rowStart(i) {
  const interval = rows.length > 1 ? Math.min(.40, 1.60 / (rows.length - 1)) : 0;
  return .55 + i * interval;
}
function stampStart(i) {
  const interval = rows.length > 1 ? Math.min(.30, 1.20 / (rows.length - 1)) : 0;
  return 2.90 + i * interval;
}
function fade(el, p, x=0, y=0) {
  const e = ease(p);
  el.style.opacity = e;
  el.style.transform = `translate(${(1-e)*x}px, ${(1-e)*y}px)`;
}

function overflowRow(row) {
  const r = row.getBoundingClientRect();
  const s = getComputedStyle(row);
  const top = r.top + parseFloat(s.paddingTop);
  const bottom = r.bottom - parseFloat(s.paddingBottom) - parseFloat(s.borderBottomWidth);
  return ['.claim', '.meta', '.stamp-cell'].some(selector => {
    const el = row.querySelector(selector);
    const box = el.getBoundingClientRect();
    return box.top < top - 1 || box.bottom > bottom + 1 ||
           box.left < r.left || box.right > r.right;
  }) || row.getBoundingClientRect().bottom > table.getBoundingClientRect().bottom + 1;
}

window.prepare = async () => {
  await document.fonts.ready;
  for (const selector of ['h1', '.footer .url']) {
    const el = document.querySelector(selector);
    let size = parseFloat(getComputedStyle(el).fontSize);
    const available = document.querySelector('.canvas').clientWidth - 96;
    while (size > 18 && (el.getBoundingClientRect().width > available || el.scrollWidth > available)) {
      size -= 1;
      el.style.fontSize = size + 'px';
    }
  }
  if (cfg.start === 100 || cfg.accuracy === 100) accuracy.style.fontSize = '90px';
  // Keep the full claim. Try smaller readable type, then omit the last row.
  while (true) {
    let fits = false;
    for (const row of rows) row.querySelector('.claim').style.fontSize = '30px';
    for (const size of [30, 29, 28, 27, 26]) {
      for (const row of rows) {
        if (overflowRow(row) || table.scrollHeight > table.clientHeight + 1) {
          row.querySelector('.claim').style.fontSize = size + 'px';
        }
      }
      fits = !rows.some(overflowRow) && table.scrollHeight <= table.clientHeight + 1;
      if (fits) break;
    }
    if (fits || rows.length <= 1) break;
    // Keep resolved verdicts where possible and remove the longest remaining claim.
    const weight = row => row.querySelector('.claim').textContent.length +
      (row.querySelector('.pill-open') ? 1000 : 0);
    let index = 0;
    rows.forEach((row, i) => {
      if (weight(row) > weight(rows[index])) index = i;
    });
    rows.splice(index, 1)[0].remove();
  }
  const selection = document.querySelector('.selection');
  selection.textContent = `Showing ${rows.length} of ${cfg.total}`;
  const counts = document.querySelector('.counts');
  let countSize = 25;
  while (counts.scrollHeight > 40 && countSize > 20) {
    countSize--;
    counts.style.fontSize = countSize + 'px';
  }
  window.prepareCover();
};

const seekMain = t => {
  fade(header, prog(t, 0, .5), 0, -18);
  header.style.opacity = Math.max(.35, Number(header.style.opacity));
  fade(table, prog(t, .4, .35));
  rows.forEach((row, i) => {
    fade(row, prog(t, rowStart(i), .42), -55, 0);
    const p = prog(t, stampStart(i), .32);
    const stamp = row.querySelector('.pill');
    let scale;
    if (p < .65) {
      const q = ease(p / .65);
      scale = 1.65 - .71 * q;
    } else {
      scale = .94 + .06 * ease((p - .65) / .35);
    }
    stamp.style.opacity = clamp(p * 3);
    stamp.style.transform = `rotate(${-6 * (1-p) - 4}deg) scale(${scale})`;
    const note = row.querySelector('.note');
    if (note) note.style.opacity = ease(p);
  });
  fade(stats, prog(t, 4.30, .30), 0, 16);
  const p = prog(t, 4.50, 1.15);
  if (cfg.accuracy === null) {
    accuracy.textContent = 'N/A';
  } else {
    const value = cfg.start + (cfg.accuracy - cfg.start) * ease(p);
    accuracy.textContent = Math.round(p === 1 ? cfg.accuracy : value) + '%';
    accuracy.style.color = p >= 1 ? cfg.color : '#ffffff';
  }
  fade(footer, prog(t, 5.55, .35), 0, 12);
};

const cover = document.querySelector('.cover');
window.prepareCover = () => {
  const handle = cover.querySelector('.cover-handle');
  let size = 140;
  while (size > 30 && handle.scrollWidth > handle.clientWidth) {
    size -= 2;
    handle.style.fontSize = size + 'px';
  }
  const area = cover.querySelector('.cover-claim-area');
  const claim = cover.querySelector('.cover-claim');
  size = 116;
  claim.style.fontSize = size + 'px';
  while (size > 24 && (claim.getBoundingClientRect().height > area.clientHeight - 12 ||
                       claim.scrollWidth > claim.clientWidth)) {
    size -= 2;
    if (size < 36) claim.style.overflowWrap = 'anywhere';
    claim.style.fontSize = size + 'px';
  }
  const score = cover.querySelector('.cover-score');
  size = 66;
  while (size > 30 && score.scrollWidth > score.clientWidth) {
    size -= 2;
    score.style.fontSize = size + 'px';
  }
  window.seek(0);
};

window.seek = t => {
  if (t < cfg.coverHold) {
    cover.style.display = 'flex';
    cover.style.transform = 'none';
    seekMain(cfg.mainOffset);
    return;
  }
  const p = prog(t, cfg.coverHold, cfg.transition);
  if (p < 1) {
    const e = p * p * (3 - 2 * p);
    cover.style.display = 'flex';
    cover.style.transform = `translateY(${100 * e}%)`;
  } else {
    cover.style.display = 'none';
  }
  seekMain(t - cfg.coverHold + cfg.mainOffset);
};
"""


def filtered_data(data: dict, today: str | None = None) -> dict:
    """Always filter, including when the caller already supplies filtered data."""
    today = today or date.today().isoformat()
    result = copy.deepcopy(data)
    items = []
    for p in result.get("predictions", []):
        deadline = p.get("deadline") or ""
        claim = str(p.get("claim") or "")
        if deadline and deadline < "2026-01-01":
            continue
        if re.search(r"\b202[45]\b", claim) and not re.search(r"\b202[6-9]\b", claim):
            continue
        if p.get("status") == "pending" and deadline and deadline < today:
            p["status"] = "overdue"
        items.append(p)
    result["predictions"] = items
    result["leaderboard"] = build._leaderboard(items)
    result["stats"] = {
        "predictions": len(items),
        **{s: sum(1 for p in items if p.get("status") == s)
           for s in ("right", "wrong", "late", "unclear", "pending", "overdue")},
        "authors": len({p["author"].lower() for p in items}),
        "last_collected": max((p.get("collected_at") or "" for p in items), default=None),
    }
    result["niches"] = sorted({p["niche"] for p in items})
    return result


def pick_predictions(preds: list[dict], limit: int = 5) -> list[dict]:
    """Use the static card's priority, preferring claims that fit without cutting text."""
    buckets = {
        "wrong": [p for p in preds if p["status"] == "wrong"],
        "late": [p for p in preds if p["status"] == "late"],
        "right": [p for p in preds if p["status"] == "right"],
        "open": sorted(
            [p for p in preds if p["status"] in ("pending", "overdue")],
            key=lambda p: p.get("deadline", ""),
        ),
    }
    picked: list[dict] = []

    def add(p: dict) -> None:
        if len(picked) < limit and p not in picked:
            picked.append(p)

    # Stable ordering keeps the original order among readable claims.
    for key in buckets:
        buckets[key].sort(key=lambda p: len(str(p["claim"])) > 145)
    for key, cap in (("wrong", 1), ("late", 1), ("right", 1), ("open", 1), ("wrong", 2), ("right", 2)):
        existing = sum(1 for p in picked if p in buckets[key])
        for p in buckets[key]:
            if existing >= cap:
                break
            if p not in picked:
                add(p)
                existing += 1
    priority = {"wrong": 0, "late": 1, "right": 2, "overdue": 3, "pending": 4, "unclear": 5}
    for p in sorted(preds, key=lambda p: (
        len(str(p["claim"])) > 145, priority.get(p["status"], 9), p.get("deadline", "")
    )):
        add(p)
    return picked


def pick_cover_prediction(preds: list[dict]) -> dict:
    """Prefer a wrong or right verdict; otherwise choose the nearest open call."""
    def concise(p: dict):
        length = len(" ".join(str(p["claim"]).split()))
        # Keep long claims possible, but favour ones that can use very large type.
        return (length > 100, length // 30)

    resolved = [p for p in preds if p["status"] in ("wrong", "right")]
    if resolved:
        return min(resolved, key=lambda p: (
            concise(p)[0],
            0 if p["status"] == "wrong" else 1,
            concise(p)[1],
            p.get("deadline", ""),
        ))
    late = [p for p in preds if p["status"] == "late"]
    if late:
        return min(late, key=lambda p: (concise(p), p.get("deadline", "")))
    upcoming = [p for p in preds if p["status"] == "pending"]
    if upcoming:
        return min(upcoming, key=lambda p: p.get("deadline", ""))
    overdue = [p for p in preds if p["status"] == "overdue"]
    if overdue:
        return max(overdue, key=lambda p: p.get("deadline", ""))
    return min(preds, key=lambda p: (concise(p), p.get("deadline", "")))


def build_cover_html(row: dict, preds: list[dict]) -> str:
    esc = card.esc
    p = pick_cover_prediction(preds)
    st = p["status"]
    if st in ("wrong", "right", "late", "unclear"):
        label, cls = st.upper(), st
    else:
        label, cls = "OPEN", "open"

    deadline = p["deadline"]
    try:
        d = date.fromisoformat(deadline)
        months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
        deadline = f"{months[d.month - 1]} {d.day}, {d.year}"
    except ValueError:
        pass
    overdue = ('<span class="cover-overdue">Deadline passed; awaiting verdict</span>'
               if st == "overdue" else "")

    if row["resolved"]:
        score = f'{row["right"]} of {row["resolved"]} checked calls right'
    elif row["pending"]:
        n = row["pending"]
        score = f'{n} open call' + ("s" if n != 1 else "")
    else:
        n = row["unclear"]
        score = f'{n} unclear call' + ("s" if n != 1 else "")

    claim = " ".join(str(p["claim"]).split())
    return f"""<div class="cover">
  <div class="cover-label">WHO CALLED IT</div>
  <div class="cover-handle">{esc(row["author"])}</div>
  <div class="cover-main">
    <div class="cover-claim-area"><div class="cover-claim">{esc(claim)}</div></div>
    <div class="cover-verdict">
      <div class="cover-deadline">Due {esc(deadline)}{overdue}</div>
      <div class="cover-stamp {cls}">{label}</div>
    </div>
  </div>
  <div class="cover-score">{esc(score)}</div>
</div>"""


def build_video_html(data: dict, handle: str, today: str | None = None) -> str:
    data = filtered_data(data, today)
    clean = handle.strip().lstrip("@")
    norm = "@" + clean.lower()
    row = next((r for r in data["leaderboard"] if r["author"].lower() == norm), None)
    if row is None:
        raise ValueError(f"Author {norm} has no predictions after filtering")
    preds = [p for p in data["predictions"] if p["author"].lower() == norm]
    picked = pick_predictions(preds)
    esc = card.esc
    rows_html = []
    for p in picked:
        st = p["status"]
        overdue = st == "overdue"
        if st in ("right", "wrong", "late"):
            label = st.upper()
            cls = {"right": "pill-right", "wrong": "pill-wrong", "late": "pill-late"}[st]
        elif st == "unclear":
            label, cls = "UNCLEAR", "pill-open"
        else:
            label, cls = "OPEN", "pill-open"
        note = ""
        note_cls = "note"
        if overdue:
            note = "Deadline passed; awaiting verdict"
            note_cls += " overdue"
        elif st == "pending":
            note = "Awaiting deadline"
        elif st in ("right", "wrong", "late", "unclear"):
            raw = (p.get("verdict") or {}).get("note") or ""
            # Only include a short outcome if it fits; never show excluded years.
            if raw and len(raw) <= 43 and not re.search(r"\b202[45]\b", raw):
                note = raw
        note_html = f'<span class="{note_cls}">{esc(note)}</span>' if note else ""
        rows_html.append(
            f'<div class="row" data-anim><div class="content">'
            f'<div class="claim">{esc(" ".join(str(p["claim"]).split()))}</div>'
            f'<div class="meta"><span class="deadline mono">Due {esc(p["deadline"])}</span>'
            f'{note_html}</div>'
            f'<div class="stamp-cell"><span class="pill {cls}">{label}</span></div></div></div>'
        )

    acc = row["accuracy"]
    final = round(acc * 100) if acc is not None else None
    # Low accuracy counts down; otherwise count up from zero.
    start = 100 if final is not None and final < 40 else 0
    color = "#4ade80" if acc is not None and acc >= .6 else (
        "#f87171" if acc is not None and acc < .4 else "#ffffff"
    )
    open_n = row["pending"]
    counts = [
        f'<span><b class="g">{row["right"]}</b> right</span>',
        f'<span><b class="r">{row["wrong"]}</b> wrong</span>',
        f'<span><b>{open_n}</b> open</span>',
    ]
    for key in ("late", "unclear"):
        if row[key]:
            counts.append(f'<span><b>{row[key]}</b> {key}</span>')
    if row["resolved"]:
        summary = f'Accuracy across {row["resolved"]} checked prediction' + ('s' if row["resolved"] != 1 else '')
    else:
        summary = "No checked predictions yet"
    config = {
        "accuracy": final, "start": start, "color": color, "total": row["total"],
        "coverHold": COVER_HOLD, "transition": TRANSITION, "mainOffset": MAIN_OFFSET,
    }
    cover_html = build_cover_html(row, preds)
    config_json = json.dumps(config).replace("<", "\\u003c")
    clean = row["author"].lstrip("@")
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><style>{card.BASE_CSS}{VIDEO_CSS}</style></head>
<body>
<div class="canvas">
  <header data-anim>
    <div class="kicker"><span>Who called it · {esc(", ".join(row["niches"]))}</span>
      <span class="selection">Showing {len(picked)} of {row["total"]}</span></div>
    <h1><span class="mono">{esc(row["author"])}</span> <span class="accent">Track Record</span></h1>
  </header>
  <div class="table-wrap" data-anim>
    <div class="table-head mono"><span>Prediction</span><span>Verdict</span></div>
    <div class="rows">{''.join(rows_html)}</div>
  </div>
  <div class="kpis" data-anim>
    <div class="kpi">
      <div class="n" id="accuracy"></div>
      <div class="breakdown">
        <div class="l">{esc(summary)}</div>
        <div class="counts">{''.join(counts)}</div>
      </div>
    </div>
  </div>
  <div class="footer" data-anim>
    <span class="url">{esc(card.SITE_URL)}#author={esc(clean)}</span>
  </div>
</div>
{cover_html}
<script>window.VIDEO_CONFIG = {config_json};</script>
<script>{ANIMATION_JS}</script>
</body></html>"""


def render_video(html_text: str, out: Path, cover_out: Path | None = None) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found in PATH")
    out = out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".xvideo_", dir=out.parent) as tmp:
        tmpdir = Path(tmp)
        html_file = tmpdir / "card.html"
        html_file.write_text(html_text, encoding="utf-8")
        video = tmpdir / "video.mp4"
        log_path = tmpdir / "ffmpeg.log"
        cmd = [
            ffmpeg, "-y", "-loglevel", "error",
            "-f", "image2pipe", "-framerate", str(FPS), "-vcodec", "png", "-i", "-",
            "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-maxrate", "10M", "-bufsize", "10M",
            "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
            "-r", str(FPS), "-movflags", "+faststart", str(video),
        ]
        with log_path.open("wb") as log, sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=card.find_chrome(),
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--hide-scrollbars"],
            )
            proc = None
            try:
                page = browser.new_page(
                    viewport={"width": SIZE, "height": SIZE}, device_scale_factor=1
                )
                page.goto(html_file.as_uri(), wait_until="load")
                page.evaluate("window.prepare()")
                proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)
                cached = None
                cover_frame = None
                for i in range(FPS * DURATION):
                    t = i / FPS
                    if t < COVER_HOLD:
                        if cover_frame is None:
                            page.evaluate("t => window.seek(t)", t)
                            cover_frame = page.screenshot(type="png", animations="disabled")
                        frame = cover_frame
                    elif cached is None or t < HOLD_START:
                        page.evaluate("t => window.seek(t)", t)
                        frame = page.screenshot(type="png", animations="disabled")
                        if t >= HOLD_START:
                            cached = frame
                    else:
                        frame = cached
                    proc.stdin.write(frame)
                proc.stdin.close()
                code = proc.wait(timeout=60)
                if code != 0:
                    raise RuntimeError(f"ffmpeg failed ({code}): {log_path.read_text(errors='replace')}")
            except BrokenPipeError as exc:
                log.flush()
                raise RuntimeError(f"ffmpeg pipe failed: {log_path.read_text(errors='replace')}") from exc
            finally:
                if proc is not None and proc.poll() is None:
                    proc.kill()
                    proc.wait()
                browser.close()
        if video.stat().st_size >= MAX_BYTES:
            raise RuntimeError(f"Video exceeds 15 MB: {video.stat().st_size} bytes")
        if cover_out is not None:
            cover_out = cover_out.resolve()
            cover_out.parent.mkdir(parents=True, exist_ok=True)
            cover_out.write_bytes(cover_frame)
        video.replace(out)


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate a 9-second animated author receipt card with a cover frame")
    ap.add_argument("--handle", required=True, help="Author handle, with or without @")
    ap.add_argument("--data", type=Path, default=card.DEFAULT_DATA, help="Path to data.json")
    ap.add_argument("--out", type=Path, required=True, help="Output MP4 path")
    ap.add_argument("--cover-out", type=Path, help="Optional path to save the opening cover as PNG")
    args = ap.parse_args()
    try:
        data = json.loads(args.data.read_text(encoding="utf-8"))
        if args.cover_out is not None and (
            args.cover_out.resolve() in (args.out.resolve(), args.data.resolve())
        ):
            raise ValueError("--cover-out must differ from --out and --data")
        render_video(build_video_html(data, args.handle), args.out, args.cover_out)
        if args.cover_out is not None:
            print(f"Wrote {args.cover_out}")
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {args.out} ({args.out.stat().st_size / 1_000_000:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
