import os
import json
import webbrowser
from urllib.parse import urlparse, parse_qs
from http.server import HTTPServer, BaseHTTPRequestHandler
from kiteconnect import KiteConnect
import config

TOKEN_FILE = "data/access_token.json"

class CallbackHandler(BaseHTTPRequestHandler):
    request_token = None

    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        if "request_token" in params:
            CallbackHandler.request_token = params["request_token"][0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"<h2>Login successful! You can close this tab.</h2>")
        self.server.stop = True

    def log_message(self, format, *args):
        pass  # Suppress server logs


def login():
    kite = KiteConnect(api_key=config.API_KEY)

    # Check for saved token
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE) as f:
            data = json.load(f)
        kite.set_access_token(data["access_token"])
        try:
            kite.profile()
            print("✅ Using saved session")
            return kite
        except Exception:
            print("⚠️  Saved session expired, re-logging in...")

    # Fresh login
    login_url = kite.login_url()
    print(f"\n🔐 Opening login URL in browser...")
    webbrowser.open(login_url)

    # Start local server to catch redirect
    server = HTTPServer(("127.0.0.1", 5000), CallbackHandler)
    server.stop = False
    print("⏳ Waiting for Kite login...")
    while not server.stop:
        server.handle_request()

    request_token = CallbackHandler.request_token
    if not request_token:
        raise Exception("Login failed — no request token received")

    # Generate access token
    session = kite.generate_session(request_token, api_secret=config.API_SECRET)
    access_token = session["access_token"]
    kite.set_access_token(access_token)

    # Save token
    os.makedirs("data", exist_ok=True)
    with open(TOKEN_FILE, "w") as f:
        json.dump({"access_token": access_token}, f)

    print(f"✅ Logged in successfully!")
    return kite


if __name__ == "__main__":
    kite = login()
    profile = kite.profile()
    print(f"Welcome, {profile['user_name']} ({profile['user_id']})")
