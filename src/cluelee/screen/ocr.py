"""On-device text extraction with the Vision framework (no permission needed)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass


@dataclass(frozen=True)
class TextBox:
    """A recognised text run; coordinates are normalised, origin bottom-left (Vision's)."""

    text: str
    x: float
    y: float
    width: float
    height: float


def group_lines(boxes: list[TextBox]) -> str:
    """Join boxes into reading order: top to bottom, left to right within a visual line.

    Two boxes share a line when their vertical centres each fall inside the other's span.
    """
    lines: list[list[TextBox]] = []
    for box in sorted(boxes, key=lambda b: -(b.y + b.height / 2)):
        mid = box.y + box.height / 2
        for line in lines:
            ref = line[0]
            ref_mid = ref.y + ref.height / 2
            if ref.y <= mid <= ref.y + ref.height and box.y <= ref_mid <= box.y + box.height:
                line.append(box)
                break
        else:
            lines.append([box])
    return "\n".join(" ".join(b.text for b in sorted(line, key=lambda b: b.x)) for line in lines)


def recognize_text(image: bytes) -> str:
    """Blocking OCR of encoded image bytes (JPEG/PNG)."""
    from Foundation import NSData
    from Vision import (
        VNImageRequestHandler,
        VNRecognizeTextRequest,
        VNRequestTextRecognitionLevelAccurate,
    )

    request = VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(VNRequestTextRecognitionLevelAccurate)
    request.setUsesLanguageCorrection_(False)  # better for code
    handler = VNImageRequestHandler.alloc().initWithData_options_(
        NSData.dataWithBytes_length_(image, len(image)), None
    )
    ok, error = handler.performRequests_error_([request], None)
    if not ok:
        raise RuntimeError(f"text recognition failed: {error}")
    boxes: list[TextBox] = []
    for obs in request.results() or []:
        candidates = obs.topCandidates_(1)
        if not candidates:
            continue
        bb = obs.boundingBox()
        boxes.append(
            TextBox(
                str(candidates[0].string()),
                float(bb.origin.x),
                float(bb.origin.y),
                float(bb.size.width),
                float(bb.size.height),
            )
        )
    return group_lines(boxes)


async def extract_text(image: bytes) -> str:
    return await asyncio.to_thread(recognize_text, image)
