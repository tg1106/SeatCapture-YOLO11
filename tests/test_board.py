import json
import time
import urllib.error
import urllib.request

from seats.board import Board, serve


def s(i, state, counted_free=False, present=False, missing=False, chair_recent=True):
    return dict(id=i, box=(0, 0, 1, 1), state=state, counted_free=counted_free,
                present=present, missing=missing, chair_recent=chair_recent)


SEATS = [s(1, "Free", counted_free=True), s(2, "Away"), s(3, "Occupied"),
         s(4, "Free", present=True), s(5, "Free", missing=True, chair_recent=False)]


def test_counts_and_colours():
    b = Board(); b.update(1, SEATS, now=100)
    f1, f2 = b.status(now=110)["floors"][:2]
    assert (f1["status"], f1["free"], f1["away"]) == ("ok", 1, 1)
    assert [x["colour"] for x in f1["seats"]] == ["green", "yellow", "red", "red"]
    assert f2 == {"floor": 2, "status": "no data"}


def test_stale_floor_shows_no_data():
    b = Board(); b.update(1, SEATS, now=100)
    assert b.status(now=131)["floors"][0] == {"floor": 1, "status": "no data"}


def test_http_serves_status_page_and_nothing_else():
    b = Board(); b.update(1, SEATS, now=time.monotonic())
    server = serve(b, 0)
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        assert json.load(urllib.request.urlopen(base + "/status"))["floors"][0]["free"] == 1
        assert b"/status" in urllib.request.urlopen(base + "/").read()
        try:
            urllib.request.urlopen(base + "/config.json")
            raise AssertionError("served a file")
        except urllib.error.HTTPError as e:
            assert e.code == 404
    finally:
        server.shutdown()
