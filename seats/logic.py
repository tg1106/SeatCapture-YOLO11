"""Seat states and timers. Pure logic: boxes and a timestamp in, events out."""
import math
from collections import deque
from dataclasses import dataclass, field

Box = tuple[float, float, float, float]  # x1, y1, x2, y2


@dataclass
class Settings:
    sit_s: float = 30
    leave_s: float = 60
    away_s: float = 600
    chair_gone_s: float = 60
    chair_still_s: float = 60
    confirm_s: float = 10
    majority: float = 0.8
    person_overlap: float = 0.5


@dataclass
class Event:
    t: float
    spot_id: int
    old: str
    new: str


@dataclass
class Spot:
    id: int
    box: Box
    state: str = "Free"
    last_seen: float = 0.0               # last confirmed sighting of a person
    chair_seen: float | None = None
    missing: bool = False
    present: bool = False
    samples: deque = field(default_factory=deque)  # (t, person present)
    full_area: float = 0.0               # size of the chair when fully visible

    def __post_init__(self):
        self.full_area = _area(self.box)


def _area(b: Box) -> float:
    return max(0, b[2] - b[0]) * max(0, b[3] - b[1])


def _inter(a: Box, b: Box) -> float:
    return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def _centre(b: Box) -> tuple[float, float]:
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def _iou(a: Box, b: Box) -> float:
    i = _inter(a, b)
    union = _area(a) + _area(b) - i
    return i / union if union else 0.0


class SeatTracker:
    def __init__(self, boxes: list[Box], settings: Settings):
        self.s = settings
        self.spots = [Spot(i + 1, tuple(b)) for i, b in enumerate(boxes)]
        self.candidates = []  # unclaimed chairs: [box, since, last seen]
        self.persons = []     # (t, box) of people seen in the last sit_s
        self.t = None
        self.start = None

    def update(self, t: float, persons: list[Box], chairs: list[Box]) -> list[Event]:
        if self.start is None:
            self.start = t
        self.t = t
        self.persons = [(w, b) for w, b in self.persons if t - w < self.s.sit_s]
        self.persons += [(t, p) for p in persons]
        self._mark_present(persons)
        events = []
        unmatched = self._match_chairs(t, chairs, events)
        for spot in self.spots:
            self._step(spot, t, events)
            self._check_missing(spot, t, events)
        self._claim_chairs(t, unmatched, events)
        return events

    def snapshot(self) -> list[dict]:
        out = []
        for p in self.spots:
            recent = p.chair_seen is not None and self.t - p.chair_seen < self.s.chair_gone_s
            out.append(dict(
                id=p.id, box=p.box, state=p.state, missing=p.missing,
                present=self._seen_recently(p, self.t), chair_recent=recent,
                counted_free=(p.state == "Free" and not p.missing and recent
                              and not self._seen_recently(p, self.t)),
            ))
        return out

    def _mark_present(self, persons):
        # one person may cover several chairs: mark them all, erring towards "taken"
        for spot in self.spots:
            spot.present = any(
                _inter(p, spot.box) >= self.s.person_overlap * (_area(spot.box) or 1) for p in persons)

    def _seen_recently(self, spot, t):
        """Any sighting at all, confirmed or not. Used wherever a wrong "free" is at stake."""
        return any(there for when, there in spot.samples if t - when < self.s.sit_s)

    def _match_chairs(self, t, chairs, events):
        """Match detections to spots, best first. Returns the unmatched detections."""
        pairs = sorted(
            ((_iou(c, p.box), ci, p) for ci, c in enumerate(chairs) for p in self.spots),
            key=lambda x: x[0], reverse=True,
        )
        used_chairs, used_spots = set(), set()
        for score, ci, spot in pairs:
            if score < 0.3:
                break
            if ci in used_chairs or spot.id in used_spots:
                continue
            used_chairs.add(ci)
            used_spots.add(spot.id)
            spot.chair_seen = t
            if spot.missing:
                spot.missing = False
                events.append(Event(t, spot.id, "Missing", spot.state))
            # follow small nudges, but never shrink onto the visible part of a hidden chair
            if not spot.present and _area(chairs[ci]) >= 0.8 * spot.full_area:
                spot.box = tuple(chairs[ci])
        return [c for i, c in enumerate(chairs) if i not in used_chairs]

    def _step(self, spot, t, events):
        s = self.s
        if spot.present and any(there for when, there in spot.samples if t - when <= s.confirm_s):
            spot.last_seen = t
        spot.samples.append((t, spot.present))
        # keep the newest sample that is already sit_s old, so the window can span it
        while len(spot.samples) > 1 and t - spot.samples[1][0] >= s.sit_s:
            spot.samples.popleft()

        old = spot.state
        if old != "Occupied" and self._sitting(spot, t):
            spot.state, spot.last_seen = "Occupied", t
        elif old == "Occupied" and t - spot.last_seen >= s.leave_s:
            spot.state = "Away"
        elif old == "Away" and t - spot.last_seen >= s.away_s and not self._seen_recently(spot, t):
            spot.state = "Free"
        if spot.state != old:
            events.append(Event(t, spot.id, old, spot.state))

    def _sitting(self, spot, t):
        span = t - spot.samples[0][0]
        share = sum(there for _, there in spot.samples) / len(spot.samples)
        return span >= self.s.sit_s and share >= self.s.majority

    def _check_missing(self, spot, t, events):
        seen = self.start if spot.chair_seen is None else spot.chair_seen
        if (not spot.missing and not self._seen_recently(spot, t)
                and t - seen >= self.s.chair_gone_s):
            spot.missing = True
            events.append(Event(t, spot.id, spot.state, "Missing"))

    def _claim_chairs(self, t, unmatched, events):
        """A chair that stays still elsewhere moves a missing spot there, or adds a spot."""
        self.candidates = [c for c in self.candidates if t - c[2] <= self.s.confirm_s]
        for box in unmatched:
            # a chair partly hidden by its sitter must not turn into a new free seat
            if any(_inter(box, p) > 0.2 * _area(box) for _, p in self.persons):
                continue
            known = next((c for c in self.candidates if _iou(box, c[0]) >= 0.5), None)
            if known:
                known[0], known[2] = tuple(box), t
            else:
                self.candidates.append([tuple(box), t, t])

        for cand in list(self.candidates):
            box, since, seen = cand
            if seen != t or t - since < self.s.chair_still_s:
                continue
            self.candidates.remove(cand)
            missing = [p for p in self.spots if p.missing]
            if missing:
                spot = min(missing, key=lambda p: math.dist(_centre(p.box), _centre(box)))
                spot.box, spot.missing, spot.chair_seen = box, False, t
                spot.full_area = _area(box)
                events.append(Event(t, spot.id, spot.state, f"{spot.state} (moved)"))
            else:
                spot = Spot(max((p.id for p in self.spots), default=0) + 1, box, chair_seen=t)
                self.spots.append(spot)
                events.append(Event(t, spot.id, "New", "Free"))
