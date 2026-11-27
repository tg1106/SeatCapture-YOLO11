"""Draw a box around each chair on the first frame and save them."""
import json
import sys
from pathlib import Path

import cv2

from seats.app import open_video

cam = json.loads(Path("config.json").read_text())["camera"]
cap = open_video(cam["source"])
ok, frame = cap.read()
cap.release()
if not ok:
    sys.exit("Could not read a frame")

print("Drag a box around each chair, press Enter after each, then Esc when done.")
rois = cv2.selectROIs("Mark chairs", frame)
cv2.destroyAllWindows()
boxes = [[int(x), int(y), int(x + w), int(y + h)] for x, y, w, h in rois if w and h]
if not boxes:
    sys.exit("No chairs marked; nothing saved")
Path(cam["spots"]).write_text(json.dumps(boxes))
print(f"Saved {len(boxes)} chairs to {cam['spots']}")
