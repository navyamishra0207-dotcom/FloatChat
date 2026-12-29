"""Latency of the cached API: 10,000 requests on one keep-alive connection. Exit 1 if p99 >= 1.2 ms."""
import http.client
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures"
REQUESTS = 10_000
LIMIT_MS = 1.2
PATHS = ("/api/summary", "/api/anomalies", "/health", "/")


def build_db(data_dir):
    import config
    import ml_interface
    import pipeline_worker as pw

    conn = config.connect(Path(data_dir) / "argo.db")
    result = pw.run_once(conn, fetch=lambda f: FIXTURES / (
        "index_sample.txt" if f == config.INDEX_NAME else Path(f).name))
    assert result["done"] == 4, result
    ml_interface.detect(conn)
    conn.close()


def get(conn, path):
    conn.request("GET", path)
    resp = conn.getresponse()
    resp.read()
    if resp.status != 200:
        raise RuntimeError(f"{path}: HTTP {resp.status}")


def connect(port, server):
    deadline = time.monotonic() + 20
    while True:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            conn.connect()
            get(conn, "/health")
            return conn
        except OSError:
            if server.poll() is not None or time.monotonic() > deadline:
                raise
            time.sleep(0.05)


def main():
    with tempfile.TemporaryDirectory() as data_dir:
        build_db(data_dir)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        env = dict(os.environ, ARGO_DATA_DIR=data_dir, ARGO_HOST="127.0.0.1", ARGO_PORT=str(port))
        # Separate process, so the client does not share the server's GIL.
        server = subprocess.Popen([sys.executable, str(ROOT / "app.py")], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            conn = connect(port, server)
            conn.auto_open = 0  # a dropped keep-alive connection is a failure, not a silent reconnect
            times = []
            for i in range(REQUESTS):
                start = time.perf_counter()
                get(conn, PATHS[i % len(PATHS)])
                times.append((time.perf_counter() - start) * 1000)
            conn.close()
        finally:
            server.terminate()
            server.wait(10)
    times.sort()
    p50, p99 = times[REQUESTS // 2], times[REQUESTS * 99 // 100]
    print(f"requests={REQUESTS} p50={p50:.3f}ms p99={p99:.3f}ms max={times[-1]:.3f}ms limit=p99<{LIMIT_MS}ms")
    return 0 if p99 < LIMIT_MS else 1


if __name__ == "__main__":
    sys.exit(main())
