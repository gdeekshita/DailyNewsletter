#!/usr/bin/env python3
"""
Daily combined digest: world + AI, written by Claude, emailed to you.

Run locally:
    python digest.py --dry-run   # offline; writes digest_preview.html, no email sent
    python digest.py             # live; fetches feeds, calls Claude, sends email

Scheduled runs happen via .github/workflows/digest.yml (GitHub Actions).

Config (all optional except the secrets used in a live run):
    ANTHROPIC_API_KEY      your Anthropic API key           (live only)
    GMAIL_USER             the Gmail address that sends      (live only)
    GMAIL_APP_PASSWORD     a Gmail *app password*, not your login pw (live only)
    RECIPIENT              where to send it (default: GMAIL_USER)
    DIGEST_MODEL           default "claude-sonnet-5" (use "claude-haiku-4-5-20251001" to go cheaper)
    DIGEST_TZ              default "America/New_York"
    DIGEST_LOOKBACK_HOURS  default 26
    DIGEST_MAX_ITEMS       max stories pulled per section before Claude curates (default 12)
    DIGEST_NAME            masthead name (default "The Combined")
"""

import os
import re
import sys
import ssl
import html
import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from feeds import FEEDS

# ---------------------------------------------------------------- config
MODEL          = os.environ.get("DIGEST_MODEL", "claude-sonnet-5")
TZ_NAME        = os.environ.get("DIGEST_TZ", "America/New_York")
LOOKBACK_HOURS = int(os.environ.get("DIGEST_LOOKBACK_HOURS", "26"))
MAX_ITEMS      = int(os.environ.get("DIGEST_MAX_ITEMS", "12"))
DIGEST_NAME    = os.environ.get("DIGEST_NAME", "The Combined")

# ---------------------------------------------------------------- helpers
_TAG_RE = re.compile(r"<[^>]+>")


def strip_html(s: str) -> str:
    return html.unescape(_TAG_RE.sub("", s or "")).strip()


def strip_fences(s: str) -> str:
    """Remove a ```html ... ``` fence if the model added one anyway."""
    s = s.strip()
    if s.startswith("```"):
        lines = s.split("\n")[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines)
    return s.strip()


def now_local() -> datetime.datetime:
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo(TZ_NAME))
    except Exception:
        return datetime.datetime.now(datetime.timezone.utc)


def pretty_date(dt: datetime.datetime) -> str:
    # %-d (no leading zero) works on Linux/macOS, which is what CI uses.
    try:
        return dt.strftime("%A, %B %-d, %Y")
    except ValueError:
        return dt.strftime("%A, %B %d, %Y")


# ---------------------------------------------------------------- fetch
def fetch_entries(cutoff_utc):
    """Return {section: [items]} for stories newer than cutoff_utc."""
    import feedparser
    from time import mktime

    collected = {}
    for section, sources in FEEDS.items():
        items = []
        for name, url in sources:
            try:
                parsed = feedparser.parse(url)
            except Exception as exc:  # never let one bad feed kill the run
                print(f"[warn] could not read {name}: {exc}", file=sys.stderr)
                continue
            for entry in parsed.entries:
                stamp = entry.get("published_parsed") or entry.get("updated_parsed")
                if not stamp:
                    continue  # skip undated items so we don't resurface stale news
                pub = datetime.datetime.fromtimestamp(mktime(stamp), tz=datetime.timezone.utc)
                if pub < cutoff_utc:
                    continue
                items.append({
                    "source": name,
                    "title": strip_html(entry.get("title", "")),
                    "summary": strip_html(entry.get("summary", ""))[:400],
                    "link": entry.get("link", ""),
                    "published": pub,
                })
        items.sort(key=lambda x: x["published"], reverse=True)
        collected[section] = items[:MAX_ITEMS]
    return collected


def source_blob(collected) -> str:
    out = []
    for section, items in collected.items():
        out.append(f"## SECTION: {section}")
        for it in items:
            out.append(f"- ({it['source']}) {it['title']}")
            if it["summary"]:
                out.append(f"    {it['summary']}")
            out.append(f"    URL: {it['link']}")
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------- summarize
SYSTEM_PROMPT = """You are the editor of a personal daily briefing for one reader.
Voice: sharp, warm, plain-spoken, a little wry — think Morning Brew, not a press release. \
No hype, no "in today's fast-moving world," no emoji. Explain, don't cheerlead.

You will get raw stories grouped into SECTIONS. For each section, CURATE down to the 4-6 \
that genuinely matter and merge duplicates. Skip filler and pure clickbait.

Output an HTML FRAGMENT only (no <html>, <head>, <body>, no markdown, no code fences), \
using exactly these building blocks:

<p class="intro">One or two sentences setting up the day.</p>

For each section:
<h2>Section name</h2>
  then, per story:
  <div class="item">
    <a class="headline" href="STORY_URL">The headline, rewritten to be clear and specific</a>
    <p>2-4 sentences of what happened and the context a smart non-expert needs.</p>
    <p class="why"><span>Why it matters:</span> one crisp sentence.</p>   <!-- include only when it adds something -->
  </div>

End with:
<p class="watch"><span>One thing to watch:</span> a single forward-looking line.</p>

Keep the whole thing to a ~5 minute read. Always use the real STORY_URL from the input for each headline link."""


def summarize(collected, date_str: str) -> str:
    from anthropic import Anthropic

    client = Anthropic()  # reads ANTHROPIC_API_KEY from env
    user = (
        f"Today is {date_str}. Write today's briefing from these stories.\n\n"
        f"{source_blob(collected)}"
    )
    resp = client.messages.create(
        model=MODEL,
        max_tokens=3000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    return strip_fences(text)


# ---------------------------------------------------------------- render
def render_email(name: str, date_str: str, fragment: str) -> str:
    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  body {{ margin:0; padding:0; background:#f4f1ea; }}
  .wrap {{ max-width:600px; margin:0 auto; padding:28px 20px 48px; }}
  .card {{ background:#fffdf8; border:1px solid #e7e1d4; border-radius:14px;
           padding:34px 32px; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;
           color:#25211b; line-height:1.6; }}
  .masthead {{ font-family:Georgia,"Times New Roman",serif; font-size:30px; font-weight:700;
               letter-spacing:-0.5px; color:#1a1712; margin:0; }}
  .date {{ font-size:13px; text-transform:uppercase; letter-spacing:1.5px; color:#9a8f78;
           margin:6px 0 22px; }}
  .rule {{ height:3px; background:#c8552a; border:0; margin:0 0 24px; width:52px; border-radius:2px; }}
  .intro {{ font-size:16px; color:#4a4235; margin:0 0 26px; }}
  h2 {{ font-family:Georgia,serif; font-size:15px; text-transform:uppercase; letter-spacing:1.5px;
        color:#c8552a; border-bottom:1px solid #ece6d8; padding-bottom:6px; margin:34px 0 18px; }}
  .item {{ margin:0 0 22px; }}
  .headline {{ display:block; font-size:17px; font-weight:700; color:#1a1712; text-decoration:none;
               margin-bottom:5px; line-height:1.35; }}
  .headline:hover {{ color:#c8552a; }}
  .item p {{ margin:4px 0; font-size:15px; color:#3d372c; }}
  .why span, .watch span {{ color:#c8552a; font-weight:700; }}
  .why {{ font-size:14px; color:#6b6252; }}
  .watch {{ margin-top:30px; padding-top:18px; border-top:1px solid #ece6d8; font-size:15px; }}
  .foot {{ text-align:center; font-size:12px; color:#a89e88; margin-top:26px; }}
  a {{ color:#c8552a; }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <p class="masthead">{html.escape(name)}</p>
      <p class="date">{html.escape(date_str)}</p>
      <hr class="rule">
      {fragment}
    </div>
    <p class="foot">Assembled automatically each morning · edit feeds.py to retune your sources</p>
  </div>
</body>
</html>"""


# ---------------------------------------------------------------- send
def send_email(subject: str, html_body: str):
    user = os.environ["GMAIL_USER"]
    password = os.environ["GMAIL_APP_PASSWORD"]
    recipient = os.environ.get("RECIPIENT", user)

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = recipient
    msg.attach(MIMEText("This briefing is best viewed in an HTML-capable email client.", "plain"))
    msg.attach(MIMEText(html_body, "html"))

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
        server.login(user, password)
        server.sendmail(user, [recipient], msg.as_string())


# ---------------------------------------------------------------- sample (dry-run only)
SAMPLE_FRAGMENT = """<p class="intro">Markets exhaled after a softer inflation print, a coalition wobbled in Europe, and the AI labs spent the day one-upping each other on price. Here's the morning.</p>

<h2>The World</h2>
<div class="item">
  <a class="headline" href="https://example.com/inflation">Cooler inflation reading nudges rate-cut bets higher</a>
  <p>Consumer prices rose less than economists expected last month, the third straight month of easing. Traders now put better-than-even odds on a cut at the next central-bank meeting.</p>
  <p class="why"><span>Why it matters:</span> Cheaper borrowing tends to lift stocks and, eventually, the rates on your savings and loans.</p>
</div>
<div class="item">
  <a class="headline" href="https://example.com/coalition">Governing coalition frays over budget standoff</a>
  <p>Two parties threatened to walk over a spending dispute, raising the prospect of a snap election within months. Markets in the region dipped modestly on the uncertainty.</p>
</div>

<h2>AI</h2>
<div class="item">
  <a class="headline" href="https://example.com/pricing">A price war breaks out among frontier models</a>
  <p>A second major lab cut its flagship API price this week, undercutting rivals and signaling that raw capability is becoming a commodity while margins move to products built on top.</p>
  <p class="why"><span>Why it matters:</span> Cheaper models make it dramatically easier — and safer to budget — for teams to build AI into everyday workflows.</p>
</div>
<div class="item">
  <a class="headline" href="https://example.com/agents">Enterprise "agents" move from demo to deployment</a>
  <p>Several large firms reported putting task-completing AI agents into real back-office work, with cautious results: useful for narrow, well-defined jobs, still shaky on open-ended ones.</p>
</div>

<p class="watch"><span>One thing to watch:</span> whether this week's price cuts pressure the smaller labs into consolidation.</p>"""

SAMPLE_COLLECTED = {"The World": [{}, {}], "AI": [{}, {}]}


# ---------------------------------------------------------------- main
def main():
    dry = "--dry-run" in sys.argv
    local = now_local()
    date_str = pretty_date(local)
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=LOOKBACK_HOURS)

    if dry:
        fragment = SAMPLE_FRAGMENT
    else:
        collected = fetch_entries(cutoff)
        total = sum(len(v) for v in collected.values())
        print(f"Collected {total} stories across {len(collected)} sections.")
        if total == 0:
            print("Nothing fresh to send. Exiting without emailing.")
            return
        fragment = summarize(collected, date_str)

    html_email = render_email(DIGEST_NAME, date_str, fragment)

    if dry:
        with open("digest_preview.html", "w", encoding="utf-8") as fh:
            fh.write(html_email)
        print("Dry run complete — wrote digest_preview.html (no email sent).")
    else:
        send_email(f"{DIGEST_NAME} — {date_str}", html_email)
        print(f"Sent to {os.environ.get('RECIPIENT', os.environ.get('GMAIL_USER'))}.")


if __name__ == "__main__":
    main()
