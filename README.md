# Reddit Scraper

Scrapes Reddit posts and **all their comments** into easy-to-read markdown files.

You give it a list of Reddit pages (for example search results), and it:

1. Opens each page in a stealth browser and **scrolls until every post has loaded**
2. Visits each post one by one
3. Saves the post text and its full comment tree as a `.md` file in the `output/` folder

It uses [CloakBrowser](https://github.com/CloakHQ/cloakbrowser) (a stealth version of Chrome driven by Playwright) so Reddit treats it like a normal visitor.

---

## How to run (macOS)

### First time only

1. Make sure **Python 3** is installed. Open the **Terminal** app, type `python3 --version` and press Enter.
   - If you see something like `Python 3.12.x` you're good.
   - If a popup asks to install developer tools, click **Install** — that installs Python for you.
   - Otherwise download Python from <https://www.python.org/downloads/>.
2. Double-click **`run.command`** in this folder.
   - If macOS says the file *"cannot be opened because it is from an unidentified developer"*: **right-click** `run.command` → **Open** → **Open**. You only need to do this once.
   - If double-clicking says *"permission denied"*: open Terminal, type `chmod +x ` (with a space after it), drag `run.command` into the window, and press Enter. Then double-click it again.
3. The first run downloads the stealth browser (~200 MB) and installs everything automatically. Be patient.
   - If macOS blocks the downloaded browser the first time it opens, go to **System Settings → Privacy & Security** and click **Open Anyway**, then run again.

### Every time after that

Just double-click **`run.command`**. A Terminal window shows the progress, and a browser window opens and does the scraping by itself — don't close it while it's working.

---

## Changing what gets scraped

Open **`threads.txt`** with TextEdit (right-click → Open With → TextEdit).

- Put **one Reddit URL per line**. The easiest way: search on reddit.com in your normal browser, then copy the address from the address bar and paste it in.
- Lines starting with `#` are notes and get ignored.
- Save the file, then run the scraper again.

## Where the results go

Each post becomes one markdown file in the **`output/`** folder, named like:

```
videoediting_1abc23_is_filmora_worth_it.md
```

Each file contains the post title, author, score, date, the post text, and all comments (nested replies are shown as nested quotes).

**Already-scraped posts are skipped** on the next run, so you can re-run anytime to pick up only new posts. To re-scrape a post from scratch, delete its file from `output/` first.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Window closes instantly / "permission denied" | Run the `chmod +x` step from the setup instructions above. |
| "Python 3 is not installed" | Install Python from <https://www.python.org/downloads/>, then run again. |
| macOS blocks the browser from opening | System Settings → Privacy & Security → **Open Anyway**. |
| Some posts say "FAILED to fetch" | Reddit rate-limited you. Just run it again later — finished posts are skipped automatically. |
| It seems stuck on "scrolling" | Big searches can have hundreds of results; give it a few minutes. It stops by itself when no new posts appear. |

## For technical users

- Config knobs (headless mode, scroll/delay timings, comment limit) are constants at the top of `reddit_scraper.py`.
- Post content + comments are fetched via Reddit's `.json` endpoint **through the stealth browser page** — more robust than scraping Reddit's shadow-DOM comment widgets, and it returns the complete nested comment tree.
- Very large threads may have more comments than Reddit returns in one response; the markdown file notes how many were not retrieved.
- Runs fine on Windows/Linux too: `python -m venv .venv`, `pip install -r requirements.txt`, `python reddit_scraper.py`.
