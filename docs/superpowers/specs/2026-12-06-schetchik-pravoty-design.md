# Prediction Tracker (Счётчик правоты): design

## Intent
A public scoreboard of who on X actually predicts the future correctly. Grok Bot
(X Premium subscription, about 35 EUR/month) collects predictions every day and
checks old ones when their deadline passes. The GitHub repo is the database and
the showcase (for Grok for Builders and Slav's portfolio).

## Goals
- Daily collection for the `tech` niche (AI and technology), no crypto at start.
- New niche = one new file in `niches/`, no code changes.
- Leaderboard with data from day one, via a one-off backfill of 2024-2025 predictions.
- No server, no API spend. Grok Bot only writes JSON; a GitHub Action does the rest.

## Non-goals
- Live API pipeline on a VPS. Hermes and existing servers are not touched.
- Crypto at launch (later, via `niches/crypto.yaml`).

## Anti-goals
- A rating where 1 correct call out of 1 ranks first. Ranking must respect sample size.
- One malformed bot file breaking the whole page.

## Approaches considered
1. xAI API script on VPS (rejected: API billed separately from the subscription).
2. Live monitoring only (rejected: nothing to show for months).
3. **Picked:** Grok Bot routine writes daily JSON to the repo + backfill; Action
   validates, merges and ranks; GitHub Pages shows it.

## Data contract (what the bot writes)
- `data/predictions/YYYY-MM-DD.json`: `{"collected_at", "niche", "predictions": [...]}`,
  each prediction: `author, post_url, posted_at, claim, deadline` (+ optional `quote`).
- `data/verdicts/YYYY-MM-DD.json`: `{"checked_at", "verdicts": [...]}`,
  each verdict: `post_url, verdict (right|wrong|unclear), evidence_url, note`.
- Identity of a prediction = the X status id parsed from `post_url`.

## Left to the builder
Page styling, exact scoring formula (must penalize tiny samples).

## Update 2026-12-06: release promises
- New niche `releases`: announced launch dates vs what shipped, same rules for every company.
- New verdict `late` (shipped after the deadline): scored as a miss, shown separately.
- `DIGEST.md`: weekly "promises vs reality" drafts. The bot never posts or tags on X;
  the owner publishes by hand (X automation rules forbid unsolicited automated mentions
  and non-API site automation).
- Page: Missed / Kept tabs.
