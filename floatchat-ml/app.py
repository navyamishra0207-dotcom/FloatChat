"""Read-only dashboard server. Every response comes from an in-memory snapshot."""
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config


def region_label(lat_cell, lon_cell):
    lat, lon = lat_cell * config.REGION_DEG, lon_cell * config.REGION_DEG
    return f"{abs(lat)}{'S' if lat < 0 else 'N'} {abs(lon)}{'W' if lon < 0 else 'E'}"


def _summary(conn):
    def count(table):
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    updated = conn.execute("SELECT value FROM meta WHERE key = 'last_ingest'").fetchone()
    per_profile = dict(conn.execute("SELECT profile_id, COUNT(*) FROM anomalies GROUP BY profile_id"))
    regions = {}
    for pid, lat, lon in conn.execute(
            "SELECT profile_id, latitude, longitude FROM profiles "
            "WHERE latitude IS NOT NULL AND longitude IS NOT NULL"):
        cell = (int(lat // config.REGION_DEG), int(lon // config.REGION_DEG))
        r = regions.setdefault(cell, {"region": region_label(*cell), "profiles": 0, "anomalies": 0})
        r["profiles"] += 1
        r["anomalies"] += per_profile.get(pid, 0)
    return {
        **{t: count(t) for t in ("profiles", "levels", "rejects", "anomalies")},
        "updated": updated[0] if updated else None,
        "temp_qc": dict(conn.execute(
            "SELECT COALESCE(temp_qc, 'none'), COUNT(*) FROM levels GROUP BY 1 ORDER BY 1")),
        "regions": sorted(regions.values(),
                          key=lambda r: (-r["anomalies"], -r["profiles"], r["region"])),
    }


def _anomalies(conn):
    cur = conn.execute(
        "SELECT a.profile_id, a.prof, a.level, a.variable, a.score, "
        "CASE a.variable WHEN 'temp' THEN l.temp ELSE l.psal END AS value, "
        "l.pres, p.latitude, p.longitude, p.time "
        "FROM anomalies a JOIN levels l USING (profile_id, prof, level) JOIN profiles p USING (profile_id) "
        "ORDER BY a.score DESC, a.profile_id, a.prof, a.level, a.variable LIMIT 100")
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur]


def build_snapshot(conn):
    conn.execute("BEGIN")  # one read transaction, so the counts agree with each other
    try:
        summary, anomalies = _summary(conn), _anomalies(conn)
    finally:
        conn.rollback()

    def js(obj):
        return "application/json", json.dumps(obj, separators=(",", ":")).encode()

    return {
        "/": ("text/html; charset=utf-8", config.WEB_PAGE.read_bytes()),
        "/health": js({"status": "ok", "updated": summary["updated"]}),
        "/api/summary": js(summary),
        "/api/anomalies": js(anomalies),
    }


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    timeout = 60  # drops idle keep-alive connections so their threads end

    def do_GET(self, send_body=True):
        hit = self.server.snapshot.get(self.path.partition("?")[0])
        status = "200 OK" if hit else "404 Not Found"
        ctype, body = hit or ("text/plain", b"not found")
        head = (f"HTTP/1.1 {status}\r\nContent-Type: {ctype}\r\nContent-Length: {len(body)}\r\n"
                "Cache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n\r\n")
        self.wfile.write(head.encode("latin-1") + (body if send_body else b""))  # one write, one packet

    def do_HEAD(self):
        self.do_GET(send_body=False)

    def log_message(self, *args):
        pass  # per-request stderr writes would dominate the latency


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, db_path):
        self.db_path = db_path
        self.stopped = threading.Event()
        self.refresh()
        super().__init__(address, Handler)
        threading.Thread(target=self._refresh_loop, daemon=True).start()

    def refresh(self):
        conn = config.connect(self.db_path)
        try:
            self.snapshot = build_snapshot(conn)
        finally:
            conn.close()

    def _refresh_loop(self):
        while not self.stopped.wait(config.REFRESH_SECONDS):
            try:
                self.refresh()
            except Exception:  # keep serving the last good snapshot
                logging.exception("snapshot refresh failed")

    def server_close(self):
        self.stopped.set()
        super().server_close()


def make_server(db_path, host, port):
    return Server((host, port), db_path)


if __name__ == "__main__":
    server = make_server(config.DB_PATH, config.HOST, config.PORT)
    print(f"serving on http://{config.HOST}:{server.server_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
