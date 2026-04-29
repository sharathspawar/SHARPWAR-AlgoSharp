import os
import json
import webbrowser
from urllib.parse import urlparse, parse_qs
from http.server import HTTPServer, BaseHTTPRequestHandler
from kiteconnect import KiteConnect
import config

TOKEN_FILE = "data/access_token.json"

class MockKite:
    def profile(self): return {"user_name": "Demo User", "user_id": "DEMO123"}
    def positions(self, **kwargs): return {"data": {"net": []}}
    def orders(self): return []
    def margins(self): return {"equity": {"available": {"cash": 10000}}}
    def place_order(self, **kwargs): 
        print(f"MOCK ORDER: {kwargs}")
        return "MOCK_ID_123"
    def ltp(self, symbols): return {s: {"last_price": 2945.0} for s in symbols}
    def set_access_token(self, token): pass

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
    def log_message(self, format, *args): pass

def login():
    # If API_KEY is placeholder, use Mock
    if config.API_KEY == "YOUR_API_KEY":
        print("⚠️  No API Key found. STARTING IN MOCK MODE.")
        return MockKite()

    kite = KiteConnect(api_key=config.API_KEY)
    if os.path.exists(TOKEN_FILE):
        try:
            with open(TOKEN_FILE) as f:
                data = json.load(f)
            kite.set_access_token(data["access_token"])
            kite.profile()
            print("✅ Using saved session")
            return kite
        except Exception:
            print("⚠️  Saved session expired. Attempting re-login...")

    try:
        login_url = kite.login_url()
        print(f"\n🔐 Opening login URL in browser...")
        webbrowser.open(login_url)
        server = HTTPServer(("127.0.0.1", 5000), CallbackHandler)
        server.stop = False
        print("⏳ Waiting for Kite login...")
        while not server.stop:
            server.handle_request()
        request_token = CallbackHandler.request_token
        session = kite.generate_session(request_token, api_secret=config.API_SECRET)
        kite.set_access_token(session["access_token"])
        os.makedirs("data", exist_ok=True)
        with open(TOKEN_FILE, "w") as f:
            json.dump({"access_token": session["access_token"]}, f)
        return kite
    except Exception as e:
        print(f"❌ Login failed: {e}. FALLING BACK TO MOCK MODE.")
        return MockKite()
