"""读取 PDF 页数，转为 PNG。"""

from __future__ import annotations

import threading
import time
from io import BytesIO

import pypdfium2

from log import task_log

IMAGE_DPI = 144
_SCALE = IMAGE_DPI / 72
_LOCK = threading.Lock()


def _elapsed_ms(started: float) -> int:
    return int(round((time.perf_counter() - started) * 1000))


def page_count(pdf: bytes) -> int:
    """读取内存 PDF 的页数。失败向上抛出。"""

    with _LOCK:
        document = pypdfium2.PdfDocument(pdf)
        try:
            return len(document)
        finally:
            document.close()


def to_pngs(pdf: bytes) -> list[bytes]:
    """ PDF 转为 PNG。"""

    started = time.perf_counter()
    try:
        with _LOCK:
            document = pypdfium2.PdfDocument(pdf)
            try:
                pages = len(document)
                images: list[bytes] = []
                for index in range(pages):
                    page = document[index]
                    try:
                        bitmap = page.render(
                            scale=_SCALE, fill_color=(255, 255, 255, 255)
                        )
                        try:
                            image = bitmap.to_pil()
                            try:
                                buffer = BytesIO()
                                image.save(buffer, format="PNG")
                                images.append(buffer.getvalue())
                            finally:
                                image.close()
                        finally:
                            bitmap.close()
                    finally:
                        page.close()
            finally:
                document.close()
    except Exception:
        task_log.image(0, 0, _elapsed_ms(started), "FAIL")
        raise

    task_log.image(pages, sum(len(image) for image in images), _elapsed_ms(started), "OK")
    return images
