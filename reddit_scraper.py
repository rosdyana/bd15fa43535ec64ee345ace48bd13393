"""Reddit thread scraper.

Reads Reddit search/listing URLs from threads.txt, scrolls each page to
collect every post link, then visits each post and saves its content and
full comment tree as a markdown file in the output/ folder.

Uses CloakBrowser (stealth Chromium, Playwright-compatible) to avoid bot
detection.
"""

import json
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from cloakbrowser import launch

BASE_DIR = Path(__file__).resolve().parent
THREADS_FILE = BASE_DIR / "threads.txt"
OUTPUT_DIR = BASE_DIR / "output"

HEADLESS = False               # set to True to hide the browser window
SCROLL_PAUSE = 2.0             # seconds to wait after each scroll
STABLE_SCROLLS = 3             # stop after this many scrolls with no new posts
MAX_SCROLLS = 150              # hard safety cap per search page
POST_DELAY_RANGE = (2.0, 4.5)  # random wait between posts (seconds)
COMMENT_LIMIT = 500            # max top-level comments fetched per post


def read_thread_urls():
    """Read URLs from threads.txt, skipping blanks, comments and duplicates."""
    if not THREADS_FILE.exists():
        print(f"ERROR: {THREADS_FILE.name} not found. Create it with one Reddit URL per line.")
        sys.exit(1)
    urls = []
    for line in THREADS_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and line not in urls:
            urls.append(line)
    return urls


def collect_post_urls(page, search_url):
    """Scroll a Reddit listing page until no new posts load; return post URLs."""
    page.goto(search_url, wait_until="domcontentloaded")
    time.sleep(3)

    seen = set()
    stable = 0
    for scroll in range(MAX_SCROLLS):
        hrefs = page.eval_on_selector_all(
            "a[href*='/comments/']",
            "els => els.map(e => e.getAttribute('href'))",
        )
        before = len(seen)
        for href in hrefs:
            m = re.search(r"(/r/[^/]+/comments/[a-z0-9]+)", href or "")
            if m:
                seen.add("https://www.reddit.com" + m.group(1))

        if len(seen) == before:
            stable += 1
            if stable >= STABLE_SCROLLS:
                break
        else:
            stable = 0
            print(f"    scrolled {scroll + 1}x, {len(seen)} posts found...")

        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(SCROLL_PAUSE)

    return seen


def fetch_post_json(page, post_url):
    """Fetch a post's JSON (post body + comment tree) through the browser."""
    json_url = f"{post_url}.json?limit={COMMENT_LIMIT}&depth=10&raw_json=1"
    for attempt in range(3):
        page.goto(json_url, wait_until="domcontentloaded")
        text = page.evaluate("() => document.body.innerText")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            wait = 15 * (attempt + 1)
            print(f"    page didn't return data (rate limit?), retrying in {wait}s...")
            time.sleep(wait)
    return None


def render_comments(children, depth=0):
    """Render a Reddit comment tree as nested markdown blockquotes."""
    lines = []
    skipped = 0
    quote = ">" * (depth + 1)
    for child in children:
        kind = child.get("kind")
        data = child.get("data", {})
        if kind == "more":
            skipped += data.get("count", 0)
            continue
        if kind != "t1":
            continue

        author = data.get("author") or "[deleted]"
        score = data.get("score", 0)
        body = (data.get("body") or "[deleted]").strip()

        lines.append(f"{quote} **u/{author}** · {score} points")
        lines.append(quote)
        for ln in body.splitlines():
            lines.append(f"{quote} {ln}" if ln.strip() else quote)
        lines.append("")

        replies = data.get("replies")
        if isinstance(replies, dict):
            sub_lines, sub_skipped = render_comments(
                replies["data"]["children"], depth + 1
            )
            lines.extend(sub_lines)
            skipped += sub_skipped
    return lines, skipped


def post_to_markdown(data):
    """Convert the Reddit JSON payload [post, comments] into a markdown doc."""
    post = data[0]["data"]["children"][0]["data"]
    comment_children = data[1]["data"]["children"]

    title = post.get("title", "(no title)")
    author = post.get("author") or "[deleted]"
    subreddit = post.get("subreddit", "")
    score = post.get("score", 0)
    num_comments = post.get("num_comments", 0)
    permalink = "https://www.reddit.com" + post.get("permalink", "")
    created = datetime.fromtimestamp(
        post.get("created_utc", 0), tz=timezone.utc
    ).strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        f"# {title}",
        "",
        f"- **Subreddit:** r/{subreddit}",
        f"- **Author:** u/{author}",
        f"- **Score:** {score} points",
        f"- **Posted:** {created}",
        f"- **Comments:** {num_comments}",
        f"- **Link:** {permalink}",
        "",
        "---",
        "",
    ]

    selftext = (post.get("selftext") or "").strip()
    if selftext:
        lines.append(selftext)
    elif not post.get("is_self", False):
        lines.append(f"(link post) {post.get('url', '')}")
    else:
        lines.append("(no text content)")
    lines += ["", "---", "", "## Comments", ""]

    comment_lines, skipped = render_comments(comment_children)
    if comment_lines:
        lines.extend(comment_lines)
    else:
        lines.append("(no comments)")
    if skipped:
        lines += ["", f"*({skipped} additional comments were not retrieved)*"]

    return "\n".join(lines) + "\n", post


def output_filename(post_url, post):
    """Build a safe filename like videoediting_1abc23_some_title.md."""
    post_id = post_url.rstrip("/").split("/")[-1]
    sub = (post.get("subreddit") or "reddit").lower()
    slug = re.sub(r"[^a-z0-9]+", "_", (post.get("title") or "").lower()).strip("_")
    return f"{sub}_{post_id}_{slug[:60]}.md"


def main():
    urls = read_thread_urls()
    if not urls:
        print(f"ERROR: {THREADS_FILE.name} is empty. Add one Reddit URL per line.")
        sys.exit(1)

    OUTPUT_DIR.mkdir(exist_ok=True)
    print(f"Found {len(urls)} thread list URL(s) in {THREADS_FILE.name}")
    print("Launching stealth browser...")
    browser = launch(headless=HEADLESS, humanize=True)
    page = browser.new_page()

    try:
        all_posts = []
        for i, url in enumerate(urls, 1):
            print(f"\n[{i}/{len(urls)}] Collecting posts from: {url}")
            for post_url in sorted(collect_post_urls(page, url)):
                if post_url not in all_posts:
                    all_posts.append(post_url)
            print(f"    done — {len(all_posts)} unique posts so far")

        print(f"\nTotal unique posts to scrape: {len(all_posts)}\n")

        saved = skipped = failed = 0
        for i, post_url in enumerate(all_posts, 1):
            print(f"[{i}/{len(all_posts)}] {post_url}")
            post_id = post_url.rstrip("/").split("/")[-1]
            existing = list(OUTPUT_DIR.glob(f"*_{post_id}_*.md"))
            if existing:
                print(f"    already saved, skipping ({existing[0].name})")
                skipped += 1
                continue
            data = fetch_post_json(page, post_url)
            if not data or not isinstance(data, list) or len(data) < 2:
                print("    FAILED to fetch, skipping")
                failed += 1
                continue

            markdown, post = post_to_markdown(data)
            out_path = OUTPUT_DIR / output_filename(post_url, post)
            out_path.write_text(markdown, encoding="utf-8")
            print(f"    saved {out_path.name}")
            saved += 1
            time.sleep(random.uniform(*POST_DELAY_RANGE))

        print(f"\nDone! {saved} saved, {skipped} already existed, {failed} failed.")
        print(f"Markdown files are in: {OUTPUT_DIR}")
    finally:
        browser.close()


if __name__ == "__main__":
    main()
