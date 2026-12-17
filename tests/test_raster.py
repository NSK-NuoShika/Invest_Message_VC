from io import BytesIO

import pytest
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from pdf import raster


def _blank_pdf(pages: int = 1) -> bytes:
    buffer = BytesIO()
    document = canvas.Canvas(buffer, pagesize=A4)
    for index in range(pages):
        document.drawString(72, 760, f"page {index + 1}")
        document.showPage()
    document.save()
    return buffer.getvalue()


def _colored_pdf(colors: list[tuple[float, float, float]]) -> bytes:
    buffer = BytesIO()
    document = canvas.Canvas(buffer, pagesize=A4)
    for color in colors:
        document.setFillColorRGB(*color)
        document.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
        document.showPage()
    document.save()
    return buffer.getvalue()


def _open(png: bytes) -> Image.Image:
    return Image.open(BytesIO(png))


def test_page_count_single_page() -> None:
    assert raster.page_count(_blank_pdf(1)) == 1


def test_page_count_multiple_pages() -> None:
    assert raster.page_count(_blank_pdf(3)) == 3


def test_page_count_invalid_pdf() -> None:
    with pytest.raises(Exception):
        raster.page_count(b"not a pdf")


def test_to_pngs_invalid_pdf() -> None:
    with pytest.raises(Exception):
        raster.to_pngs(b"not a pdf")


def test_to_pngs_single_page() -> None:
    images = raster.to_pngs(_blank_pdf(1))
    assert len(images) == 1
    image = _open(images[0])
    assert image.format == "PNG"
    assert image.size == (
        round(A4[0] * raster.IMAGE_DPI / 72),
        round(A4[1] * raster.IMAGE_DPI / 72),
    )


def test_to_pngs_multiple_pages() -> None:
    images = raster.to_pngs(_blank_pdf(3))
    assert len(images) == 3
    for data in images:
        assert _open(data).format == "PNG"


def test_to_pngs_keeps_page_order() -> None:
    colors = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
    images = raster.to_pngs(_colored_pdf(colors))
    assert len(images) == 3
    for data, color in zip(images, colors):
        image = _open(data).convert("RGB")
        pixel = image.getpixel((image.width // 2, image.height // 2))
        expected = tuple(round(channel * 255) for channel in color)
        for actual, target in zip(pixel, expected):
            assert abs(actual - target) <= 2


def test_to_pngs_white_background() -> None:
    image = _open(raster.to_pngs(_blank_pdf(1))[0]).convert("RGB")
    assert image.getpixel((0, 0)) == (255, 255, 255)
    assert image.getpixel((image.width - 1, image.height - 1)) == (255, 255, 255)


def test_to_pngs_logs_success(monkeypatch) -> None:
    logged: list[tuple[int, int, int, str]] = []
    monkeypatch.setattr(
        raster.task_log,
        "image",
        lambda pages, byte_size, elapsed_ms, result: logged.append(
            (pages, byte_size, elapsed_ms, result)
        ),
    )
    images = raster.to_pngs(_blank_pdf(2))
    assert len(logged) == 1
    pages, byte_size, elapsed_ms, result = logged[0]
    assert pages == 2
    assert byte_size == sum(len(image) for image in images)
    assert elapsed_ms >= 0
    assert result == "OK"


def test_to_pngs_logs_failure(monkeypatch) -> None:
    logged: list[tuple[int, int, int, str]] = []
    monkeypatch.setattr(
        raster.task_log,
        "image",
        lambda pages, byte_size, elapsed_ms, result: logged.append(
            (pages, byte_size, elapsed_ms, result)
        ),
    )
    with pytest.raises(Exception):
        raster.to_pngs(b"not a pdf")
    assert len(logged) == 1
    pages, byte_size, elapsed_ms, result = logged[0]
    assert (pages, byte_size, result) == (0, 0, "FAIL")
    assert elapsed_ms >= 0
