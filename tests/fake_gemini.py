"""A small local web server that behaves like Gemini's generateContent API, so the real Google library can be tested without a key."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


def call(name, args, call_id="c1", signature="c2lnbmF0dXJl"):
    """A model turn that calls one of our tools."""
    return {"functionCall": {"name": name, "args": args, "id": call_id}, "thoughtSignature": signature}


def turn(*parts, tokens=(1000, 60, 20)):
    return 200, {"candidates": [{"content": {"role": "model", "parts": list(parts)}, "finishReason": "STOP"}],
                 "usageMetadata": {"promptTokenCount": tokens[0], "candidatesTokenCount": tokens[1], "thoughtsTokenCount": tokens[2]}}


def error(code, message, details=()):
    return code, {"error": {"code": code, "message": message, "status": "ERROR", "details": list(details)}}


class FakeGemini:
    """Replies with the given turns in order and records every request. Use it in a "with" block."""

    def __init__(self, *turns):
        self.turns, self.requests = list(turns), []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                fake.requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                code, body = fake.turns.pop(0) if fake.turns else error(400, "no more turns")
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()
