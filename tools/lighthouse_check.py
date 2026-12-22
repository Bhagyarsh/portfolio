#!/usr/bin/env python3
"""Run Lighthouse on a built site, as desktop and as mobile, and fail if a score is too low.

Checks the home page, the blog list and every post.

Run:  python tools/lighthouse_check.py [folder]     (default: dist)
Needs Node (npx) and Chrome. Serves the folder itself, with the site-wide headers from _headers.
"""

import functools
import gzip
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

LIGHTHOUSE = "lighthouse@12.8.2"
LOWEST = {"performance": 90, "accessibility": 95, "best-practices": 95, "seo": 95}
TEXT = (".html", ".css", ".js", ".svg", ".xml", ".json", ".txt")


def site_headers(folder):
    """The headers under /* in _headers. HSTS is left out because this server is plain http."""
    found, inside = [], False
    for line in (folder / "_headers").read_text(encoding="utf-8").splitlines():
        if line.startswith("/"):
            inside = line.strip() == "/*"
        elif inside and ": " in line and "Strict-Transport" not in line:
            found.append(line.strip().split(": ", 1))
    return found


class Handler(http.server.SimpleHTTPRequestHandler):
    extra = []

    def send_head(self):  # compress text, as Cloudflare does
        path = Path(self.translate_path(self.path))
        if path.is_dir() and self.path.split("?")[0].endswith("/"):
            path = path / "index.html"
        if path.is_file() and path.suffix in TEXT:
            body = gzip.compress(path.read_bytes())
            self.send_response(200)
            self.send_header("Content-Type", self.guess_type(str(path)))
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return io.BytesIO(body)
        return super().send_head()

    def end_headers(self):
        for name, value in self.extra:
            self.send_header(name, value)
        super().end_headers()

    def log_message(self, *args):
        pass


def audit(url, env, device):
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "report.json"
        preset = ["--preset=desktop"] if device == "desktop" else []   # mobile is Lighthouse's default
        done = subprocess.run(["npx", "-y", LIGHTHOUSE, url, *preset, "--quiet", "--chrome-flags=--headless=new",
                               "--only-categories=" + ",".join(LOWEST), "--output=json", f"--output-path={report}"],
                              env=env, capture_output=True, text=True, timeout=120)
        if not report.is_file():
            sys.exit("Lighthouse did not run:\n" + done.stderr[-1500:])
        data = json.loads(report.read_text(encoding="utf-8"))
    scores = {k: round((data["categories"][k]["score"] or 0) * 100) for k in LOWEST}
    causes = {k: [data["audits"][r["id"]]["title"] for r in data["categories"][k]["auditRefs"]
                  if r["weight"] and (data["audits"][r["id"]]["score"] or 0) < 0.9
                  and data["audits"][r["id"]]["scoreDisplayMode"] not in ("notApplicable", "manual", "informative")]
              for k in LOWEST}
    return scores, causes


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "dist").resolve()
    if not (folder / "index.html").is_file():
        sys.exit(f"no built site in {folder}; run build.py first")
    env = dict(os.environ)
    if not env.get("CHROME_PATH"):
        names = ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser")
        chrome = next(filter(None, map(shutil.which, names)), None)
        if chrome:
            env["CHROME_PATH"] = chrome
    posts = json.loads((folder / "blog" / "search.json").read_text(encoding="utf-8"))   # one entry per post
    pages = ["/", "/blog/"] + [f"/blog/{slug}/" for slug in posts]

    Handler.extra = site_headers(folder)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    failed = False
    # one page at a time: running them together would lower the performance scores
    for page in pages:
        print(f"  {page}", flush=True)
        for device in ("desktop", "mobile"):
            url = f"http://localhost:{server.server_port}{page}"
            scores, causes = audit(url, env, device)
            if any(scores[k] < LOWEST[k] for k in LOWEST):  # one retry, since a busy computer can cause a low score
                scores, causes = audit(url, env, device)
            print(f"    {device:9}" + "  ".join(f"{k} {v}" for k, v in scores.items()), flush=True)
            for k in LOWEST:
                if scores[k] < LOWEST[k]:
                    failed = True
                    print(f"      {k} is below {LOWEST[k]}: " + "; ".join(causes[k]), flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
