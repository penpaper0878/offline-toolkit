"""The organisation's letterhead (PLAT-017): the logo as stored, and the logo, address and contact on every report."""

import hashlib
import io

import openpyxl
import pytest
from docx import Document
from PIL import Image

from app.core.errors import Invalid
from app.modules.identity.logo import MAX_SIDE, normalise_logo
from app.modules.structural.domain.registry import ELEMENTS
from app.modules.structural.exports import pdf_report
from app.modules.structural.exports.bbs_xlsx import build_bbs_xlsx
from app.modules.structural.exports.docx_report import TEXT_WIDTH, build_docx
from app.modules.structural.exports.letterhead import LOGO_PANEL_MM, address_line, logo_fit
from app.modules.structural.service import calculate

MM = 72 / 25.4
META = {"organization": "Sahyadri Consultants", "project": "Ward 12 Community Hall", "job": "SC-1201", "client": "Rajkot Municipal Corporation",
        "calculation": "RCC beam X1", "revision": "R0", "designed": "Asha Kulkarni", "checked": "Vikram Rao", "date": "07 Dec 2026",
        "footer": "CivilLabPro OS  |  beam engine  |  design 0123abcd"}
ADDRESS = {"address": "4th floor, Shanti Arcade\nNear Kalawad Road\nRajkot 360005", "contact": "+91 281 255 0000, office@sahyadri.example"}
LINE = "4th floor, Shanti Arcade, Near Kalawad Road, Rajkot 360005  |  +91 281 255 0000, office@sahyadri.example"


def _image(fmt: str, size=(300, 100), mode="RGB", **save) -> bytes:
    im = Image.new(mode, size, {"RGB": (31, 95, 191), "RGBA": (31, 95, 191, 120), "1": 1}[mode])
    buf = io.BytesIO()
    im.save(buf, fmt, **save)
    return buf.getvalue()


def _logo() -> bytes:
    return normalise_logo(_image("JPEG"))[0]


# The logo as stored


def test_a_logo_is_stored_as_a_png_with_its_digest():
    png, digest = normalise_logo(_image("JPEG"))
    with Image.open(io.BytesIO(png)) as im:
        assert (im.format, im.mode, im.size) == ("PNG", "RGB", (300, 100))
    assert digest == hashlib.sha256(png).hexdigest()
    png, _ = normalise_logo(_image("PNG", mode="RGBA"))
    with Image.open(io.BytesIO(png)) as im:  # transparency kept
        assert im.mode == "RGBA" and im.getpixel((0, 0))[3] == 120


def test_a_large_logo_is_scaled_down_and_a_photographed_one_turned_upright():
    png, _ = normalise_logo(_image("PNG", size=(3000, 1000)))
    with Image.open(io.BytesIO(png)) as im:
        assert im.size == (MAX_SIDE, 400)
    exif = Image.Exif()
    exif[0x0112] = 6  # taken with the camera on its side: to be turned a quarter clockwise
    png, _ = normalise_logo(_image("JPEG", size=(300, 100), exif=exif))
    with Image.open(io.BytesIO(png)) as im:
        assert im.size == (100, 300)


@pytest.mark.parametrize(("raw", "message"), [
    (b"not an image at all", "not a PNG or JPEG"),
    (_image("GIF"), "must be a PNG or JPEG image, not GIF"),
    (_image("PNG", size=(12, 40)), "at least 16 pixels"),
    (_image("PNG", size=(8000, 6000), mode="1"), "under 40 million pixels"),  # a few kilobytes that would unpack to 48 million pixels
    (_image("PNG", size=(300, 100))[:-40], "damaged"),
    (b"\x89PNG" + bytes(2 * 1024 * 1024), "the limit is 2 MB"),
])
def test_anything_but_a_sound_png_or_jpeg_is_refused(raw, message):
    with pytest.raises(Invalid, match=message):
        normalise_logo(raw)


# The letterhead's parts


def test_the_address_line_joins_the_address_and_the_contact():
    assert address_line(ADDRESS) == LINE
    assert address_line({"address": "Rajkot", "contact": ""}) == "Rajkot"
    assert address_line({"contact": "office@sahyadri.example"}) == "office@sahyadri.example"
    assert address_line({"address": "", "contact": "  "}) == address_line({}) == ""


def test_a_logo_fits_its_box_keeping_its_proportions():
    png = _logo()  # 300 by 100
    assert logo_fit(png, 30, 17.6) == pytest.approx((30, 10))
    assert logo_fit(png, 60, 10) == pytest.approx((30, 10))


# On the reports


class _Recorder(pdf_report._NumberedCanvas):
    """The PDF's canvas, noting what it draws on each page."""

    drawn: list[tuple] = []

    def drawString(self, x, y, text, *a, **k):  # noqa: N802 (reportlab API)
        _Recorder.drawn.append(("text", self._pageNumber, round(x / MM, 1), round(y / MM, 1), text))
        return super().drawString(x, y, text, *a, **k)

    def drawImage(self, image, x, y, width=None, height=None, *a, **k):  # noqa: N802
        _Recorder.drawn.append(("image", self._pageNumber, round(x / MM, 1), round(y / MM, 1), round(width / MM, 1), round(height / MM, 1)))
        return super().drawImage(image, x, y, width, height, *a, **k)


def _pdf(monkeypatch, meta) -> tuple[bytes, list[tuple]]:
    monkeypatch.setattr(pdf_report, "_NumberedCanvas", _Recorder)
    _Recorder.drawn = []
    spec = ELEMENTS["beam"]
    inputs, result = calculate("beam", {})
    return pdf_report.build_pdf(meta, inputs, spec.input_schema(), result), _Recorder.drawn


def test_the_pdf_title_block_carries_the_logo_and_the_foot_of_each_page_the_address(monkeypatch):
    pdf, drawn = _pdf(monkeypatch, {**META, **ADDRESS, "logo": _logo()})
    pages = max(d[1] for d in drawn)
    assert pages > 1
    # the logo, 30 by 10 mm inside the 34 mm panel and 21.6 mm of three rows, centred, on every page; stored in the file once.
    # The block's top is 10 mm below the page's (287 mm up), so its rows end at 265.4 mm and the logo starts 5.8 mm above that.
    assert [d for d in drawn if d[0] == "image"] == [("image", p, 17.0, 271.2, 30.0, 10.0) for p in range(1, pages + 1)]
    assert pdf.count(b"/Subtype /Image") == 1
    # the boxes start after the panel; the address line sits above the footer
    assert ("text", 1, round(15 + LOGO_PANEL_MM + 1.5, 1), 284.4, "ORGANISATION") in drawn
    assert [d for d in drawn if d[0] == "text" and d[3] == 12.4] == [("text", p, 15.0, 12.4, LINE) for p in range(1, pages + 1)]


def test_without_a_letterhead_the_pdf_is_as_before(monkeypatch):
    pdf, drawn = _pdf(monkeypatch, META)
    assert b"/Subtype /Image" not in pdf and not [d for d in drawn if d[0] == "image" or d[3] == 12.4]
    assert ("text", 1, 16.5, 284.4, "ORGANISATION") in drawn


def test_the_word_report_carries_the_logo_and_the_address_line():
    spec = ELEMENTS["beam"]
    inputs, result = calculate("beam", {})
    doc = Document(io.BytesIO(build_docx({**META, **ADDRESS, "logo": _logo()}, inputs, spec.input_schema(), result)))
    sec = doc.sections[0]
    block = sec.header.tables[0]
    assert [round(c.width.mm, 1) for c in block.columns] == [LOGO_PANEL_MM, 58.4, 58.4, 29.2] and sum(c.width.mm for c in block.columns) == pytest.approx(TEXT_WIDTH, abs=0.01)
    panel = {block.cell(r, 0)._tc for r in range(3)}
    assert len(panel) == 1 and "<a:blip " in block.cell(0, 0)._tc.xml  # one cell down the three rows, holding the picture
    assert [block.cell(r, c).text.split("\n") for r, c in ((0, 1), (1, 3), (2, 2))] == [
        ["ORGANISATION", "Sahyadri Consultants"], ["REV.", "R0"], ["CHECKED", "Vikram Rao"]]
    pic = sec.header.part.related_parts
    assert any(p.content_type == "image/png" for p in pic.values())
    lines = sec.footer.paragraphs
    assert lines[0].text == LINE and lines[1].text.startswith(META["footer"] + "\tPage ")
    # without a letterhead, three columns and the footer line alone
    plain = Document(io.BytesIO(build_docx(META, inputs, spec.input_schema(), result))).sections[0]
    assert len(plain.header.tables[0].columns) == 3 and len(plain.footer.paragraphs) == 1


def test_the_bar_schedule_names_the_organisation_at_its_top_right():
    _, result = calculate("beam", {})
    ws = openpyxl.load_workbook(io.BytesIO(build_bbs_xlsx({**META, **ADDRESS, "logo": _logo()}, result["bbs"])))["BBS"]
    assert [ws.cell(r, 9).value for r in (1, 2, 3)] == ["Sahyadri Consultants", "4th floor, Shanti Arcade, Near Kalawad Road, Rajkot 360005",
                                                         ADDRESS["contact"]]
    assert ws["A1"].value == "Bar bending schedule" and ws["A8"].value is not None  # the schedule itself where it was
    ws = openpyxl.load_workbook(io.BytesIO(build_bbs_xlsx(META, result["bbs"])))["BBS"]
    assert [ws.cell(r, 9).value for r in (1, 2)] == ["Sahyadri Consultants", None]
