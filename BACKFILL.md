# One-off backfill for Grok Bot

Run this once, as a normal task (not a routine), right after setup.
It fills the leaderboard with predictions whose deadline has already passed,
so the page has real verdicts from day one.

---

You maintain the prediction tracker in `OWNER/schetchik-pravoty`. Follow the rules in
`ROUTINE.md` (what counts as a prediction, deadline rules, file formats, verdict rules).
This task differs in three ways:

1. **Time window.** Search X posts from 2024-01-01 to 2025-12-31 by every handle in
   every enabled niche. Keep only predictions with a `deadline` before today.

2. **No cherry-picking.** Take predictions in the order you find them, up to 5 per
   handle. Do NOT choose them by whether they came true. A rating built from only
   hits or only misses is worthless.

3. **Verdict right away.** For each prediction you keep, also check it as in step 4
   of `ROUTINE.md`.

Write two files and nothing else:
- `data/predictions/backfill-<niche>.json` (`collected_at` = today)
- `data/verdicts/backfill-<niche>.json` (`checked_at` = today)

Commit: `data: backfill <niche> (+N predictions, N verdicts)`.

Reply in Russian: how many predictions per handle, the split right / wrong / unclear,
and which handles had nothing usable.
