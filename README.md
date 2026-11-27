# Library Seat Availability (stage 1)

Shows each seat as green (free), yellow (sitter away under 10 minutes) or red (taken), from
one recording or webcam, with free counts per floor on a phone page.

Design: `docs/superpowers/specs/concept and mechanism.md`

## Install

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The first run downloads the model file `yolo11n.pt`.
Ultralytics collects anonymous usage analytics by default. To turn it off:
`yolo settings sync=False`.

## Run

1. Record a table and its chairs with a still camera. Get permission from anyone filmed.
   Save the file as `videos/table.mp4`.
2. In `config.json`, set `camera.source` (a file path, or `0` for the webcam), `floor` and
   `start_time` (when the recording began). For a short demo, lower `away_s` (seconds).
3. Mark the chairs: `python setup_spots.py`. Do this on a frame where the chairs are visible.
4. Start: `python -m seats.app`. Press `q` in the video window to quit.
5. On a phone on the same network, open `http://<computer-ip>:8000`.
   Anyone on that network can open the page. It shows no video.

State changes are appended to `events.log`.

## Check accuracy

1. Write `truth.csv` from what you see in the recording. Times are seconds into the video:

   ```csv
   spot,start_s,end_s,state
   1,0,120,free
   1,120,900,occupied
   1,900,1500,away
   ```

2. Run `python -m seats.app --fast --samples samples.csv`
3. Run `python evaluate.py truth.csv samples.csv`

`false_free` is the serious error: the system offered a seat that was not free. Seats are not
counted free for the first 30 seconds after someone sits, or while their chair is not detected,
so some `missed_free` results are expected.
`unmatched_free` counts "free" results for seat numbers that are not in `truth.csv`. Check
each one: it may be a seat that does not exist.

## Tests

```bash
python -m pytest
```

## Known limits

- One camera only. Other floors show "no data".
- Belongings left behind do not stop a seat turning green after 10 minutes.
- A seat fully hidden for 10 minutes can wrongly turn green.
- A person standing close to a chair for 30 seconds can look like a sitter.
- A sitter detected in under 80% of checks never turns red for good. The seat is not counted
  free while they are being seen, but can turn green soon after they step away.
- One person covering two chairs marks both as taken.
- A camera that freezes on one picture is not detected.
- A phone returning from sleep can show old counts for a few seconds. iOS older than 16
  always shows "No data".
- State is held in memory. After a restart, away seats show as free.
- A green seat can be taken while a student is walking over.
- Ultralytics YOLO is AGPL-3.0 licensed. Review this before college integration.
- Using college CCTV needs the college's permission.
