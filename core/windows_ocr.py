"""Read text and its bounds from an in-memory BGRA image with Windows OCR."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TextLine:
    text: str
    x: float
    y: float
    height: float
    width: float = 0


def _label_groups(line, label):
    """Find a line or consecutive words in the same recognition result."""
    def normalize(text):
        return " ".join(text.split()).strip("'\"“”").casefold()

    label = normalize(label)
    words = list(line.words)
    if normalize(line.text) == label:
        yield line.text, [word.bounding_rect for word in words]
        return
    count = len(label.split())
    if not count:
        return
    for i in range(len(words) - count + 1):
        span = words[i:i + count]
        content = " ".join(word.text for word in span)
        if normalize(content) == label:
            boxes = [word.bounding_rect for word in span]
            # Don't bridge widely separated toolbar buttons.
            ordered = sorted(boxes, key=lambda b: b.x)
            if all(b.x - (a.x + a.width) <= max(a.height, b.height)
                   for a, b in zip(ordered, ordered[1:])):
                yield content, boxes


class WindowsOCR:
    def __init__(self, *, english=False):
        from winrt.windows.globalization import Language
        from winrt.windows.media.ocr import OcrEngine

        engine = None if english else OcrEngine.try_create_from_user_profile_languages()
        self._max_image_dimension = OcrEngine.max_image_dimension
        self._engine = (engine or OcrEngine.try_create_from_language(Language("en-GB"))
                        or OcrEngine.try_create_from_language(Language("en-US")))
        if self._engine is None:
            raise RuntimeError("Windows OCR language unavailable")

    async def read(self, pixels, *, words=False, label=None):
        from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
        from winrt.windows.storage.streams import DataWriter

        height, width = pixels.shape[:2]
        if max(width, height) > self._max_image_dimension:
            import cv2

            scale = self._max_image_dimension / max(width, height)
            pixels = cv2.resize(pixels, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA)
        sx, sy = width / pixels.shape[1], height / pixels.shape[0]
        writer = DataWriter()
        try:
            writer.write_bytes(pixels.tobytes())
            bitmap = SoftwareBitmap.create_copy_with_alpha_from_buffer(
                writer.detach_buffer(), BitmapPixelFormat.BGRA8, pixels.shape[1], pixels.shape[0],
                BitmapAlphaMode.IGNORE,
            )
            try:
                result = await self._engine.recognize_async(bitmap)
                found = []
                for line in result.lines:
                    if line.words:
                        groups = (_label_groups(line, label) if label is not None
                                  else [(word.text, [word.bounding_rect]) for word in line.words] if words
                                  else [(line.text, [word.bounding_rect for word in line.words])])
                        for content, boxes in groups:
                            left, top = min(b.x for b in boxes), min(b.y for b in boxes)
                            right, bottom = max(b.x + b.width for b in boxes), max(b.y + b.height for b in boxes)
                            found.append(TextLine(content, left * sx, top * sy,
                                                  (bottom - top) * sy, (right - left) * sx))
                return found
            finally:
                bitmap.close()
        finally:
            writer.close()
