"""Check Firefox accessibility coordinates against actual screenshot geometry.

The reDroid Firefox URL bar can shift virtual content bounds by its height.
Control borders provide a pixel witness without OCR, DOM access or state writes.
"""

from __future__ import annotations

import hashlib
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from statistics import mean

from mws_170_gui_acceptance import AndroidAcceptance
from PIL import Image


def bounds(node: ET.Element) -> tuple[int, ...]:
    return tuple(map(int, re.findall(r"\d+", node.get("bounds", ""))))


def coordinate_offset(root: ET.Element, screenshot: Path) -> tuple[int, dict[str, float]]:
    view = next((n for n in root.iter("node") if n.get("class") == "android.webkit.WebView"), root)
    boxes = [
        bounds(n)
        for n in view.iter("node")
        if n.get("class") in {"android.widget.Button", "android.widget.EditText"}
    ]
    boxes = [b for b in boxes if len(b) == 4 and b[2] - b[0] > 80 and b[3] - b[1] > 40]
    with Image.open(screenshot) as source:
        pixels = source.convert("RGB")
    data = pixels.load()
    toolbar = next(
        (
            bounds(n)
            for n in root.iter("node")
            if n.get("resource-id", "").endswith("/composable_toolbar")
        ),
        (),
    )
    height = toolbar[3] - toolbar[1] if len(toolbar) == 4 else 0
    height = height if height > 0 else round(pixels.width * 112 / 720)

    def edge(box, y):
        xs = range(max(0, box[0] + 25), min(pixels.width, box[2] - 25), 7)
        if not xs:
            return 0.0
        return max(
            (
                mean(
                    sum(abs(data[x, row][c] - data[x, row + 2][c]) for c in range(3)) / 3
                    for x in xs
                )
                for row in range(y - 3, y + 4)
                if 0 <= row < row + 2 < pixels.height
            ),
            default=0.0,
        )

    scores = {
        str(offset): mean(
            [min(edge(box, box[1] + offset), edge(box, box[3] + offset)) for box in boxes]
        )
        if boxes
        else 0.0
        for offset in (0, height, -height)
    }
    best = max(scores, key=scores.__getitem__)
    shift = int(best) if scores[best] >= 8 and scores[best] > scores["0"] + 6 else 0
    return shift, scores


class ScreenshotAcceptance(AndroidAcceptance):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._last_hierarchy: ET.Element | None = None
        self._tap_image: Path | None = None

    def tap(self, text: str):
        for _ in range(3):
            try:
                return super().tap(text)
            except _OffscreenControl as exc:
                self._tap_image = None
                start, end = (0.78, 0.3) if exc.y >= self.height - 42 else (0.3, 0.78)
                gutter = str(self.width - 20)
                self.adb(
                    "shell",
                    "input",
                    "swipe",
                    gutter,
                    str(int(self.height * start)),
                    gutter,
                    str(int(self.height * end)),
                    "350",
                )
                self.actions.append(
                    {"action": "scroll_to_reveal_control", "text": text, "clipped_y": exc.y}
                )
                time.sleep(0.5)
                self.capture("control-revealed")
        raise RuntimeError(f"Control remained clipped after scrolling: {text}")

    def source_hashes(self):
        hashes = super().source_hashes()
        path = Path(__file__).resolve()
        hashes[str(path.relative_to(path.parents[1]))] = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        return hashes

    def hierarchy(self):
        self._last_hierarchy = super().hierarchy()
        return self._last_hierarchy

    def capture(self, label):
        super().capture(label)
        if label == "before-tap":
            self._tap_image = self.output / f"{self.step:03d}-{label}.png"

    def adb(self, *args):
        if args[:3] == ("shell", "input", "tap") and self._tap_image is not None:
            if self._last_hierarchy is None:
                raise RuntimeError("Screenshot tap has no preceding accessibility tree")
            shift, scores = coordinate_offset(self._last_hierarchy, self._tap_image)
            x, y = int(args[3]), int(args[4])
            if not 42 <= y + shift < self.height - 42:
                raise _OffscreenControl(y + shift)
            self.actions.append(
                {
                    "action": "tap_coordinate_check",
                    "accessibility_point": [x, y],
                    "actual_point": [x, y + shift],
                    "offset_y": shift,
                    "border_scores": scores,
                    "witness": "actual screenshot control borders; no OCR or state injection",
                }
            )
            args = (*args[:4], str(y + shift), *args[5:])
            self._tap_image = None
        return super().adb(*args)


class _OffscreenControl(RuntimeError):
    def __init__(self, y: int):
        super().__init__(f"Control at y={y} needs scrolling before a visible tap")
        self.y = y
