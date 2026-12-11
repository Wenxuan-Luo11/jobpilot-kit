"""Exercise the review and recovery path against a synthetic HTTP form."""
import hashlib
from http.client import RemoteDisconnected
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import tempfile
from threading import Thread
import unittest
from urllib.request import Request, urlopen

from application_review import ContinueGate, review_snapshot


class MockForm(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_json(self, payload):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode())

    def do_GET(self):
        if self.path == "/form":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b'<form method="post" action="/continue"><button>Continue</button></form>')
        elif self.path == "/review":
            self.send_json(self.server.draft)
        elif self.path == "/receipt":
            self.send_json({"receipt": self.server.receipt})
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/draft":
            self.server.draft = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_json(self.server.draft)
        elif self.path == "/continue":
            self.server.submit_count += 1
            self.server.receipt = "MOCK-123"
            # Persist success but drop the response, as a timeout can after submission.
            self.close_connection = True
        else:
            self.send_error(404)


class MockApplicationTest(unittest.TestCase):
    def test_fill_replace_approval_and_recover_receipt(self):
        with HTTPServer(("127.0.0.1", 0), MockForm) as server, tempfile.TemporaryDirectory() as temp:
            server.draft, server.receipt, server.submit_count = {}, None, 0
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"

            def request(path, payload=None):
                data = None if payload is None else json.dumps(payload).encode()
                with urlopen(Request(base + path, data=data), timeout=5) as response:
                    return json.load(response)

            inventory = dict(source_url="https://employer.example/jobs/123", job_id="123",
                             coverage="complete_observed_path", questions=[
                                 dict(id="start", required=True, draft_answer="February")])
            destination = "https://employer.example/apply/123"
            path = Path(temp) / "Resume.pdf"

            def stage(contents):
                path.write_bytes(contents)
                return request("/draft", {"fields": {"start": "February"},
                                         "resume": path.name, "uploaded_hex": contents.hex()})

            def review():
                observed = request("/review")
                attachment = {"path": path, "observed_name": observed["resume"],
                              "staged_sha256": hashlib.sha256(
                                  bytes.fromhex(observed["uploaded_hex"])).hexdigest()}
                return review_snapshot(inventory, destination, observed["fields"],
                                       {"resume": attachment}, required_attachments={"resume"})

            try:
                stage(b"original")
                gate = ContinueGate("approved_agent")
                with urlopen(base + "/form", timeout=5) as response:
                    self.assertIn(b">Continue</button>", response.read())
                click = lambda: request("/continue", {})
                old_approval = review()["sha256"]
                with self.assertRaisesRegex(ValueError, "requires approval"):
                    gate.activate(read_current_review=review, approved_sha256=None, click=click)
                stage(b"replacement with same name")
                current = review()
                with self.assertRaisesRegex(ValueError, "requires approval"):
                    gate.activate(read_current_review=review, approved_sha256=old_approval, click=click)
                with self.assertRaisesRegex(ValueError, "Only the user"):
                    ContinueGate("user_submits").activate(
                        read_current_review=review, approved_sha256=current["sha256"], click=click)
                self.assertEqual(server.submit_count, 0)
                with self.assertRaises(RemoteDisconnected):
                    gate.activate(read_current_review=review, approved_sha256=current["sha256"], click=click)
                with self.assertRaisesRegex(ValueError, "already attempted"):
                    gate.activate(read_current_review=review, approved_sha256=current["sha256"], click=click)
                # Reconnect and verify the receipt. Do not retry POST.
                self.assertEqual(request("/receipt"), {"receipt": "MOCK-123"})
                self.assertEqual(server.submit_count, 1)
            finally:
                server.shutdown()
                thread.join(timeout=5)
