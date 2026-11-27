from datetime import datetime

import cv2
from ultralytics.utils import ASSETS

from seats.app import format_event, settings_from
from seats.detector import Detector
from seats.logic import Event, SeatTracker


def test_log_line():
    line = format_event(datetime(2026, 11, 28, 14, 0, 0), 2, Event(310.0, 14, "Occupied", "Away"))
    assert line == "2026-11-28 14:05:10, floor 2, spot 14, Occupied -> Away"


def test_detector_finds_people():
    persons, chairs = Detector("yolo11n.pt").detect(cv2.imread(str(ASSETS / "bus.jpg")))
    assert len(persons) >= 1 and chairs == []


def test_long_check_interval_does_not_flap():
    tr = SeatTracker([(100, 100, 200, 200)], settings_from({"away_s": 600, "interval_s": 10}))
    events = []
    for k in range(30):
        events += tr.update(k * 10.033, [(90, 50, 210, 210)], [(100, 100, 200, 200)])
    assert [e.new for e in events] == ["Occupied"]
