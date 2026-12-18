"""Run Edge tests against static files and synthetic state only."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import threading

ROOT = Path(__file__).resolve().parents[1]


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "frontend"), **kwargs)

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path.split("?")[0] != "/api/state":
            return super().do_GET()
        body = (ROOT / "tests/fixtures/state.json").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    (ROOT / "temp").mkdir(exist_ok=True)
    failures = []
    with ThreadingHTTPServer(("127.0.0.1", 18888), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            for path in sorted((ROOT / "tests/frontend").glob("*.test.cjs")):
                print(path.name, flush=True)
                if subprocess.run(["node", str(path)], cwd=ROOT).returncode:
                    failures.append(path.name)
        finally:
            server.shutdown()
    if failures:
        raise SystemExit(f"Failed: {failures}")


if __name__ == "__main__":
    main()
