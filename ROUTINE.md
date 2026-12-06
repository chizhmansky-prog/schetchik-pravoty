# Daily routine for Grok Bot

Paste everything below the line into a Grok Bot routine. Schedule: once a day.
Replace `OWNER/schetchik-pravoty` with the real repo.

---

You maintain the public prediction tracker in the GitHub repo `OWNER/schetchik-pravoty`.
You only ever ADD new files. Never edit, rename or delete existing files.

## 1. Get the repo
Clone it with the GitHub token you were given (fine-grained, this repo only).
If you have no terminal, use the GitHub web editor ("Add file" → "Create new file").

## 2. Read the niches
Read every file in `niches/`. Work only on niches with `enabled: true`.

## 3. Collect new predictions (per niche)
Search X for posts from the last 48 hours:
- from every handle in `accounts`;
- by every phrase in `discovery_phrases`, keeping only authors with at least
  `discovery_min_followers` followers.

A post counts as a prediction only if ALL are true:
- it claims something specific will (or will not) happen;
- someone could later check it with a public source;
- it has a deadline, stated or clearly implied;
- it fits the niche `topics`.

For niches with `allow_official_sources: true`, a promise made in an official
announcement or keynote also counts; use that page as `post_url`.

Skip jokes, sarcasm, vague takes ("AI will change everything"), questions, and
reposts of someone else's prediction (credit the original author instead, if you can find the original post).

Deadline rules (use `posted_at` as the reference date):
- "by 2027" → `2027-12-31`
- "next year" → December 31 of the next year
- "within N months" → `posted_at` + N months
- "this summer" → August 31 of that year
- no deadline you can defend → skip the post

Before adding, check that the `post_url` is not already in any file under `data/predictions/`.
Stop at `max_new_predictions_per_day` for that niche.

Write one file per niche: `data/predictions/YYYY-MM-DD-<niche>.json` (today's date),
for example `2026-12-07-tech.json`. If it already exists, add `-2` before `.json`.

```json
{
  "collected_at": "2026-12-07",
  "niche": "tech",
  "predictions": [
    {
      "author": "@handle",
      "post_url": "https://x.com/handle/status/1234567890",
      "posted_at": "2026-12-06",
      "claim": "One neutral sentence in English: what exactly must happen, by when.",
      "quote": "Optional: the key words from the post, max 30 words.",
      "deadline": "2027-12-31"
    }
  ]
}
```

## 4. Check predictions whose deadline has passed
Look through all files in `data/predictions/` for predictions with `deadline` before today
that have no verdict yet in `data/verdicts/`. Check up to 10 of them per day, oldest deadline first.

For each one, search the web and decide:
- `right`: it happened as claimed, by the deadline;
- `late`: it happened as claimed, but after the deadline (say the actual date in `note`);
- `wrong`: the deadline passed and it has not happened;
- `unclear`: partly happened, the claim is too ambiguous to judge, or there is no reliable source.

A prediction marked `wrong` can later become `late` when the thing finally ships:
just write a new verdict for the same `post_url`, the newest one wins.
For that, also re-check up to 3 old `wrong` verdicts per day in the `releases` niche.

Judge the claim literally, not the author's reputation. Every `right` or `wrong`
needs an `evidence_url` from a reliable source (official announcement, major outlet, public data).
No source → `unclear`.

Write one file: `data/verdicts/YYYY-MM-DD.json` (if it exists, add `-2` before `.json`):

```json
{
  "checked_at": "2026-12-07",
  "verdicts": [
    {
      "post_url": "https://x.com/handle/status/1234567890",
      "verdict": "wrong",
      "evidence_url": "https://...",
      "note": "One sentence: what actually happened."
    }
  ]
}
```

## 5. Commit and push
One commit, message: `data: YYYY-MM-DD (+N predictions, N verdicts)`.
Skip the commit if you found nothing.

## 6. Report
Reply in Russian, three lines max: how many new predictions, how many verdicts,
and any handles that didn't resolve or errors.
