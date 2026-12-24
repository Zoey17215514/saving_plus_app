"""Saving Plus for PC: one program, nothing else to install.

It starts the app on this PC only (a random private port) and shows it in its own window.
Your data is kept in your user folder (Windows: %APPDATA%\\SavingPlus\\web).

    python desktop_app.py             run it from source
    SavingPlus.exe                    the packaged version
    SavingPlus.exe --selftest         start, check pages work, quit (used by the build)
"""
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

from saving_plus.config import APP_NAME, user_data_dir
from saving_plus.web.app import create_app


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(app, port):
    from waitress import create_server
    server = create_server(app, host="127.0.0.1", port=port, threads=6, ident="SavingPlus")
    threading.Thread(target=server.run, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):                      # wait up to ~10 s for it to answer
        try:
            urllib.request.urlopen(base + "/healthz", timeout=1).read()
            return base
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("The app could not start.")


def selftest(base):
    """Fetch the main pages the way the window would. Returns text to log."""
    out = []
    for path in ("/", "/assistant", "/transactions", "/static/style.css", "/static/assistant.js"):
        code = urllib.request.urlopen(base + path, timeout=10).status
        out.append(f"{path} {code}")
        assert code == 200, path
    return "OK\n" + "\n".join(out)


def fallback_window(base):
    """No embedded browser available: open the normal browser and show a small control window."""
    webbrowser.open(base)
    try:
        import tkinter as tk
        root = tk.Tk()
        root.title(APP_NAME)
        root.geometry("360x130")
        tk.Label(root, text=f"{APP_NAME} is open in your browser.\nClose this window to stop it.",
                 pady=20).pack()
        tk.Button(root, text="Open again", command=lambda: webbrowser.open(base)).pack()
        root.mainloop()
    except Exception:
        while True:
            time.sleep(3600)


def main():
    data_dir = user_data_dir() / "web"
    app = create_app(data_dir, local=True)
    base = start_server(app, free_port())

    if "--selftest" in sys.argv:
        result, code = "", 0
        try:
            result = selftest(base)
        except Exception as exc:              # noqa: BLE001
            result, code = f"FAILED {exc!r}", 1
        out = os.environ.get("SAVING_PLUS_SELFTEST_OUT")
        if out:
            with open(out, "w") as fh:
                fh.write(result)
        else:
            print(result)
        os._exit(code)

    if "--no-window" in sys.argv:             # for developers: just serve
        print(f"{APP_NAME} running at {base}  (Ctrl+C to stop)")
        while True:
            time.sleep(3600)

    try:
        import webview
        webview.settings["ALLOW_DOWNLOADS"] = True          # Export CSV / Backup
        webview.create_window(APP_NAME, base, width=1180, height=820, min_size=(420, 600))
        webview.start()
    except Exception:                         # noqa: BLE001  (e.g. no WebView2 runtime)
        fallback_window(base)
    os._exit(0)


if __name__ == "__main__":
    main()
