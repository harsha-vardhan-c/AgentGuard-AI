"""One-command local starter. Starts the actual MCP server and the HTTP UI/API."""

import os, sys, subprocess, time, socket, webbrowser, signal
from agentguard import config


def wait_port(port, child, seconds=25):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if child.poll() is not None:
            raise RuntimeError(f"Process exited with code {child.returncode}.")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                return
        except OSError:
            time.sleep(0.25)
    raise RuntimeError(f"Port {port} did not become ready.")


def main():
    print("Planner:", config.MODE, config.GEMINI_MODEL if config.MODE=="gemini" else "offline")
    if config.MODE=="gemini" and not config.GEMINI_KEY.strip():
        print("Missing Gemini key. Run SETUP.bat.")
        return 1
    if not config.MCP_TOKEN:
        print("Run python configure.py first.")
        return 1

    def stop(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    for port in (config.API_PORT, config.MCP_PORT):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                print(
                    f"Port {port} is already in use. Stop the existing service or change .env."
                )
                return 1
        except OSError:
            pass
    children = []
    try:
        children.append(
            subprocess.Popen([sys.executable, "-m", "agentguard.mcp_server"])
        )
        wait_port(config.MCP_PORT, children[-1])
        children.append(
            subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "agentguard.api:app",
                    "--host",
                    config.API_HOST,
                    "--port",
                    str(config.API_PORT),
                ]
            )
        )
        wait_port(config.API_PORT, children[-1])
        url = f"http://127.0.0.1:{config.API_PORT}"
        print(f"AgentGuard ready: {url} | Swagger: {url}/docs", flush=True)
        if "--no-browser" not in sys.argv:
            webbrowser.open(url)
        while all(p.poll() is None for p in children):
            time.sleep(0.5)
        return 1
    except KeyboardInterrupt:
        return 0
    except RuntimeError as e:
        print(e)
        return 1
    finally:
        for p in reversed(children):
            if p.poll() is None:
                p.terminate()
        for p in reversed(children):
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


if __name__ == "__main__":
    raise SystemExit(main())
