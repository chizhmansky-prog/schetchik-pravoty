import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from build import MIN_RESOLVED, build, post_id, wilson_lower  # noqa: E402


def write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(obj if isinstance(obj, str) else json.dumps(obj), encoding="utf-8")


def pred(author, status, deadline="2025-06-01", claim="Something happens"):
    return {
        "author": author,
        "post_url": f"https://x.com/{author.lstrip('@')}/status/{status}",
        "posted_at": "2024-03-01",
        "claim": claim,
        "deadline": deadline,
    }


def day(tmp, date, preds, niche="tech"):
    write(tmp / "predictions" / f"{date}.json",
          {"collected_at": date, "niche": niche, "predictions": preds})


def verdicts(tmp, date, items):
    write(tmp / "verdicts" / f"{date}.json", {"checked_at": date, "verdicts": items})


def v(author, status, verdict, date=None):
    item = {"post_url": f"https://x.com/{author.lstrip('@')}/status/{status}",
            "verdict": verdict, "evidence_url": "https://example.org/e", "note": "n"}
    if date:
        item["checked_at"] = date
    return item


def test_post_id_parses_status_and_ignores_host_and_query():
    assert post_id("https://x.com/a/status/123?s=20") == "x:123"
    assert post_id("https://twitter.com/b/status/123") == "x:123"
    assert post_id("not a url").startswith("u:")


def test_wilson_penalizes_small_samples():
    assert wilson_lower(1, 1) < wilson_lower(8, 10)
    assert wilson_lower(0, 0) == 0.0


def test_empty_data_dir_builds_cleanly(tmp_path):
    out = build(tmp_path)
    assert out["predictions"] == []
    assert out["leaderboard"] == []
    assert out["warnings"] == []


def test_malformed_file_becomes_warning(tmp_path):
    write(tmp_path / "predictions" / "2026-12-07.json", "{broken")
    day(tmp_path, "2026-12-08", [pred("@a", 1)])
    out = build(tmp_path)
    assert len(out["predictions"]) == 1
    assert any("2026-12-07.json" in w for w in out["warnings"])


def test_record_missing_fields_is_skipped_with_warning(tmp_path):
    bad = pred("@a", 1)
    del bad["claim"]
    day(tmp_path, "2026-12-07", [bad, pred("@a", 2)])
    out = build(tmp_path)
    assert [p["id"] for p in out["predictions"]] == ["x:2"]
    assert out["warnings"]


def test_duplicate_post_counted_once_first_seen_wins(tmp_path):
    day(tmp_path, "2026-12-07", [pred("@a", 1, claim="first")])
    day(tmp_path, "2026-12-08", [pred("@a", 1, claim="second")])
    out = build(tmp_path)
    assert len(out["predictions"]) == 1
    assert out["predictions"][0]["claim"] == "first"


def test_unknown_verdict_target_warns(tmp_path):
    day(tmp_path, "2026-12-07", [pred("@a", 1)])
    verdicts(tmp_path, "2026-12-08", [v("@a", 999, "right")])
    out = build(tmp_path)
    assert out["predictions"][0]["status"] in ("pending", "overdue")
    assert any("999" in w for w in out["warnings"])


def test_bad_verdict_value_warns(tmp_path):
    day(tmp_path, "2026-12-07", [pred("@a", 1)])
    verdicts(tmp_path, "2026-12-08", [v("@a", 1, "maybe")])
    out = build(tmp_path)
    assert out["warnings"]


def test_latest_verdict_wins(tmp_path):
    day(tmp_path, "2026-12-07", [pred("@a", 1)])
    verdicts(tmp_path, "2026-12-08", [v("@a", 1, "unclear")])
    verdicts(tmp_path, "2026-12-20", [v("@a", 1, "right")])
    out = build(tmp_path)
    assert out["predictions"][0]["status"] == "right"


def test_pending_past_deadline_is_overdue(tmp_path):
    day(tmp_path, "2026-12-07", [pred("@a", 1, deadline="2000-01-01"),
                                 pred("@a", 2, deadline="2999-01-01")])
    out = build(tmp_path, today="2026-12-07")
    status = {p["id"]: p["status"] for p in out["predictions"]}
    assert status == {"x:1": "overdue", "x:2": "pending"}


def test_leaderboard_needs_min_resolved_and_ranks_by_wilson(tmp_path):
    preds, vs = [], []
    # @steady: 8 right of 10
    for i in range(10):
        preds.append(pred("@steady", 100 + i))
        vs.append(v("@steady", 100 + i, "right" if i < 8 else "wrong"))
    # @lucky: 3 of 3 right (fewer data points)
    for i in range(3):
        preds.append(pred("@lucky", 200 + i))
        vs.append(v("@lucky", 200 + i, "right"))
    # @tiny: below MIN_RESOLVED
    for i in range(MIN_RESOLVED - 1):
        preds.append(pred("@tiny", 300 + i))
        vs.append(v("@tiny", 300 + i, "right"))
    day(tmp_path, "2026-12-07", preds)
    verdicts(tmp_path, "2026-12-08", vs)
    out = build(tmp_path)
    ranked = [row["author"] for row in out["leaderboard"] if row["ranked"]]
    assert ranked == ["@steady", "@lucky"]
    tiny = next(r for r in out["leaderboard"] if r["author"] == "@tiny")
    assert tiny["ranked"] is False


def test_unclear_does_not_count_as_resolved(tmp_path):
    day(tmp_path, "2026-12-07", [pred("@a", i) for i in range(3)])
    verdicts(tmp_path, "2026-12-08", [v("@a", i, "unclear") for i in range(3)])
    out = build(tmp_path)
    row = out["leaderboard"][0]
    assert row["unclear"] == 3 and row["ranked"] is False


def test_niches_listed(tmp_path):
    day(tmp_path, "2026-12-07", [pred("@a", 1)], niche="tech")
    day(tmp_path, "2026-12-08", [pred("@b", 2)], niche="crypto")
    out = build(tmp_path)
    assert out["niches"] == ["crypto", "tech"]


def test_late_counts_as_miss_but_is_reported_separately(tmp_path):
    day(tmp_path, "2026-12-07", [pred("@co", i) for i in range(4)], niche="releases")
    verdicts(tmp_path, "2026-12-08", [v("@co", 0, "right"), v("@co", 1, "late"),
                                      v("@co", 2, "late"), v("@co", 3, "wrong")])
    out = build(tmp_path)
    row = out["leaderboard"][0]
    assert (row["right"], row["late"], row["wrong"]) == (1, 2, 1)
    assert row["resolved"] == 4
    assert row["accuracy"] == 0.25
    assert out["stats"]["late"] == 2


def test_screenshot_preserved_and_autodiscovered(tmp_path):
    p1 = pred("@a", 111)
    p1["screenshot"] = "screenshots/custom.png"
    p2 = pred("@b", 222)
    p3 = pred("@c", 333)
    data_dir = tmp_path / "data"
    day(data_dir, "2026-12-07", [p1, p2, p3])
    shot_file = tmp_path / "docs" / "screenshots" / "222.png"
    shot_file.parent.mkdir(parents=True, exist_ok=True)
    shot_file.write_bytes(b"PNG")
    out = build(data_dir)
    by_id = {p["id"]: p["screenshot"] for p in out["predictions"]}
    assert by_id == {
        "x:111": "screenshots/custom.png",
        "x:222": "screenshots/222.png",
        "x:333": None,
    }
