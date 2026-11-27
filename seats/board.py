"""Latest seat data per floor, served to the student page. Never serves video or files."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = Path(__file__).with_name("page.html")


def colour(seat: dict) -> str | None:
    """None means the seat cannot be vouched for and is left out."""
    if seat["counted_free"]:
        return "green"
    if seat["state"] == "Away" and not seat["missing"]:
        return "yellow"
    if seat["state"] == "Occupied" or (seat["state"] == "Free" and seat["present"]):
        return "red"
    return None


class Board:
    def __init__(self, floors: int = 4, stale_s: float = 30):
        self.floors, self.stale_s = floors, stale_s
        self._data = {}  # floor -> (updated, seats)
        self._lock = threading.Lock()

    def update(self, floor: int, seats: list[dict], now: float) -> None:
        shown = [{"id": s["id"], "colour": c} for s in seats if (c := colour(s))]
        with self._lock:
            self._data[floor] = (now, shown)

    def status(self, now: float) -> dict:
        with self._lock:
            data = dict(self._data)
        floors = []
        for n in range(1, self.floors + 1):
            if n not in data or now - data[n][0] > self.stale_s:
                floors.append({"floor": n, "status": "no data"})
                continue
            seats = data[n][1]
            floors.append({
                "floor": n, "status": "ok", "seats": seats,
                "free": sum(s["colour"] == "green" for s in seats),
                "away": sum(s["colour"] == "yellow" for s in seats),
            })
        return {"floors": floors}


def serve(board: Board, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                body, kind = PAGE.read_bytes(), "text/html; charset=utf-8"
            elif self.path == "/status":
                body, kind = json.dumps(board.status(time.monotonic())).encode(), "application/json"
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
