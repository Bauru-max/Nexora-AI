"""Check a built frontend against the API on temporary loopback ports."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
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


def check_services(node, backend_env):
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
        env={**backend_env, "NEXORA_BACKEND_PORT": str(api_port)},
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

        companies_path = f"{api_url}/api/v1/internal/companies"
        company = json.loads(fetch(f"{companies_path}/demo", api))
        if company["name"] != "Nexora Demo Company" or company["counts"] != {
            "customers": 30, "suppliers": 20, "invoices": 100, "payments": 50,
            "receipts": 50, "imports": 1, "findings": 0, "evidence": 0,
        }:
            raise AssertionError(f"Unexpected demo company response: {company!r}")

        web = subprocess.Popen(
            [node, "node_modules/next/dist/bin/next", "start",
             "--hostname", "127.0.0.1", "--port", str(web_port)],
            cwd=ROOT / "frontend",
            env={**os.environ, "NEXORA_API_URL": api_url, "NEXORA_FRONTEND_PORT": str(web_port),
                 "NEXT_TELEMETRY_DISABLED": "1"},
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
                "Nexora Demo Company",
                "Dados fictícios",
                "Registros financeiros",
                "Recebimentos Vencidos",
            ):
                if label not in page:
                    raise AssertionError(f"Missing page label: {label}")
            if "Backend indisponível" in page:
                raise AssertionError("Frontend reported an unavailable API while it was online.")

            report = json.loads(fetch(f"{web_url}/api/receivables?reference_date=2026-12-07", web))
            if report != {
                "reference_date": "2026-12-07", "rules_version": "receivables-v1",
                "currencies": [], "opportunities": [], "reviews": [], "inactive_opportunities": [],
            }:
                raise AssertionError(f"Unexpected empty receivables report through the frontend: {report!r}")

            stop(api)
            page = fetch(web_url, web)
            if "Backend indisponível" not in page or "Base de demonstração indisponível" not in page:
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


def main():
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("Add Node.js to PATH before running the smoke test.")

    with TemporaryDirectory(prefix="nexora-smoke-") as directory:
        database = Path(directory) / "demo.sqlite3"
        backend_env = {**os.environ, "NEXORA_DATABASE_URL": f"sqlite:///{database}"}
        subprocess.run(
            [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
            cwd=ROOT, env=backend_env, check=True,
        )
        subprocess.run([sys.executable, "-m", "app.seed"], cwd=ROOT / "backend", env=backend_env, check=True)
        check_services(node, backend_env)

    print("Smoke test passed: health, system status, demo records, and unavailable or incomplete API responses.")


if __name__ == "__main__":
    main()
