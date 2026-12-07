"""Check a built frontend against the API on temporary loopback ports."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from threading import Thread
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
LOCAL_OPENER = build_opener(ProxyHandler({}))


class IncompleteStatusHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/api/v1/status":
            self.send_error(404)
            return

        body = b'{"status":"operational","environment":"development"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def available_port():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        return server.getsockname()[1]


def fetch(url, process):
    for _ in range(50):
        if process.poll() is not None:
            raise RuntimeError(f"Service exited while waiting for {url}")
        try:
            with LOCAL_OPENER.open(url, timeout=5) as response:
                return response.read().decode()
        except URLError:
            time.sleep(0.1)
    raise RuntimeError(f"Service did not respond at {url}")


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main():
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("Add Node.js to PATH before running the smoke test.")

    api_port = available_port()
    web_port = available_port()
    while web_port == api_port:
        web_port = available_port()
    api_url = f"http://127.0.0.1:{api_port}"
    web_url = f"http://127.0.0.1:{web_port}"

    api = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn", "app.main:app",
            "--host", "127.0.0.1", "--port", str(api_port),
        ],
        cwd=ROOT / "backend",
    )
    try:
        health = json.loads(fetch(f"{api_url}/health", api))
        if health != {"status": "ok"}:
            raise AssertionError(f"Unexpected health response: {health!r}")

        status = json.loads(fetch(f"{api_url}/api/v1/status", api))
        if status != {
            "status": "operational",
            "product": "Nexora AI",
            "module": "Nexora Discovery",
            "version": "0.1",
            "environment": "development",
        }:
            raise AssertionError(f"Unexpected system status response: {status!r}")

        web = subprocess.Popen(
            [node, "node_modules/next/dist/bin/next", "start",
             "--hostname", "127.0.0.1", "--port", str(web_port)],
            cwd=ROOT / "frontend",
            env={**os.environ, "NEXORA_API_URL": api_url, "NEXT_TELEMETRY_DISABLED": "1"},
        )
        try:
            page = fetch(web_url, web)
            for label in (
                "BALDO TECHNOLOGIES",
                "NEXORA",
                "Nexora Discovery V0.1",
                "Intelligence that drives profit.",
                "Ambiente de desenvolvimento",
                "Operacional",
            ):
                if label not in page:
                    raise AssertionError(f"Missing page label: {label}")
            if "Backend indisponível" in page:
                raise AssertionError("Frontend reported an unavailable API while it was online.")

            stop(api)
            if "Backend indisponível" not in fetch(web_url, web):
                raise AssertionError("Frontend did not report that the API was offline.")

            with HTTPServer(("127.0.0.1", api_port), IncompleteStatusHandler) as stub:
                thread = Thread(target=stub.serve_forever)
                thread.start()
                try:
                    page = fetch(web_url, web)
                    if "Backend indisponível" not in page or "Operacional" in page:
                        raise AssertionError("Frontend accepted an incomplete status response.")
                finally:
                    stub.shutdown()
                    thread.join()
        finally:
            stop(web)
    finally:
        stop(api)

    print("Smoke test passed: health, system status, and frontend with valid, offline, and incomplete API responses.")


if __name__ == "__main__":
    main()
