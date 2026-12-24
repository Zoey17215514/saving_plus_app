# Saving Plus

A complete personal money manager for everyone, inspired by the Money Manager app.
Python + a modern CustomTkinter interface. Your data stays on your own computer.

## What it can do

| Page | What you get |
|---|---|
| **Dashboard** | Month income / expense / balance, 6-month chart, spending ring, recent entries |
| **Transactions** | Grouped by day; search; filter Income / Expense / Transfer; **All time** switch |
| **Calendar** | Income and expense on every day; click a day to review or add entries |
| **Summary** | A whole year: totals, month-by-month chart and table (click a month to open it) |
| **Stats** | Where your money goes, ranked by category (expense or income) |
| **Budget** | Monthly limit per category; orange at 80%, red when over |
| **Goals** | Savings goals with progress, deadline and "save about X per month" |
| **Recurring** | Rent, salary, subscriptions: added automatically on their dates |
| **Accounts** | Cash, Bank, Card or your own; starting balances; rename/edit; transfers |
| **Settings** | Light/Dark theme, any currency, your own categories, PIN lock, CSV import/export, backup/restore |

Handy: **Ctrl+N** adds a transaction. In the Add window choose **Repeat** to make it recurring.
Press **Settings → Load sample data** to try everything with demo data.

## Run it (three ways)

**1. PyCharm (developers)**
File → Open → this folder → accept "install requirements" → right-click `main.py` → Run.

**2. Double-click (no PyCharm)**
- Windows: double-click `run_windows.bat` (first run installs what it needs)
- macOS / Linux: `./run_mac_linux.sh`

**3. A real app file you can give to anyone (no Python needed)**
- Windows: double-click `build_windows.bat` → get `dist\SavingPlus.exe`
  (optional installer: open `installer.iss` in the free Inno Setup and press Compile)
- macOS / Linux: `./build_mac_linux.sh`

A Windows `.exe` must be built on Windows, a Mac app on a Mac.

## Where is my data?

In your user folder, so it survives updates and moving the app:
- Windows `%APPDATA%\SavingPlus\saving_plus.db`
- macOS `~/Library/Application Support/SavingPlus/`
- Linux `~/.local/share/SavingPlus/`

If the program ever shows an error, the details are saved in `saving_plus.log` in that folder.
Use **Settings → Back up database** now and then. Version 1 data (the `data/` folder) is copied
over automatically the first time you start version 2.

**PIN lock:** keeps other people out of the app. It does not encrypt the data file. If you forget
the PIN, restore a backup made before you set it, or delete the `pin_hash` entry from the database.

## Project layout

```
main.py  main.pyw          start the app
run_windows.bat  run_mac_linux.sh   double-click launchers
build_windows.bat  build_mac_linux.sh  make a standalone app (PyInstaller)
installer.iss              optional Windows installer (Inno Setup)
assets/                    icon.png, icon.ico  (recreate with tools_make_icon.py)
saving_plus/
  config.py                names, default categories, colours, data folder
  database.py              ALL data code: SQLite, recurring, goals, PIN, import/export/restore
  utils.py                 money/date helpers
  ui/  app.py (window, sidebar, lock, toasts)   one file per page:
       dashboard, transactions, calendar_view, summary, stats, budget,
       goals, recurring, accounts, settings
       dialogs.py (add/edit pop-ups)  charts.py  widgets.py  theme.py  lock.py
tests/test_database.py     21 tests:  python -m unittest discover -s tests -v
```

## Ideas for next steps

Photos on receipts, per-account currencies, reminders/notifications, a phone or web version.


---

# Saving Plus — Web version (host it with Cloudflare)

The same app, in the browser, with real accounts so many people can use it at once.

## Run it
```
pip install -r requirements-web.txt
python server.py                                  # terminal 1
cloudflared tunnel --url http://localhost:5000    # terminal 2
```
`cloudflared` prints a link like `https://something.trycloudflare.com`. Share that link.
In PyCharm: right-click `server.py` > Run. (Or double-click `start_public.bat` to do both steps.)
Test locally first at http://localhost:5000.

## Good to know
- **Each person gets their own private account and database** (`web_data/users/`). Passwords are hashed.
- **You (the host) can technically read everyone's data** because it sits on your PC. Tell users that, and do not host other people's data you can't look after. Back up `web_data/`.
- **The quick-tunnel link changes every time you restart** and stops when your PC sleeps or you close the window. For a permanent link you need a free Cloudflare account and a *named tunnel* with your own domain.
- **Limit who can sign up** before sharing widely: set `SAVING_PLUS_INVITE_CODE=yourword` (then people need that word to register), or `SAVING_PLUS_ALLOW_SIGNUP=0` to close sign-up. `SAVING_PLUS_MAX_USERS` (default 200) caps accounts.
- Built-in protection: CSRF tokens, login lockout after repeated wrong passwords, secure cookies over https, strict security headers, upload size limit.
- Not included: password reset by email (an account with a forgotten password cannot be recovered; the owner can use Backup/Export).
- Tests: `python tests/test_web.py` and `python -m unittest tests.test_database`.

## Android app
See `android-app/README.md`. It is a phone app that connects to this web server, so all your phones share the same data.

## AI Assistant tab
Type in plain words ("lunch 12.50 yesterday", "change my last coffee to 5.20", "how much did I spend on food?") and the assistant adds or edits your records. It works on the website and in the Android app.

**Turn it on with a FREE Google Gemini key**
1. Go to https://aistudio.google.com, sign in with a Google account, click "Get API key" and create one.
2. Set it before starting the server: `set GEMINI_API_KEY=your-key` (Windows) / `export GEMINI_API_KEY=your-key` (Mac/Linux).
   In PyCharm: Run > Edit Configurations > Environment variables. Then `python server.py`; the banner shows "AI Assistant: ON".

Prefer Claude? Set `ANTHROPIC_API_KEY` instead (paid). If both are set, add `SAVING_PLUS_AI_PROVIDER=gemini` or `anthropic`.

- Adds and edits happen straight away and show an **Undo** button. **Deletes always wait for you to press Confirm.**
- Default models: `gemini-3.5-flash-lite` (free tier) or `claude-haiku-5-5`. Change with `SAVING_PLUS_AI_MODEL`.
- Each user gets 40 messages/day (`SAVING_PLUS_AI_DAILY_LIMIT`). The free Gemini tier also has its own Google rate limits.
- **Privacy:** to answer, account/category names and the records it looks up are sent to the AI company. On Google's free tier, Google says it may use that data to improve its products. Don't use the free tier if that bothers you.
- Tests (fake AI, no key needed): `python tests/test_assistant.py` and `python tests/test_assistant_gemini.py`.

---

# Saving Plus for PC (one app, nothing else to install)

`SavingPlus.exe` is a single file. Double-click it and the app opens in its own window.
No Python, no Node.js, no server, no login screen. Your data is kept in `%APPDATA%\SavingPlus\web`.

## Build the .exe (you do this once, then share the file)
**Easiest - GitHub builds it for you (no setup on your PC):**
1. Put this project in a GitHub repository.
2. Actions > "Build Windows app (SavingPlus.exe)" > Run workflow.
3. When it finishes, download `SavingPlus-windows` and unzip it. That is your `SavingPlus.exe`.

**Or on your own Windows PC:** install Python **3.12 or 3.13** (not newer), then double-click `build_exe.bat`.
The file appears in `dist\SavingPlus.exe`.

Run it from source while developing: `pip install -r requirements-desktop.txt` then `python desktop_app.py`.

## Giving it to other people
- Send them just `SavingPlus.exe`.
- Windows may show "Windows protected your PC" (SmartScreen) because the file isn't signed with a paid
  certificate. Click **More info > Run anyway**.
- The window uses Microsoft Edge WebView2, which is already part of Windows 10/11. If a PC doesn't have it,
  the app opens in the normal browser instead (a small box lets them stop it).
- The AI tab: each person pastes their own free Gemini key once (the tab shows the 1-minute steps).
  Do **not** build your own key into the exe: anyone can extract it and spend your quota.
- Each person's data stays on their own PC. Updating = replace the exe; data is kept.
- Backups: Settings > Backup / Export CSV.
