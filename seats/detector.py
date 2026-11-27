"""Frame to person and chair boxes, using a pretrained YOLO model."""
import torch
from ultralytics import YOLO

PERSON, CHAIR = 0, 56  # COCO class ids


class Detector:
    def __init__(self, model: str):
        self.model = YOLO(model)
        self.device = ("cuda" if torch.cuda.is_available()
                       else "mps" if torch.backends.mps.is_available() else "cpu")

    def detect(self, frame):
        found = self.model.predict(frame, classes=[PERSON, CHAIR], conf=0.35,
                                   device=self.device, verbose=False)[0].boxes
        persons, chairs = [], []
        for box, cls in zip(found.xyxy.tolist(), found.cls.tolist()):
            (persons if int(cls) == PERSON else chairs).append(tuple(box))
        return persons, chairs
