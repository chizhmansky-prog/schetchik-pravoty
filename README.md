# Who called it · Счётчик правоты

A public scoreboard of predictions made on X. **Grok Bot** collects new predictions every day,
checks old ones against public sources when their deadline passes, and commits plain JSON to this repo.
A GitHub Action turns that JSON into a ranked leaderboard on GitHub Pages.

No server, no database, no API bill: the repo is the database, Grok Bot is the worker.

## How it works

```
Grok Bot routine (daily)            GitHub Action                  GitHub Pages
  reads niches/*.yaml        →   tests + scripts/build.py     →   docs/index.html
  writes data/predictions/        validates, dedupes, joins         reads docs/data.json
  writes data/verdicts/           verdicts, ranks authors
```

- **What counts as a prediction:** specific, checkable with a public source, has a deadline. Rules in [`ROUTINE.md`](ROUTINE.md).
- **Verdicts:** `right`, `late` (happened after the deadline), `wrong` or `unclear`. Every verdict except `unclear` carries an evidence link. `late` counts as a miss but is shown separately; `unclear` is not scored.
- **Ranking:** lower bound of the Wilson score interval, minimum 3 checked calls. 3 out of 3 does not beat 40 out of 50.
- **Robust to bot mistakes:** a malformed file or record is skipped and listed under `warnings` in `docs/data.json`; the page keeps working.
- **Weekly digest:** [`DIGEST.md`](DIGEST.md) makes Grok Bot draft a "promises vs reality" post every Sunday. It only drafts; a human publishes. No automated posting or @mentions, per X automation rules.
- **Day-one data:** [`BACKFILL.md`](BACKFILL.md) is a one-off task that pulls 2024–2025 predictions whose deadline already passed, picked in the order found, not by outcome.

## Niches

Each file in [`niches/`](niches) is one topic: accounts, topics, discovery phrases, daily cap.
`tech` (AI and technology predictions) and `releases` (announced launch dates vs what shipped) are on. `crypto` is ready and switched off. A new niche is a new YAML file; no code changes.

## Setup

1. Create a public repo named `schetchik-pravoty` and push this folder to `main`.
2. **Settings → Pages:** deploy from branch `main`, folder `/docs`.
3. **Settings → Actions → General → Workflow permissions:** "Read and write".
4. Create a fine-grained GitHub token: only this repo, permission **Contents: read and write**. Give it to Grok Bot.
5. In Grok Bot, create a daily routine from `ROUTINE.md` and a weekly one from `DIGEST.md` (replace `OWNER`).
6. Run `BACKFILL.md` once as a normal task.

## Run locally

```bash
python -m pip install pytest
pytest -q
python scripts/build.py                                  # data/ → docs/data.json
python scripts/build.py examples/data /tmp/data.json     # demo data with fictional accounts
```

`examples/data` uses made-up handles (`@example_oracle` etc.) for testing the page only.

## Data format

`data/predictions/YYYY-MM-DD-<niche>.json`

```json
{"collected_at": "2026-12-07", "niche": "tech", "predictions": [
  {"author": "@handle", "post_url": "https://x.com/handle/status/123", "posted_at": "2026-12-06",
   "claim": "What exactly must happen, by when.", "quote": "optional", "deadline": "2027-12-31"}
]}
```

`data/verdicts/YYYY-MM-DD.json`

```json
{"checked_at": "2026-12-07", "verdicts": [
  {"post_url": "https://x.com/handle/status/123", "verdict": "wrong",
   "evidence_url": "https://...", "note": "What actually happened."}
]}
```

A prediction's identity is the X status id from `post_url`, so the same post collected twice counts once.

## Limits, honestly

- Grok Bot decides what counts as a prediction and how to judge it. Rules are strict, but it is still a model:
  every verdict links its source so anyone can check it.
- Accounts in `niches/tech.yaml` are a starting set. Handles that don't resolve are reported by the bot.

---

## Коротко по-русски (для владельца)

1. Создай публичный репо `schetchik-pravoty`, залей туда эту папку.
2. В настройках включи Pages (ветка `main`, папка `/docs`) и права Actions на запись.
3. Сделай fine-grained токен только на этот репо (Contents: read and write) и отдай его Grok Bot.
4. Создай в Grok Bot ежедневную рутину из `ROUTINE.md` и еженедельную из `DIGEST.md`, а `BACKFILL.md` запусти один раз.
   Бот только готовит черновики постов, публикуешь ты сам: автопостинг и автоотметки в X ведут к бану.
5. Новая ниша: скопируй `niches/tech.yaml`, поменяй аккаунты и темы, поставь `enabled: true`.

License: MIT
