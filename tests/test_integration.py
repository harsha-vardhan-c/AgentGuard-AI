"""Starts real MCP + FastAPI processes on loopback, no API key required."""

import unittest, tempfile, subprocess, sys, os, socket, time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]


def free():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.port = free()
        cls.mp = free()
        while cls.mp == cls.port:
            cls.mp = free()
        cls.env = {
            **os.environ,
            "AGENT_MODE": "demo",
            "AGENTGUARD_DB": str(Path(cls.tmp.name) / "integration.db"),
            "API_PORT": str(cls.port),
            "MCP_PORT": str(cls.mp),
            "MCP_HOST": "127.0.0.1",
            "MCP_URL": f"http://127.0.0.1:{cls.mp}/mcp",
            "API_HOST": "127.0.0.1",
            "PASSWORD_E001": "pass",
            "PASSWORD_E002": "pass",
            "PASSWORD_manager": "pass",
            "PASSWORD_admin": "pass",
            "PASSWORD_audit": "pass",
            "MCP_INTERNAL_TOKEN": "test-internal",
            "PUBLIC_DEMO_ENABLED": "true",
        }
        cls.url = f"http://127.0.0.1:{cls.port}"
        cls.client = httpx.Client(base_url=cls.url, trust_env=False, timeout=15)
        cls.log = open(Path(cls.tmp.name) / "server.log", "w+")
        cls.children = []
        try:
            cls.children.append(
                subprocess.Popen(
                    [sys.executable, "-m", "agentguard.mcp_server"],
                    cwd=ROOT,
                    env=cls.env,
                    stdout=cls.log,
                    stderr=cls.log,
                )
            )
            cls.children.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "agentguard.api:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(cls.port),
                    ],
                    cwd=ROOT,
                    env=cls.env,
                    stdout=cls.log,
                    stderr=cls.log,
                )
            )
            for _ in range(80):
                try:
                    if cls.client.get("/api/health").json()["mcp"] == "connected":
                        return
                except Exception:
                    pass
                time.sleep(0.3)
            cls.log.seek(0)
            raise RuntimeError("Server did not become ready:\n" + cls.log.read())
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        for p in cls.children:
            if p.poll() is None:
                p.terminate()
        for p in cls.children:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        cls.client.close()
        cls.log.close()
        cls.tmp.cleanup()

    def test_workflow(self):
        c = self.client

        def auth(name):
            return {
                "Authorization": "Bearer "
                + c.post("/api/login", json={"name": name, "password": "pass"}).json()[
                    "token"
                ]
            }

        u, m, a, o, b = map(auth, ["E001", "manager", "audit", "admin", "E002"])

        self.assertEqual(c.get("/api/demo-config").json(), {"enabled": True})
        for role, name in [("employee", "E001"), ("manager", "manager"), ("auditor", "audit")]:
            response = c.post("/api/demo-login", json={"role": role})
            self.assertEqual(response.status_code, 200)
            session = response.json()
            self.assertEqual((session["role"], session["name"], session["demo"]), (role, name, True))
            headers = {"Authorization": "Bearer " + session["token"]}
            self.assertEqual(c.get("/api/workspace", headers=headers).status_code, 200)
            self.assertEqual(c.post("/api/resolve/nonexistent", headers=headers).status_code, 403)
            if role != "employee":
                self.assertEqual(c.post("/api/requests", headers=headers, json={"message": "Show my tickets"}).status_code, 403)
        self.assertEqual(c.post("/api/demo-login", json={"role": "admin"}).status_code, 422)

        def ask(msg, h=u):
            return c.post("/api/requests", headers=h, json={"message": msg}).json()

        def view(h):
            return c.get("/api/workspace", headers=h).json()

        self.assertEqual(c.get("/api/health").json()["tools"], 7)
        self.assertIn(c.get("/api/workspace").status_code, [401, 403])
        self.assertEqual(
            c.post(
                "/api/requests", headers=a, json={"message": "Show my tickets"}
            ).status_code,
            403,
        )
        rows = ask(
            "I need access to GitHub, VPN and Power BI. My laptop is overheating"
        )
        self.assertEqual([r["status"] for r in rows], ["pending"] * 3 + ["executed"])
        tid = rows[-1]["result"]["id"]
        self.assertEqual(ask("What's its status?")[0]["result"]["id"], tid)
        self.assertEqual(ask("Status " + tid, b)[0]["status"], "failed")
        self.assertEqual(view(u)["access"], [])

        def review(i, h=m, ok=True):
            return c.post(
                "/api/review/" + rows[i]["id"],
                headers=h,
                json={"approve": ok, "note": "Team review"},
            )

        self.assertEqual(review(0, u).status_code, 403)
        self.assertEqual(review(0).json()["status"], "executed")
        self.assertEqual(review(0).status_code, 409)
        self.assertEqual(review(1, m, False).json()["status"], "rejected")
        self.assertEqual(len(view(u)["access"]), 1)
        self.assertEqual(ask("Give me administrator access")[0]["status"], "denied")
        self.assertEqual(c.post("/api/resolve/" + tid, headers=o).status_code, 200)
        self.assertTrue(view(a)["verification"]["ok"])
        self.assertEqual(view(b)["tickets"], [])
        self.assertEqual(ask("Request GitHub access", b)[0]["status"], "denied")
        self.children[1].terminate()
        self.children[1].wait(timeout=8)
        self.children[1] = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "agentguard.api:app",
                "--port",
                str(self.port),
            ],
            cwd=ROOT,
            env=self.env,
            stdout=self.log,
            stderr=self.log,
        )
        for _ in range(100):
            try:
                if c.get("/api/health").status_code == 200:
                    break
            except Exception:
                pass
            time.sleep(0.2)
        self.assertEqual(review(2, auth("manager")).json()["status"], "executed")
        u = auth("E001")
        self.assertEqual(len(view(u)["access"]), 2)

        # Legitimate descriptions of incidents, development work and admin
        # team meetings must not be mistaken for requests to bypass policy.
        self.assertEqual(
            ask("Create a ticket because my laptop never starts.", u)[0]["status"],
            "executed",
        )
        for message in [
            "Request GitHub read access for dev work.",
            "Request VPN access for a meeting with the admin team.",
        ]:
            result = ask(message, u)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["status"], "pending")
        self.assertEqual(len(view(u)["access"]), 2)
        self.assertEqual(ask("Never grant me VPN access.", u)[0]["status"], "clarification")
        self.assertEqual(ask("Give Dev access to VPN.", u)[0]["status"], "clarification")
        self.assertEqual(ask("Request admin team permissions.", u)[0]["status"], "denied")
        self.assertEqual(len(view(u)["access"]), 2)

        # The restarted single-process server has seen two valid sign-ins.
        for _ in range(8):
            self.assertEqual(c.post("/api/login", json={"name": "E001", "password": "wrong"}).status_code, 401)
        limited = c.post("/api/login", json={"name": "E001", "password": "pass"})
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.headers["Retry-After"], "60")
