#!/usr/bin/env python3
"""Generate crisp white-and-black editorial cards from docs/data.json for X and OpenGraph.

Usage:
  python3 scripts/make_x_card.py --mode leaderboard --out /workspace/pravda/x-cards/x-card-leaderboard.png
  python3 scripts/make_x_card.py --mode author --handle elonmusk --out /workspace/pravda/x-cards/x-card-author.png
  python3 scripts/make_x_card.py --mode og --out docs/og-preview.png
"""

from __future__ import annotations

import argparse
import html
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = REPO_ROOT / "docs" / "data.json"
SITE_URL = "chizhmansky-prog.github.io/schetchik-pravoty/"


def esc(val: object) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def find_chrome() -> str:
    for name in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError("No Chrome/Chromium binary found in PATH")


def render_html_to_png(html_text: str, out_path: Path, width: int, height: int, optimize_palette: bool = False) -> None:
    chrome = find_chrome()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="xcard_") as tmp:
        tmp_dir = Path(tmp)
        html_file = tmp_dir / "card.html"
        raw_png = tmp_dir / "raw.png"
        html_file.write_text(html_text, encoding="utf-8")

        cmd = [
            chrome,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            f"--window-size={width},{height}",
            f"--screenshot={raw_png}",
            html_file.as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
        if res.returncode != 0 or not raw_png.exists():
            raise RuntimeError(f"Chrome screenshot failed ({res.returncode}): {res.stderr.strip()}")

        img = Image.open(raw_png)
        if img.size != (width, height):
            img = img.crop((0, 0, min(width, img.width), min(height, img.height)))
        if optimize_palette:
            img = img.convert("RGB").quantize(colors=128, method=Image.Quantize.MEDIANCUT)
            img.save(out_path, format="PNG", optimize=True)
        else:
            img.convert("RGB").save(out_path, format="PNG", optimize=True)


BASE_CSS = """
  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    background: #ffffff;
    color: #111111;
    font-family: "Inter", "DejaVu Sans", "Liberation Sans", -apple-system, BlinkMacSystemFont, sans-serif;
    -webkit-font-smoothing: antialiased;
    overflow: hidden;
  }
  .mono {
    font-family: "IBM Plex Mono", "DejaVu Sans Mono", "Liberation Mono", ui-monospace, monospace;
    font-variant-numeric: tabular-nums;
  }
  .canvas {
    width: 100%;
    height: 100%;
    background: #ffffff;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .kicker {
    font-family: "IBM Plex Mono", "DejaVu Sans Mono", monospace;
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #555552;
  }
  h1 {
    margin: 8px 0 0;
    font-weight: 900;
    letter-spacing: -0.03em;
    line-height: 1.05;
    color: #111111;
  }
  h1 .accent { color: #dc2626; }
  .sub {
    margin: 10px 0 0;
    font-size: 18px;
    line-height: 1.4;
    color: #555552;
  }
  .kpis {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
  }
  .kpi {
    background: #111111;
    color: #ffffff;
    border-radius: 12px;
    padding: 18px 20px;
  }
  .kpi .n {
    font-size: 38px;
    font-weight: 900;
    line-height: 1.05;
    letter-spacing: -0.025em;
    font-variant-numeric: tabular-nums;
  }
  .kpi .n .g { color: #4ade80; }
  .kpi .n .r { color: #f87171; }
  .kpi .n .sep { color: #71717a; font-weight: 500; margin: 0 3px; }
  .kpi .l {
    margin-top: 7px;
    font-size: 14px;
    font-weight: 500;
    color: #a1a1aa;
  }
  .table-wrap {
    border: 1px solid #e4e4e0;
    border-radius: 10px;
    overflow: hidden;
    background: #ffffff;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-variant-numeric: tabular-nums;
  }
  thead th {
    background: #111111;
    color: #ffffff;
    font-family: "IBM Plex Mono", "DejaVu Sans Mono", monospace;
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    padding: 13px 16px;
    text-align: right;
  }
  thead th.left { text-align: left; }
  thead th.center { text-align: center; }
  tbody tr { border-bottom: 1px solid #e4e4e0; }
  tbody tr:last-child { border-bottom: none; }
  tbody tr:nth-child(even) { background: #fafaf9; }
  tbody td {
    padding: 12px 16px;
    font-size: 16px;
    text-align: right;
    color: #111111;
  }
  tbody td.left { text-align: left; }
  tbody td.center { text-align: center; }
  .c-green { color: #16a34a; font-weight: 700; }
  .c-red { color: #dc2626; font-weight: 700; }
  .c-amber { color: #d97706; font-weight: 700; }
  .c-muted { color: #787873; }
  .callout {
    background: #f6f6f5;
    border: 1px solid #e4e4e0;
    border-left: 5px solid #dc2626;
    border-radius: 8px;
    padding: 16px 20px;
    font-size: 16px;
    line-height: 1.45;
    color: #333330;
  }
  .callout strong { color: #111111; }
  .footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-top: 16px;
    border-top: 2px solid #111111;
    font-family: "IBM Plex Mono", "DejaVu Sans Mono", monospace;
    font-size: 14px;
    color: #555552;
  }
  .footer .url { color: #111111; font-weight: 700; }
  .pill {
    display: inline-block;
    font-family: "IBM Plex Mono", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    padding: 4px 9px;
    border-radius: 5px;
    white-space: nowrap;
  }
  .pill-right { background: #dcfce7; color: #166534; }
  .pill-wrong { background: #fee2e2; color: #991b1b; }
  .pill-late { background: #fef3c7; color: #92400e; }
  .pill-open { background: #f4f4f5; color: #3f3f46; }
"""


def pct(val: float | None) -> str:
    return "–" if val is None else f"{round(val * 100)}%"


def truncate(text: str, limit: int) -> str:
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return (cut or text[: limit - 1].rstrip()) + "…"


def build_leaderboard_html(data: dict) -> str:
    stats = data["stats"]
    preds = data["predictions"]
    shots = sum(1 for p in preds if p.get("screenshot"))
    dec31 = sum(1 for p in preds if p.get("deadline") == "2026-12-31")
    ranked = [r for r in data["leaderboard"] if r.get("ranked")]
    top_rows = ranked[:10]

    rows_html = []
    for idx, r in enumerate(top_rows, 1):
        acc = r.get("accuracy")
        acc_cls = "c-green" if (acc is not None and acc >= 0.6) else ("c-red" if (acc is not None and acc < 0.4) else "")
        open_n = r.get("pending", 0) + r.get("overdue", 0)
        rows_html.append(
            f"<tr>"
            f"<td class='center mono c-muted' style='font-weight:700'>{idx}</td>"
            f"<td class='left mono' style='font-weight:700'>{esc(r['author'])}</td>"
            f"<td class='mono {acc_cls}' style='font-weight:800'>{pct(acc)}</td>"
            f"<td class='mono c-green'>{r['right']}</td>"
            f"<td class='mono {'c-red' if r['wrong'] else 'c-muted'}'>{r['wrong']}</td>"
            f"<td class='mono {'c-amber' if r['late'] else 'c-muted'}'>{r['late']}</td>"
            f"<td class='mono c-muted'>{open_n}</td>"
            f"<td class='mono' style='font-weight:600'>{r['total']}</td>"
            f"</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
{BASE_CSS}
body {{ width: 1200px; height: 1240px; }}
.canvas {{ padding: 44px 48px 38px; gap: 22px; }}
h1 {{ font-size: 46px; }}
</style>
</head>
<body>
<div class="canvas">
  <div>
    <div class="kicker">Who called it · Public prediction scoreboard · {esc(stats.get("last_collected", ""))}</div>
    <h1>Tech &amp; Crypto Prediction <span class="accent">Scoreboard</span></h1>
    <p class="sub">Dated predictions from X — verified on deadline with archived tweet screenshots so nothing can be quietly deleted.</p>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="n">{stats["predictions"]}</div><div class="l">dated predictions</div></div>
    <div class="kpi"><div class="n">{stats["authors"]}</div><div class="l">tracked authors</div></div>
    <div class="kpi"><div class="n"><span class="g">{stats["right"]}</span><span class="sep">/</span><span class="r">{stats["wrong"]}</span></div><div class="l">right vs wrong · {stats.get("late", 0)} late</div></div>
    <div class="kpi"><div class="n">{shots}</div><div class="l">archived screenshots</div></div>
  </div>

  <div class="table-wrap">
    <table>
      <thead>
        <tr>
          <th class="center" style="width:54px">#</th>
          <th class="left">Author</th>
          <th>Accuracy</th>
          <th>Right</th>
          <th>Wrong</th>
          <th>Late</th>
          <th>Open</th>
          <th>Total</th>
        </tr>
      </thead>
      <tbody>
        {"".join(rows_html)}
      </tbody>
    </table>
  </div>

  <div class="callout">
    <strong>{dec31} predictions expire December 31, 2026</strong> — Grok, OpenAI, Tesla, BTC &amp; more.
    Full rankings use the Wilson score lower bound (min {data.get("min_resolved", 3)} checked calls) so lucky streaks don't beat volume.
  </div>

  <div class="footer">
    <span class="url">{SITE_URL}</span>
    <span>Open dataset · Verified daily · Screenshots archived</span>
  </div>
</div>
</body>
</html>"""


def build_author_html(data: dict, handle: str) -> str:
    norm = "@" + handle.lstrip("@").lower()
    row = next((r for r in data["leaderboard"] if r["author"].lower() == norm), None)
    if not row:
        raise ValueError(f"Author {norm} not found in data.json")

    ranked = [r for r in data["leaderboard"] if r.get("ranked")]
    rank_idx = next((i + 1 for i, r in enumerate(ranked) if r["author"].lower() == norm), None)
    rank_str = f"Rank #{rank_idx} of {len(ranked)} ranked" if rank_idx else f"Unranked ({row['resolved']}/{data.get('min_resolved', 3)} checked)"

    preds = [p for p in data["predictions"] if p["author"].lower() == norm]
    # Pick up to 6 most notable calls: prioritize wrong, late, right, then open (soonest deadline)
    priority = {"wrong": 0, "late": 1, "right": 2, "overdue": 3, "pending": 4, "unclear": 5}
    picked: list[dict] = []
    # Try to include a balanced mix: up to 2 wrong, 1 late, 2 right, 1 open
    buckets = {
        "wrong": [p for p in preds if p["status"] == "wrong"],
        "late": [p for p in preds if p["status"] == "late"],
        "right": [p for p in preds if p["status"] == "right"],
        "open": sorted([p for p in preds if p["status"] in ("pending", "overdue")], key=lambda x: x.get("deadline", "")),
    }
    for key, cap in (("wrong", 2), ("late", 1), ("right", 2), ("open", 1)):
        for item in buckets[key][:cap]:
            if item not in picked and len(picked) < 6:
                picked.append(item)
    if len(picked) < 6:
        rest = sorted(preds, key=lambda p: (priority.get(p["status"], 9), p.get("deadline", "")))
        for item in rest:
            if item not in picked and len(picked) < 6:
                picked.append(item)

    rows_html = []
    for p in picked:
        st = p["status"]
        pill_cls = {
            "right": "pill-right",
            "wrong": "pill-wrong",
            "late": "pill-late",
        }.get(st, "pill-open")
        st_label = "open" if st in ("pending", "overdue") else st
        note = ""
        if p.get("verdict") and p["verdict"].get("note"):
            note = truncate(p["verdict"]["note"], 108)
        else:
            if st == "overdue":
                note = "Deadline passed; awaiting verdict"
            elif st == "pending":
                note = "Awaiting deadline"
            else:
                note = "—"
        rows_html.append(
            f"<tr>"
            f"<td class='center' style='width:96px'><span class='pill {pill_cls}'>{esc(st_label)}</span></td>"
            f"<td class='left' style='font-weight:600;line-height:1.35'>{esc(truncate(p['claim'], 118))}</td>"
            f"<td class='mono c-muted' style='white-space:nowrap;width:128px'>{esc(p['deadline'])}</td>"
            f"<td class='left c-muted' style='font-size:14px;line-height:1.35;width:320px'>{esc(note)}</td>"
            f"</tr>"
        )

    open_n = row.get("pending", 0) + row.get("overdue", 0)
    clean_handle = row["author"].lstrip("@")
    acc_val = row.get("accuracy")
    acc_color = "#4ade80" if (acc_val is not None and acc_val >= 0.6) else ("#f87171" if (acc_val is not None and acc_val < 0.4) else "#ffffff")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
{BASE_CSS}
body {{ width: 1200px; height: 1120px; }}
.canvas {{ padding: 44px 48px 38px; gap: 22px; }}
h1 {{ font-size: 48px; }}
tbody td {{ padding: 14px 14px; font-size: 15px; vertical-align: middle; }}
</style>
</head>
<body>
<div class="canvas">
  <div>
    <div class="kicker">Who called it · Author receipt card · {esc(rank_str)}</div>
    <h1><span class="mono">{esc(row["author"])}</span> <span class="accent">— Track Record</span></h1>
    <p class="sub">Niches: {esc(", ".join(row.get("niches", [])))} · Every call logged with deadline and archived tweet screenshot.</p>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="n" style="color:{acc_color}">{pct(acc_val)}</div><div class="l">accuracy ({row["right"]}/{row["resolved"]} checked)</div></div>
    <div class="kpi"><div class="n"><span class="g">{row["right"]}</span><span class="sep">/</span><span class="r">{row["wrong"]}</span></div><div class="l">right vs wrong · {row["late"]} late</div></div>
    <div class="kpi"><div class="n">{open_n}</div><div class="l">open predictions</div></div>
    <div class="kpi"><div class="n">{row["total"]}</div><div class="l">total tracked calls</div></div>
  </div>

  <div class="table-wrap">
    <table>
      <thead>
        <tr>
          <th class="center">Verdict</th>
          <th class="left">Prediction</th>
          <th>Deadline</th>
          <th class="left">Outcome</th>
        </tr>
      </thead>
      <tbody>
        {"".join(rows_html)}
      </tbody>
    </table>
  </div>

  <div class="footer">
    <span class="url">{SITE_URL}#author={esc(clean_handle)}</span>
    <span>Showing {len(picked)} of {row["total"]} calls · Full receipts online</span>
  </div>
</div>
</body>
</html>"""


def build_og_html(data: dict) -> str:
    stats = data["stats"]
    preds = data["predictions"]
    shots = sum(1 for p in preds if p.get("screenshot"))
    ranked = [r for r in data["leaderboard"] if r.get("ranked")]
    # Pick 3 top ranked authors
    preview_rows = ranked[:3]
    rows_html = []
    for idx, r in enumerate(preview_rows, 1):
        open_n = r.get("pending", 0) + r.get("overdue", 0)
        rows_html.append(
            f"<tr>"
            f"<td class='center mono c-muted' style='font-weight:700'>{idx}</td>"
            f"<td class='left mono' style='font-weight:700'>{esc(r['author'])}</td>"
            f"<td class='mono c-green' style='font-weight:800'>{pct(r.get('accuracy'))}</td>"
            f"<td class='mono c-green'>{r['right']}</td>"
            f"<td class='mono {'c-red' if r['wrong'] else 'c-muted'}'>{r['wrong']}</td>"
            f"<td class='mono {'c-amber' if r['late'] else 'c-muted'}'>{r['late']}</td>"
            f"<td class='mono c-muted'>{open_n}</td>"
            f"<td class='mono' style='font-weight:600'>{r['total']}</td>"
            f"</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
{BASE_CSS}
body {{ width: 1200px; height: 630px; }}
.canvas {{ padding: 34px 44px 28px; gap: 18px; }}
h1 {{ font-size: 46px; margin-top: 6px; }}
.sub {{ font-size: 16px; margin-top: 6px; }}
.kpi {{ padding: 14px 18px; border-radius: 10px; }}
.kpi .n {{ font-size: 34px; }}
.kpi .l {{ font-size: 13px; margin-top: 5px; }}
thead th {{ padding: 9px 14px; font-size: 12px; }}
tbody td {{ padding: 9px 14px; font-size: 15px; }}
.footer {{ padding-top: 12px; font-size: 13px; }}
</style>
</head>
<body>
<div class="canvas">
  <div>
    <div class="kicker">Public prediction scoreboard · Updated daily</div>
    <h1>Who called it <span class="accent">— Scoreboard</span></h1>
    <p class="sub">Dated tech, AI, crypto, markets &amp; gaming predictions from X — verified on deadline with archived screenshots.</p>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="n">{stats["predictions"]}</div><div class="l">dated predictions</div></div>
    <div class="kpi"><div class="n">{stats["authors"]}</div><div class="l">tracked authors</div></div>
    <div class="kpi"><div class="n"><span class="g">{stats["right"]}</span><span class="sep">/</span><span class="r">{stats["wrong"]}</span></div><div class="l">right vs wrong · {stats.get("late", 0)} late</div></div>
    <div class="kpi"><div class="n">{shots}</div><div class="l">archived screenshots</div></div>
  </div>

  <div class="table-wrap">
    <table>
      <thead>
        <tr>
          <th class="center" style="width:48px">#</th>
          <th class="left">Top Ranked Authors</th>
          <th>Acc</th>
          <th>Right</th>
          <th>Wrong</th>
          <th>Late</th>
          <th>Open</th>
          <th>Total</th>
        </tr>
      </thead>
      <tbody>
        {"".join(rows_html)}
      </tbody>
    </table>
  </div>

  <div class="footer">
    <span class="url">{SITE_URL}</span>
    <span>Wilson score ranking · Open data.json</span>
  </div>
</div>
</body>
</html>"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate editorial visual cards from docs/data.json")
    ap.add_argument("--mode", choices=["leaderboard", "author", "og"], required=True)
    ap.add_argument("--handle", help="Author handle (required for --mode author)")
    ap.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Path to data.json")
    ap.add_argument("--out", type=Path, required=True, help="Output PNG path")
    args = ap.parse_args()

    data = json.loads(args.data.read_text(encoding="utf-8"))

    if args.mode == "leaderboard":
        html_text = build_leaderboard_html(data)
        render_html_to_png(html_text, args.out, 1200, 1240)
    elif args.mode == "author":
        if not args.handle:
            ap.error("--handle is required when --mode author")
        html_text = build_author_html(data, args.handle)
        render_html_to_png(html_text, args.out, 1200, 1120)
    elif args.mode == "og":
        html_text = build_og_html(data)
        render_html_to_png(html_text, args.out, 1200, 630, optimize_palette=True)

    size_kb = args.out.stat().st_size / 1024
    print(f"Wrote {args.out} ({size_kb:.1f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
