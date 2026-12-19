"""Merge Grok Bot's daily files into docs/data.json and rank authors.

Usage: python scripts/build.py [data_dir] [out_file]
Stdlib only. Bad input never stops the build: it is reported in "warnings".
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

MIN_RESOLVED = 3
VERDICTS = {"right", "wrong", "late", "unclear"}
# "late" = it happened, but after the deadline; scored as a miss, shown separately.
REQUIRED = ("author", "post_url", "posted_at", "claim", "deadline")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STATUS_RE = re.compile(r"/status(?:es)?/(\d+)")


def post_id(url: str) -> str:
    m = STATUS_RE.search(url or "")
    if m:
        return f"x:{m.group(1)}"
    return "u:" + hashlib.sha1((url or "").encode("utf-8")).hexdigest()[:12]


def wilson_lower(right: int, total: int, z: float = 1.96) -> float:
    """Lower bound of the Wilson score interval: 1/1 ranks below 8/10."""
    if total <= 0:
        return 0.0
    p = right / total
    denom = 1 + z * z / total
    centre = p + z * z / (2 * total)
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return (centre - margin) / denom


def _is_date(value) -> bool:
    if not isinstance(value, str) or not DATE_RE.match(value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def _load(path: Path, warnings: list[str]):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        warnings.append(f"{path.name}: unreadable JSON ({exc.__class__.__name__})")
        return None


def _files(folder: Path) -> list[Path]:
    return sorted(folder.glob("*.json")) if folder.is_dir() else []


def _collect_predictions(data_dir: Path, warnings: list[str]) -> dict[str, dict]:
    preds: dict[str, dict] = {}
    for path in _files(data_dir / "predictions"):
        doc = _load(path, warnings)
        if doc is None:
            continue
        items = doc.get("predictions") if isinstance(doc, dict) else None
        if not isinstance(items, list):
            warnings.append(f"{path.name}: no 'predictions' list")
            continue
        niche = str(doc.get("niche") or "tech").strip().lower()
        collected = doc.get("collected_at") if _is_date(doc.get("collected_at")) else path.stem
        for i, item in enumerate(items):
            where = f"{path.name} #{i + 1}"
            if not isinstance(item, dict):
                warnings.append(f"{where}: not an object")
                continue
            missing = [k for k in REQUIRED if not str(item.get(k) or "").strip()]
            if missing:
                warnings.append(f"{where}: missing {', '.join(missing)}")
                continue
            if not (_is_date(item["posted_at"]) and _is_date(item["deadline"])):
                warnings.append(f"{where}: dates must be YYYY-MM-DD")
                continue
            pid = post_id(item["post_url"])
            if pid in preds:
                continue  # first seen wins
            author = "@" + str(item["author"]).strip().lstrip("@")
            preds[pid] = {
                "id": pid,
                "niche": str(item.get("niche") or niche).strip().lower(),
                "author": author,
                "post_url": item["post_url"].strip(),
                "posted_at": item["posted_at"],
                "claim": str(item["claim"]).strip(),
                "quote": str(item.get("quote") or "").strip() or None,
                "deadline": item["deadline"],
                "screenshot": str(item.get("screenshot") or "").strip() or None,
                "collected_at": collected,
                "status": "pending",
                "verdict": None,
            }
    return preds


def _apply_verdicts(data_dir: Path, preds: dict[str, dict], warnings: list[str]) -> None:
    latest: dict[str, dict] = {}
    for path in _files(data_dir / "verdicts"):
        doc = _load(path, warnings)
        if doc is None:
            continue
        items = doc.get("verdicts") if isinstance(doc, dict) else None
        if not isinstance(items, list):
            warnings.append(f"{path.name}: no 'verdicts' list")
            continue
        file_date = doc.get("checked_at") if _is_date(doc.get("checked_at")) else path.stem
        for i, item in enumerate(items):
            where = f"{path.name} #{i + 1}"
            if not isinstance(item, dict) or not item.get("post_url"):
                warnings.append(f"{where}: verdict without post_url")
                continue
            verdict = str(item.get("verdict") or "").strip().lower()
            if verdict not in VERDICTS:
                warnings.append(f"{where}: verdict must be right|wrong|late|unclear, got '{verdict}'")
                continue
            pid = post_id(item["post_url"])
            if pid not in preds:
                warnings.append(f"{where}: no prediction for {item['post_url']}")
                continue
            checked = item.get("checked_at") if _is_date(item.get("checked_at")) else file_date
            prev = latest.get(pid)
            if prev is None or checked >= prev["checked_at"]:
                latest[pid] = {
                    "verdict": verdict,
                    "checked_at": checked,
                    "evidence_url": str(item.get("evidence_url") or "").strip() or None,
                    "note": str(item.get("note") or "").strip() or None,
                }
    for pid, info in latest.items():
        preds[pid]["status"] = info["verdict"]
        preds[pid]["verdict"] = info


def _leaderboard(preds: list[dict]) -> list[dict]:
    rows: dict[str, dict] = {}
    for p in preds:
        key = p["author"].lower()
        row = rows.setdefault(key, {
            "author": p["author"], "niches": set(), "total": 0,
            "right": 0, "wrong": 0, "late": 0, "unclear": 0, "pending": 0,
        })
        row["niches"].add(p["niche"])
        row["total"] += 1
        bucket = p["status"] if p["status"] in VERDICTS else "pending"
        row[bucket] += 1
    out = []
    for row in rows.values():
        resolved = row["right"] + row["wrong"] + row["late"]
        row["niches"] = sorted(row["niches"])
        row["resolved"] = resolved
        row["accuracy"] = round(row["right"] / resolved, 3) if resolved else None
        row["score"] = round(wilson_lower(row["right"], resolved), 4)
        row["ranked"] = resolved >= MIN_RESOLVED
        out.append(row)
    out.sort(key=lambda r: (not r["ranked"], -r["score"], -r["resolved"], r["author"].lower()))
    return out


def build(data_dir: Path, today: str | None = None, screenshots_dir: Path | None = None) -> dict:
    data_dir = Path(data_dir)
    today = today or date.today().isoformat()
    shots_dir = Path(screenshots_dir) if screenshots_dir is not None else data_dir.resolve().parent / "docs" / "screenshots"
    warnings: list[str] = []
    preds = _collect_predictions(data_dir, warnings)
    _apply_verdicts(data_dir, preds, warnings)
    items = list(preds.values())
    for p in items:
        if not p.get("screenshot") and shots_dir.is_dir():
            m = STATUS_RE.search(p["post_url"])
            if m and (shots_dir / f"{m.group(1)}.png").is_file():
                p["screenshot"] = f"screenshots/{m.group(1)}.png"
        if p["status"] == "pending" and p["deadline"] < today:
            p["status"] = "overdue"
    items.sort(key=lambda p: (p["collected_at"], p["posted_at"]), reverse=True)
    count = lambda s: sum(1 for p in items if p["status"] == s)  # noqa: E731
    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "min_resolved": MIN_RESOLVED,
        "niches": sorted({p["niche"] for p in items}),
        "stats": {
            "predictions": len(items),
            "right": count("right"),
            "wrong": count("wrong"),
            "late": count("late"),
            "unclear": count("unclear"),
            "pending": count("pending"),
            "overdue": count("overdue"),
            "authors": len({p["author"].lower() for p in items}),
            "last_collected": max((p["collected_at"] for p in items), default=None),
        },
        "leaderboard": _leaderboard(items),
        "predictions": items,
        "warnings": warnings,
    }


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[1]
    data_dir = Path(argv[1]) if len(argv) > 1 else root / "data"
    out_file = Path(argv[2]) if len(argv) > 2 else root / "docs" / "data.json"
    result = build(data_dir)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    s = result["stats"]
    print(f"{s['predictions']} predictions, {s['authors']} authors, "
          f"{len(result['warnings'])} warnings -> {out_file}")
    for w in result["warnings"]:
        print(f"  warning: {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
