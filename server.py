"""Start the Saving Plus WEB version.

    python server.py
    cloudflared tunnel --url http://localhost:5000      (in a second terminal)

Settings (all optional, set as environment variables):
    PORT=5000                        port to listen on
    HOST=127.0.0.1                   keep this: only the tunnel on this PC may connect
    SAVING_PLUS_INVITE_CODE=secret   require this code to create an account
    SAVING_PLUS_ALLOW_SIGNUP=0       turn off new sign-ups
    GEMINI_API_KEY=...               turn on the AI Assistant tab (free Google key)
    ANTHROPIC_API_KEY=...            ...or use Claude instead (paid)
    SAVING_PLUS_MAX_USERS=200        most accounts allowed
    SAVING_PLUS_WEB_DATA=folder      where user data is stored (default: web_data/)
"""
import os
import sys

from saving_plus.config import APP_NAME, VERSION
from saving_plus.web.app import create_app


def main():
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    app = create_app()
    print(f"\n  {APP_NAME} web v{VERSION}")
    print(f"  Running at  http://localhost:{port}")
    print(f"  Share it:   cloudflared tunnel --url http://localhost:{port}")
    if app.config["INVITE_CODE"]:
        print("  Sign-up needs your invite code.")
    elif app.config["ALLOW_SIGNUP"]:
        print("  Anyone with the link can create an account. To limit that, set\n"
              "  SAVING_PLUS_INVITE_CODE=<a secret word> before starting.")
    print("  AI Assistant: " + (f"ON ({app.config['AI_PROVIDER']}, {app.config['AI_MODEL']})" if app.config["AI_API_KEY"] else "off (set GEMINI_API_KEY to turn it on)"))
    print("  Press Ctrl+C to stop.\n")
    try:
        from waitress import serve
    except ImportError:
        sys.exit("Missing package. Run:  pip install -r requirements-web.txt")
    # Trust the forwarded address/https flag only when it comes from this PC (the tunnel).
    serve(app, host=host, port=port, threads=8, ident="SavingPlus",
          trusted_proxy="127.0.0.1",
          trusted_proxy_headers={"x-forwarded-for", "x-forwarded-proto", "x-forwarded-host"},
          clear_untrusted_proxy_headers=True)


if __name__ == "__main__":
    main()
