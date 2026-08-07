# The Combined — a daily world + AI briefing in your inbox

A tiny scheduled job that, every morning, pulls the last day's world and AI news from
RSS feeds, has Claude curate and write it up in a Morning-Brew-ish voice, and emails
the result to you. Runs free on GitHub Actions — no server to maintain.

```
feeds.py         your sources, grouped by section (edit freely)
digest.py        fetch -> curate with Claude -> render -> send
requirements.txt feedparser + anthropic
.github/workflows/digest.yml   the daily schedule
.env.example     template for local testing
```

## What you need

1. A **GitHub account** (free).
2. An **Anthropic API key** — console.anthropic.com → API keys. Add a few dollars of
   credit; this costs roughly **$0.50–$1.00 a month** at one email a day.
3. A **Gmail app password** (only if sending from Gmail). Turn on 2-step verification,
   then create an app password: https://myaccount.google.com/apppasswords. This is a
   16-character password *just for this script* — never your real login password.

## Setup (about 10 minutes)

1. **Make a new repository** and add these files (upload them, or `git clone`/`git push`).
2. **Add your secrets** in the repo: Settings → Secrets and variables → Actions → *New
   repository secret*. Add four:
   - `ANTHROPIC_API_KEY`
   - `GMAIL_USER` (the sending Gmail address)
   - `GMAIL_APP_PASSWORD`
   - `RECIPIENT` (where it should arrive — can be the same address)
3. **Test it now:** Actions tab → *Daily Digest* → *Run workflow*. Check your inbox in a
   minute. (The `workflow_dispatch` trigger exists so you can run it on demand anytime.)
4. **It's already scheduled** for 11:00 UTC daily. Change the `cron` line in
   `.github/workflows/digest.yml` to move the time (see the timezone note below).

## Test locally first (optional)

```bash
pip install -r requirements.txt

# Offline preview — no key, no email. Opens a sample in your browser:
python digest.py --dry-run          # writes digest_preview.html

# Real run from your machine (set the env vars first, e.g. via a .env you export):
python digest.py
```

## Make it yours

- **Sources:** edit `feeds.py`. Any RSS feed works; add sections by adding dict keys.
  Bad or moved feeds are skipped automatically, so nothing breaks.
- **Voice / format:** edit `SYSTEM_PROMPT` in `digest.py` — that's what decides tone,
  section structure, and whether it includes "Why it matters" lines.
- **Cheaper:** set `DIGEST_MODEL` to `claude-haiku-4-5-20251001`. **Nicer writing:** the
  default `claude-sonnet-5` already reads well.
- **Design:** the email's look lives in the `<style>` block inside `render_email()`.

## Notes & gotchas

- **Timezone:** GitHub cron is UTC only. `0 11 * * *` = 7 AM Eastern in summer, 6 AM in
  winter (the US clock change shifts it by an hour twice a year). Pick the UTC hour you want.
- **Scheduling isn't second-precise:** GitHub may run a scheduled job a few minutes late
  during busy periods. Fine for a morning email.
- **Inactivity:** GitHub disables scheduled workflows after ~60 days with **no repo
  activity**. If you go quiet, push any small commit (or click *Run workflow*) to re-arm it.
- **Quiet days:** if no feed has anything new in the window, the script exits without
  sending rather than mailing you an empty page.
