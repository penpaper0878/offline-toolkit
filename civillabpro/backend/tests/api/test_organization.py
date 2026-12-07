"""The organisation's details and letterhead (PLAT-017): kept by the owner, read by everyone in it, printed on every report."""

import io

import openpyxl
from docx import Document
from PIL import Image

from tests.conftest import register

API = "/api/v1"


def _png(size=(300, 100)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (31, 95, 191)).save(buf, "PNG")
    return buf.getvalue()


def _put_logo(client, headers, body: bytes, kind="image/png"):
    return client.put(f"{API}/organization/logo", headers={**headers, "Content-Type": kind}, content=body)


def test_the_owner_keeps_the_letterhead_and_everyone_reads_it(client, team):
    org = client.get(f"{API}/organization", headers=team["viewer"]).json()
    assert (org["name"], org["kind"], org["address"], org["contact"], org["logo_digest"]) == ("Sahyadri Consultants", "consultant", "", "", None)
    r = client.patch(f"{API}/organization", headers=team["owner"], json={
        "name": "  Sahyadri Consultants LLP ", "address": "4th floor, Shanti Arcade\r\n\r\n  Near Kalawad Road \nRajkot 360005",
        "contact": "+91 281 255 0000, office@sahyadri.example"})
    assert r.status_code == 200, r.text
    org = r.json()
    # trimmed, blank lines dropped, Windows line ends made plain
    assert (org["name"], org["address"]) == ("Sahyadri Consultants LLP", "4th floor, Shanti Arcade\nNear Kalawad Road\nRajkot 360005")
    me = client.get(f"{API}/auth/me", headers=team["engineer"]).json()["organization"]
    assert (me["name"], me["contact"]) == ("Sahyadri Consultants LLP", "+91 281 255 0000, office@sahyadri.example")
    entry = client.get(f"{API}/users/audit", headers=team["owner"]).json()[0]
    assert (entry["action"], entry["summary"]) == ("organization.updated", "Organisation Sahyadri Consultants LLP updated: name, address, contact details")
    # nothing changed, nothing recorded
    assert client.patch(f"{API}/organization", headers=team["owner"], json={"name": "Sahyadri Consultants LLP"}).status_code == 200
    assert client.get(f"{API}/users/audit", headers=team["owner"]).json()[0]["id"] == entry["id"]
    # the address and contact clear; the name and type cannot
    assert client.patch(f"{API}/organization", headers=team["owner"], json={"contact": None}).json()["contact"] == ""
    for body, field in (({"name": None}, "name"), ({"kind": None}, "type"), ({"name": " x "}, "name"), ({"kind": "bank"}, "kind"),
                        ({"address": "1\n2\n3\n4\n5"}, "4 lines"), ({"contact": "a\nb"}, "one line"), ({"address": "x" * 401}, "address")):
        r = client.patch(f"{API}/organization", headers=team["owner"], json=body)
        assert r.status_code == 422 and field in r.text, (body, r.text)
    # only the owner: administrators manage people, not the organisation
    for role in ("admin", "engineer", "reviewer", "viewer"):
        assert client.patch(f"{API}/organization", headers=team[role], json={"contact": "x"}).status_code == 403
        assert _put_logo(client, team[role], _png()).status_code == 403
        assert client.delete(f"{API}/organization/logo", headers=team[role]).status_code == 403


def test_the_logo_is_uploaded_normalised_cached_and_removed(client, team):
    assert client.get(f"{API}/organization/logo", headers=team["viewer"]).status_code == 404
    jpeg = io.BytesIO()
    Image.new("RGB", (2400, 800), (31, 95, 191)).save(jpeg, "JPEG")
    r = _put_logo(client, team["owner"], jpeg.getvalue(), "image/jpeg")
    assert r.status_code == 200, r.text
    digest = r.json()["logo_digest"]
    got = client.get(f"{API}/organization/logo", headers=team["viewer"])
    assert got.status_code == 200 and got.headers["content-type"] == "image/png" and got.headers["etag"] == f'"{digest}"'
    with Image.open(io.BytesIO(got.content)) as im:
        assert (im.format, im.size) == ("PNG", (1200, 400))
    assert client.get(f"{API}/organization/logo", headers={**team["viewer"], "If-None-Match": f'"{digest}"'}).status_code == 304
    assert client.get(f"{API}/auth/me", headers=team["viewer"]).json()["organization"]["logo_digest"] == digest
    # refused: not an image, nothing sent, too large (by its declared length and by what arrives)
    for body, message in ((b"GIF89a not really", "not a PNG or JPEG"), (b"", "Send the image"), (bytes(2 * 1024 * 1024 + 1), "2 MB")):
        r = _put_logo(client, team["owner"], body)
        assert r.status_code == 422 and message in r.text, r.text
    assert client.get(f"{API}/organization", headers=team["owner"]).json()["logo_digest"] == digest  # the logo stays
    actions = [e["action"] for e in client.get(f"{API}/users/audit", headers=team["owner"]).json()]
    assert actions[0] == "organization.logo_set"
    r = client.delete(f"{API}/organization/logo", headers=team["owner"])
    assert r.status_code == 200 and r.json()["logo_digest"] is None
    assert client.get(f"{API}/organization/logo", headers=team["viewer"]).status_code == 404
    assert client.get(f"{API}/users/audit", headers=team["owner"]).json()[0]["action"] == "organization.logo_removed"
    assert client.delete(f"{API}/organization/logo", headers=team["owner"]).status_code == 200  # already gone: nothing to record
    assert client.get(f"{API}/users/audit", headers=team["owner"]).json()[1]["action"] == "organization.logo_set"


def test_every_report_carries_the_letterhead_and_only_its_own(client, team, project):
    assert client.patch(f"{API}/organization", headers=team["owner"], json={"address": "Rajkot 360005", "contact": "office@sahyadri.example"}).status_code == 200
    d = client.post(f"{API}/projects/{project['id']}/designs", headers=team["engineer"], json={"element_type": "beam", "name": "B1", "inputs": {}}).json()
    url = f"{API}/designs/{d['id']}"
    assert b"/Subtype /Image" not in client.get(f"{url}/report.pdf", headers=team["viewer"]).content
    assert _put_logo(client, team["owner"], _png()).status_code == 200
    for path in ("report.pdf", "revisions/0/report.pdf"):
        assert client.get(f"{url}/{path}", headers=team["viewer"]).content.count(b"/Subtype /Image") == 1, path
    for path in ("report.docx", "revisions/0/report.docx"):
        sec = Document(io.BytesIO(client.get(f"{url}/{path}", headers=team["viewer"]).content)).sections[0]
        assert len(sec.header.tables[0].columns) == 4 and sec.footer.paragraphs[0].text == "Rajkot 360005  |  office@sahyadri.example", path
    ws = openpyxl.load_workbook(io.BytesIO(client.get(f"{url}/bbs.xlsx", headers=team["viewer"]).content))["BBS"]
    assert [ws.cell(r, 9).value for r in (1, 2, 3)] == ["Sahyadri Consultants", "Rajkot 360005", "office@sahyadri.example"]
    # an estimate's documents too
    est = client.post(f"{API}/projects/{project['id']}/estimates", headers=team["engineer"], json={"title": "Foundations"}).json()
    assert client.get(f"{API}/estimates/{est['id']}/estimate.pdf", headers=team["viewer"]).content.count(b"/Subtype /Image") == 1
    ws = openpyxl.load_workbook(io.BytesIO(client.get(f"{API}/estimates/{est['id']}/estimate.xlsx", headers=team["viewer"]).content)).active
    assert [ws.cell(r, 7).value for r in (1, 2, 3)] == ["Sahyadri Consultants", "Rajkot 360005", "office@sahyadri.example"]
    # another organisation sees none of it, and its reports carry its own name alone
    other = register(client, email="owner@other.example", org="Other Org", name="Other Owner")
    assert client.get(f"{API}/organization/logo", headers=other).status_code == 404
    org = client.get(f"{API}/organization", headers=other).json()
    assert (org["name"], org["address"], org["logo_digest"]) == ("Other Org", "", None)
    p = client.post(f"{API}/projects", headers=other, json={"code": "OO-1", "name": "Other", "client": "Self", "state": "Gujarat",
                                                          "project_type": "building"}).json()
    od = client.post(f"{API}/projects/{p['id']}/designs", headers=other, json={"element_type": "beam", "name": "B1", "inputs": {}}).json()
    assert b"/Subtype /Image" not in client.get(f"{API}/designs/{od['id']}/report.pdf", headers=other).content
    sec = Document(io.BytesIO(client.get(f"{API}/designs/{od['id']}/report.docx", headers=other).content)).sections[0]
    assert sec.header.tables[0].cell(0, 0).text == "ORGANISATION\nOther Org" and len(sec.footer.paragraphs) == 1
