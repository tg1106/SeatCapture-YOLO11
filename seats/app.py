"""Video loop: detect every few seconds, update seats, log changes, show and serve them."""
import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import cv2

from seats.board import Board, colour, serve
from seats.detector import Detector
from seats.logic import Event, SeatTracker, Settings

BGR = {"green": (60, 160, 40), "yellow": (0, 200, 245), "red": (40, 40, 200), None: (130, 130, 130)}


def format_event(start: datetime, floor: int, e: Event) -> str:
    when = start + timedelta(seconds=e.t)
    return f"{when:%Y-%m-%d %H:%M:%S}, floor {floor}, spot {e.spot_id}, {e.old} -> {e.new}"


def settings_from(cfg: dict) -> Settings:
    # sightings must be able to confirm each other even with long check intervals
    return Settings(away_s=cfg["away_s"], confirm_s=max(10, 2.5 * cfg["interval_s"]))


def open_video(source):
    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        sys.exit(f"Cannot open video source: {source!r}")
    return cap


def draw(frame, seats):
    for s in seats:
        if s["missing"]:
            continue
        x1, y1, x2, y2 = map(int, s["box"])
        c = BGR[colour(s)]
        cv2.rectangle(frame, (x1, y1), (x2, y2), c, 2)
        cv2.putText(frame, f"{s['id']} {s['state']}", (x1, max(y1 - 6, 12)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, c, 2)
    cv2.imshow("Operator view (q to quit)", frame)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--fast", action="store_true", help="no window, server or pacing")
    ap.add_argument("--samples", help="write t,spot,counted_free rows to this CSV")
    args = ap.parse_args(argv)

    cfg = json.loads(Path(args.config).read_text())
    cam = cfg["camera"]
    live = isinstance(cam["source"], int)
    if live and args.fast:
        sys.exit("--fast needs a recorded file, not a webcam")
    spots_file = Path(cam["spots"])
    if not spots_file.exists():
        sys.exit(f"No spots file {spots_file}. Run: python setup_spots.py")

    cap = open_video(cam["source"])
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not live and fps <= 0:
        sys.exit("Video file reports no frame rate")
    start = datetime.now() if live else datetime.strptime(cam["start_time"], "%Y-%m-%d %H:%M:%S")

    detector = Detector(cfg["model"])
    tracker = SeatTracker(json.loads(spots_file.read_text()), settings_from(cfg))
    board = Board()
    server = None if args.fast else serve(board, cfg["port"])
    if server:
        print(f"Student page on port {cfg['port']}")

    samples = open(args.samples, "w", newline="") if args.samples else None
    writer = csv.writer(samples) if samples else None
    if writer:
        writer.writerow(["t", "spot", "counted_free"])

    def apply(t, found):
        events = tracker.update(t, *found)
        with open("events.log", "a") as log:
            for e in events:
                log.write(format_event(start, cam["floor"], e) + "\n")
        seats = tracker.snapshot()
        board.update(cam["floor"], seats, time.monotonic())
        if writer:
            writer.writerows([round(t, 2), s["id"], s["counted_free"]] for s in seats)

    pool = ThreadPoolExecutor(max_workers=1)
    pending, next_t, index, seats = None, 0.0, 0, []
    began = time.monotonic()
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        t = time.monotonic() - began if live else index / fps
        index += 1
        if pending and pending[1].done():
            apply(pending[0], pending[1].result())
            pending, seats = None, tracker.snapshot()
        if t >= next_t and not pending:
            next_t = t + cfg["interval_s"]
            if args.fast:
                apply(t, detector.detect(frame))
            else:
                # off the main thread so the view keeps moving during detection
                pending = (t, pool.submit(detector.detect, frame.copy()))
        if not args.fast:
            draw(frame, seats)
            wait = 1 if live else max(1, int((t - (time.monotonic() - began)) * 1000))
            if cv2.waitKey(wait) & 0xFF == ord("q"):
                server.shutdown()
                server = None
                break

    cap.release()
    pool.shutdown()
    cv2.destroyAllWindows()
    if samples:
        samples.close()
    if server:
        print("Video ended. The page shows 'no data' after 30 s. Ctrl+C to stop.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            server.shutdown()


if __name__ == "__main__":
    main()
