from seats.logic import SeatTracker, Settings

C = (100, 100, 200, 200)   # chair
P = (90, 50, 210, 210)     # person on that chair


def make():
    return SeatTracker([C], Settings())


def run(tr, start, end, persons=(), chairs=(C,)):
    events = []
    for t in range(start, end + 1, 2):
        events += tr.update(t, list(persons), list(chairs))
    return events


def seat(tr):
    return tr.snapshot()[0]


def test_sit_30s_turns_occupied():
    tr = make()
    run(tr, 0, 28, [P]); assert seat(tr)["state"] == "Free"
    run(tr, 30, 30, [P]); assert seat(tr)["state"] == "Occupied"


def test_one_missed_detection_does_not_reset():
    tr = make()
    run(tr, 0, 12, [P]); run(tr, 14, 14); run(tr, 16, 30, [P])
    assert seat(tr)["state"] == "Occupied"


def test_passer_by_stays_free():
    tr = make()
    run(tr, 0, 40); run(tr, 42, 50, [P]); run(tr, 52, 100)
    assert seat(tr)["state"] == "Free"


def test_leave_then_away_then_free():
    tr = make()
    run(tr, 0, 60, [P])
    run(tr, 62, 118); assert seat(tr)["state"] == "Occupied"
    run(tr, 120, 120); assert seat(tr)["state"] == "Away"
    run(tr, 122, 658); assert seat(tr)["state"] == "Away"
    run(tr, 660, 660); assert seat(tr)["state"] == "Free"
    assert seat(tr)["counted_free"]


def test_single_false_detection_does_not_restart_leave_timer():
    tr = make()
    run(tr, 0, 60, [P]); run(tr, 62, 88); run(tr, 90, 90, [P]); run(tr, 92, 120)
    assert seat(tr)["state"] == "Away"


def test_just_sat_down_is_not_counted_free():
    tr = make()
    run(tr, 0, 60); assert seat(tr)["counted_free"]
    run(tr, 62, 62, [P])
    assert seat(tr)["state"] == "Free" and not seat(tr)["counted_free"]


def test_return_before_expiry_never_turns_free():
    tr = make()
    run(tr, 0, 60, [P]); run(tr, 62, 650)
    events = run(tr, 652, 700, [P])
    assert "Free" not in [e.new for e in events]
    assert seat(tr)["state"] == "Occupied"


D = (500, 100, 600, 200)
E = (180, 100, 280, 200)   # partial chair beside the person


def test_dark_camera_counts_nothing_free():
    tr = make()
    run(tr, 0, 60); run(tr, 62, 124, chairs=[])
    assert seat(tr)["missing"] and not seat(tr)["counted_free"]


def test_moved_chair_keeps_state():
    tr = make()
    run(tr, 0, 60, [P]); run(tr, 62, 120)
    events = run(tr, 122, 200, chairs=[D])
    assert len(tr.snapshot()) == 1
    assert seat(tr)["box"] == D and seat(tr)["state"] == "Away" and not seat(tr)["missing"]
    assert "Away (moved)" in [e.new for e in events]


def test_new_still_chair_adds_a_spot():
    tr = make()
    run(tr, 0, 64, chairs=[C, D])
    assert len(tr.snapshot()) == 2


def test_partial_chair_next_to_person_adds_nothing():
    tr = make()
    run(tr, 0, 200, [P], chairs=[E])
    assert len(tr.snapshot()) == 1


def test_uneven_check_times_still_turn_occupied():
    tr = make()
    for k in range(20):                     # real video never lands on exact seconds
        tr.update(k * 2.033, [P], [C])
    assert seat(tr)["state"] == "Occupied"


def test_flickering_sitter_is_never_counted_free():
    tr = make()
    for k in range(100):
        tr.update(2 * k, [P] if k % 4 else [], [C])
        if k:
            assert not seat(tr)["counted_free"], k


def test_missed_check_after_late_return_does_not_free_the_seat():
    tr = make()
    run(tr, 0, 60, [P]); run(tr, 62, 656); run(tr, 658, 658, [P]); run(tr, 660, 660)
    assert seat(tr)["state"] == "Away" and not seat(tr)["counted_free"]


def test_seat_box_does_not_shrink_onto_partly_hidden_chair():
    sitter, strip = (60, 50, 175, 210), (170, 100, 200, 200)
    tr = make()
    tr.update(0, [sitter], [strip]); tr.update(2, [], [strip])
    run(tr, 4, 120, [sitter], [strip])
    assert seat(tr)["box"] == C and seat(tr)["state"] == "Occupied"


def test_slightly_nudged_chair_box_is_followed():
    nudged = (130, 100, 230, 200)
    tr = make()
    run(tr, 0, 10, chairs=[nudged])
    assert seat(tr)["box"] == nudged


def test_flickering_sitter_gets_no_phantom_spot():
    tr = make()
    run(tr, 0, 60, [P])
    for t in range(62, 200, 2):
        tr.update(t, [P] if t % 4 == 0 else [], [E])
    assert len(tr.snapshot()) == 1


def test_chair_pushed_away_just_before_leaving_keeps_its_seat():
    tr = make()
    run(tr, 0, 100, [P]); run(tr, 102, 106, [P], [D]); run(tr, 108, 170, chairs=[D])
    assert len(tr.snapshot()) == 1
    assert seat(tr)["box"] == D and seat(tr)["state"] == "Away"


def test_sitter_covering_two_chairs_takes_both():
    back, used, sitter = (150, 120, 190, 160), (120, 100, 260, 220), (110, 60, 270, 230)
    tr = SeatTracker([back, used], Settings())
    run(tr, 0, 40, [sitter], [back, used])
    assert [s["state"] for s in tr.snapshot()] == ["Occupied", "Occupied"]


def test_missing_chair_coming_back_is_logged():
    tr = make()
    run(tr, 0, 60); run(tr, 62, 124, chairs=[])
    assert [(e.old, e.new) for e in run(tr, 126, 126)] == [("Missing", "Free")]
