"""Authenticate against a loopback-only Odoo bootstrap and invoke one fixed tool.

Secrets are read from the environment or generated in memory, never CLI args.
This script is used only for a newly initialized QA/development tenant.
"""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import time

import requests


def main():
    parser = argparse.ArgumentParser()
    for argument in ("config", "database", "business-name", "owner-name", "owner-email", "phone", "language"):
        parser.add_argument("--" + argument, required=argument != "phone", default="")
    args = parser.parse_args()
    if not re.fullmatch(r"ejrf_[a-z0-9]+(?:_[a-z0-9]+)*", args.database) or args.database == "ejrf_dev":
        raise ValueError("This bootstrap is only for a new independent tenant.")
    root = Path(__file__).resolve().parents[1]
    private = root / ".local" / "provisioning"
    private.mkdir(parents=True, exist_ok=True)
    access_file = private / (args.database + "-operator.json")
    if access_file.exists():
        raise ValueError("Operator access already exists; bootstrap will not be repeated.")
    password = os.environ["ODOO_QA_ADMIN_PASSWORD"]
    operator_password = "Aa7!" + secrets.token_urlsafe(36)
    operator_login = "operator-" + secrets.token_hex(10) + "@example.test"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server_url = "http://127.0.0.1:" + str(port)
    command = [sys.executable, str(root / "scripts/run-odoo.py"), "--config", args.config,
               "-d", args.database, "--db-filter", "^" + args.database + "$", "--no-database-list",
               "--http-interface", "127.0.0.1", "--http-port", str(port), "--log-level", "warn"]
    with (root / "logs" / (args.database + "-access-bootstrap.log")).open("ab") as log:
        server = subprocess.Popen(command, stdout=log, stderr=log, cwd=root,
                                  creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        try:
            session = requests.Session()
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                try:
                    if session.get(server_url + "/web/login", timeout=3).status_code == 200:
                        break
                except requests.RequestException:
                    pass
                if server.poll() is not None:
                    raise RuntimeError("Bootstrap server stopped.")
                time.sleep(1)
            else:
                raise RuntimeError("Bootstrap HTTP readiness timed out.")

            def rpc(path, params):
                response = session.post(server_url + path, json={"jsonrpc": "2.0", "id": 1, "method": "call", "params": params}, timeout=60)
                response.raise_for_status()
                result = response.json()
                if result.get("error"):
                    # Do not print server arguments or secret-bearing responses.
                    raise RuntimeError("Authenticated provisioning tool failed. Review the server error category locally.")
                return result["result"]

            auth = rpc("/web/session/authenticate", {"db": args.database,
                "login": os.environ.get("ODOO_BOOTSTRAP_LOGIN", "admin"),
                "password": os.environ.get("ODOO_BOOTSTRAP_PASSWORD", "admin")})
            if not auth.get("uid"):
                raise RuntimeError("Operator authentication failed.")
            rpc("/web/dataset/call_kw/website/ejrf_provision_business", {
                "model": "website", "method": "ejrf_provision_business", "args": [{
                    "business_name": args.business_name, "owner_name": args.owner_name,
                    "owner_email": args.owner_email, "phone": args.phone, "lang": args.language,
                    "owner_password": password, "operator_login": operator_login, "operator_password": operator_password,
                }], "kwargs": {}})
            # Human reference only. Provisioning/startup never reads this file.
            access_file.write_text(json.dumps({"database": args.database, "login": operator_login, "password": operator_password}, indent=2), encoding="utf-8")
        finally:
            server.terminate()
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
    print("PASS: initial business owner configured without platform privileges.")


if __name__ == "__main__":
    main()
