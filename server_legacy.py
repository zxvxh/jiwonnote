"""Serve the tested preview and same-origin API; no external dependencies."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from scripts.notice_api import analyze, RULES

ROOT=Path(__file__).resolve().parent
ASSETS={"/campus.js":"campus.js","/campus-sources.json":"campus-sources.json","/campus-notices.json":"campus-notices.json","/":"index.html","/index.html":"index.html","/discovery.js":"discovery.js","/importer.min.js":"importer.min.js","/opportunities.json":"opportunities.json","/preview/public-notices.json":"preview/public-notices.json","/api-config.js":"api-config.js","/agent-client.js":"agent-client.js","/official-verified.json":"official-verified.json"}
MIME={".html":"text/html; charset=utf-8",".js":"application/javascript; charset=utf-8",".json":"application/json; charset=utf-8"}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass  # Do not log user-submitted URLs.
    def send(self,status,body,kind="application/json; charset=utf-8"):
        if isinstance(body,dict):body=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(status);self.send_header("Content-Type",kind);self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer")
        if self.headers.get("Origin")=="https://zxvxh.github.io":
            self.send_header("Access-Control-Allow-Origin","https://zxvxh.github.io");self.send_header("Vary","Origin")
        self.end_headers();self.wfile.write(body)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/api/health":return self.send(200,{"ok":True,"schema":1,"hosts":sorted(RULES)})
        if path in ASSETS:
            f=ROOT/ASSETS[path]
            if f.is_file():return self.send(200,f.read_bytes(),MIME[f.suffix])
        self.send(404,{"ok":False,"error":"not_found"})
    def do_OPTIONS(self):
        if self.path!="/api/analyze" or self.headers.get("Origin")!="https://zxvxh.github.io":return self.send(403,{"ok":False,"error":"origin_denied"})
        self.send_response(204);self.send_header("Access-Control-Allow-Origin","https://zxvxh.github.io");self.send_header("Vary","Origin");self.send_header("Access-Control-Allow-Methods","POST, OPTIONS");self.send_header("Access-Control-Allow-Headers","Content-Type");self.end_headers()
    def do_POST(self):
        if self.path!="/api/analyze":return self.send(404,{"ok":False,"error":"not_found"})
        if self.headers.get("Origin") and self.headers["Origin"] not in ("https://zxvxh.github.io","https://"+self.headers.get("Host",""),"http://"+self.headers.get("Host","")):
            return self.send(403,{"ok":False,"error":"origin_denied"})
        if self.headers.get("Content-Type","").split(";")[0]!="application/json":return self.send(415,{"ok":False,"error":"json_required"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=2048:raise ValueError()
            self.connection.settimeout(5)
            body=json.loads(self.rfile.read(n))
            if not isinstance(body,dict) or set(body)!={"url"}:raise ValueError()
        except Exception:return self.send(400,{"ok":False,"error":"invalid_request"})
        try:return self.send(200,{"ok":True,"notice":analyze(body["url"])})
        except ValueError as e:return self.send(429 if str(e) in ("busy","rate_limited") else 422,{"ok":False,"error":str(e)[:100]})
        except Exception:return self.send(503,{"ok":False,"error":"upstream_unavailable"})

if __name__=="__main__":
    ThreadingHTTPServer(("0.0.0.0",int(os.environ.get("PORT","8080"))),Handler).serve_forever()
