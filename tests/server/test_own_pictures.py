"""Your own pictures: made fit for the page, kept on this PC only, and nothing that is not a picture gets in."""

import io
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from ultron import modes
from ultron.server import own_pictures, ultron_brain


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(own_pictures, "get_config_dir", lambda: tmp_path)
    monkeypatch.setattr(modes, "get_config_dir", lambda: tmp_path)
    return tmp_path / "pictures"


@pytest.fixture()
def page(home):
    app = FastAPI()
    app.include_router(ultron_brain.ultron_router)
    return TestClient(app, base_url="http://127.0.0.1:8010")


def drawing(ground, form="PNG", mode="RGB", size=(300, 600), **more) -> bytes:
    im = Image.new(mode, size, ground)
    d = ImageDraw.Draw(im)
    d.ellipse([110, 30, 190, 120], fill="#e8b48c")
    d.ellipse([135, 60, 145, 70], fill="#ffffff")  # the white of an eye, on a white ground as well
    d.rectangle([90, 120, 210, 560], fill="#203080")
    out = io.BytesIO()
    im.save(out, form, **more)
    return out.getvalue()


def corner_and_eye(home: Path, mode: str) -> tuple[int, int]:
    im = Image.open(home / f"{mode}-figure.webp").convert("RGBA")
    k = im.height / 530
    return im.getpixel((2, 2))[3], im.getpixel((round((140 - 90) * k), round((65 - 30) * k)))[3]


@pytest.mark.parametrize("ground, form", [("#ffffff", "PNG"), ("#ffffff", "JPEG"), ("#00c040", "WEBP"), ("#101010", "PNG")])
def test_a_figure_is_freed_from_a_plain_background(home, ground, form):
    own_pictures.keep("pride", "figure", drawing(ground, form))
    corner, eye = corner_and_eye(home, "pride")
    assert corner < 20 and eye > 230
    assert {f.name for f in home.iterdir()} == {f"pride-{p}.webp" for p in ("figure", "eyes", "bust", "blade")}


def test_background_between_arm_and_body_goes_too(home):
    im = Image.open(io.BytesIO(drawing("#ffffff")))
    ImageDraw.Draw(im).arc([10, 200, 130, 400], 90, 270, fill="#e8b48c", width=16)  # an arm on the hip
    out = io.BytesIO()
    im.save(out, "PNG")
    own_pictures.keep("sloth", "figure", out.getvalue())
    got = Image.open(home / "sloth-figure.webp").convert("RGBA")
    k = got.height / 530
    assert got.getpixel((round((60 - 10) * k), round((300 - 30) * k)))[3] < 40


def test_the_panel_finds_the_head_beside_a_raised_weapon(home, monkeypatch):
    seen = []
    import ultron.ink

    monkeypatch.setattr(ultron.ink, "ink", lambda im, size: seen.append(im) or im.resize(size))
    im = Image.open(io.BytesIO(drawing((0, 0, 0, 0), mode="RGBA", size=(600, 600))))
    ImageDraw.Draw(im).line([(230, 150), (590, 40)], fill="#808080", width=14)
    out = io.BytesIO()
    im.save(out, "PNG")
    own_pictures.keep("envy", "figure", out.getvalue())
    eyes = seen[0]
    assert eyes.getpixel((eyes.width // 2, eyes.height // 2))[0] > 200  # skin, not steel


def test_a_transparent_picture_stays_as_it_is(home):
    own_pictures.keep("lust", "figure", drawing((0, 0, 0, 0), mode="RGBA"))
    assert corner_and_eye(home, "lust") == (0, 255)


def test_a_whole_scene_gets_soft_edges(home):
    scene = Image.effect_noise((400, 640), 90).convert("RGB")
    out = io.BytesIO()
    scene.save(out, "PNG")
    own_pictures.keep("envy", "figure", out.getvalue())
    im = Image.open(home / "envy-figure.webp")
    assert im.getpixel((1, im.height // 2))[3] < 60 and im.getpixel((im.width // 2, im.height // 2))[3] == 255


def test_nothing_but_the_picture_is_kept(home):
    exif = Image.Exif()
    exif[0x010E] = "taken at home"
    own_pictures.keep("greed", "mark", drawing("#ffffff", "JPEG", exif=exif))
    raw = (home / "greed-mark.webp").read_bytes()
    assert b"taken at home" not in raw and Image.open(io.BytesIO(raw)).size == (own_pictures.MARK, own_pictures.MARK)


@pytest.mark.parametrize("data, why", [(b"<svg onload=alert(1)>", "can't read"), (b"", "can't read"), (b"GIF89a" + b"\0" * 50, "can't read"), (b"\x89PNG\r\n\x1a\n" + b"\0" * 90, "can't read")])
def test_what_is_no_picture_is_refused(home, data, why):
    with pytest.raises(ValueError, match=why):
        own_pictures.keep("wrath", "figure", data)
    assert not home.exists()


def test_limits(home, monkeypatch):
    with pytest.raises(ValueError, match="too small"):
        own_pictures.keep("wrath", "mark", drawing("#ffffff", size=(40, 40)))
    with pytest.raises(ValueError, match="very wide"):
        wide = Image.new("RGBA", (900, 200))
        ImageDraw.Draw(wide).rectangle([20, 20, 880, 180], fill="red")
        out = io.BytesIO()
        wide.save(out, "PNG")
        own_pictures.keep("wrath", "figure", out.getvalue())
    monkeypatch.setattr(own_pictures, "MOST_DOTS", 1000)
    with pytest.raises(ValueError, match="too many dots"):
        own_pictures.keep("wrath", "mark", drawing("#ffffff"))


def test_the_page_can_choose_see_and_take_away(page, home):
    url = "/v1/ultron/pictures/pride/figure"
    said = page.post(url, content=drawing("#ffffff"), headers={"Content-Type": "image/png"})
    assert said.status_code == 200 and 0.1 < said.json()["pictures"]["pride"]["figure"]["aspect"] < 1
    for part in ("figure", "eyes", "bust", "blade"):
        got = page.get(f"/v1/ultron/pictures/pride/{part}")
        assert got.headers["content-type"] == "image/webp" and "private" in got.headers["cache-control"]
    assert page.delete(url).json()["pictures"] == {} and not list(home.iterdir())
    assert page.get(url).status_code == 404


def test_a_tap_shows_where_the_eyes_are(page, home):
    page.post("/v1/ultron/pictures/pride/figure", content=drawing("#ffffff"), headers={"Content-Type": "image/png"})
    before, was = (home / "pride-eyes.webp").read_bytes(), page.get("/v1/ultron/modes").json()["pictures"]["pride"]["figure"]["v"]
    said = page.post("/v1/ultron/picture-eyes/pride", json={"x": 0.5, "y": 0.6})
    assert said.json()["pictures"]["pride"]["figure"]["v"] > was and (home / "pride-eyes.webp").read_bytes() != before
    assert page.post("/v1/ultron/picture-eyes/pride", json={"x": 5, "y": 0.6}).status_code == 422
    assert page.post("/v1/ultron/picture-eyes/lust", json={"x": 0.5, "y": 0.6}).status_code == 404
    assert page.post("/v1/ultron/picture-eyes/pride", json={"x": 0.5, "y": 0.6}, headers={"Origin": "https://evil.example"}).status_code == 403


def test_only_this_page_and_only_known_places(page, home, monkeypatch):
    body, kind = drawing("#ffffff"), {"Content-Type": "image/png"}
    url = "/v1/ultron/pictures/pride/figure"
    assert page.post(url, content=body, headers={**kind, "Origin": "https://evil.example"}).status_code == 403
    assert page.get(url, headers={"Host": "evil.example"}).status_code == 403
    assert page.post(url, content=body, headers={"Content-Type": "text/plain"}).status_code == 415
    for bad in ("pride/eyes", "nobody/figure", "..%2f..%2fx/figure", "pride/..%2fcloud-keys"):
        assert page.post(f"/v1/ultron/pictures/{bad}", content=body, headers=kind).status_code in (404, 405)
        assert page.get(f"/v1/ultron/pictures/{bad}").status_code == 404
    monkeypatch.setattr(own_pictures, "MOST_BYTES", 500)
    assert page.post(url, content=body, headers=kind).status_code == 413
    assert not home.exists()


def test_no_other_website_may_show_them(page, home):
    page.post("/v1/ultron/pictures/pride/mark", content=drawing("#ffffff"), headers={"Content-Type": "image/png"})
    assert page.get("/v1/ultron/pictures/pride/mark").headers["cross-origin-resource-policy"] == "same-origin"


def test_a_removed_mode_takes_its_pictures_along(page, home):
    assert page.post("/v1/ultron/modes", json={"name": "own", "change": {"label": "Captain", "beast": "fox"}}).status_code == 200
    assert page.post("/v1/ultron/pictures/own/mark", content=drawing("#ffffff"), headers={"Content-Type": "image/png"}).status_code == 200
    page.post("/v1/ultron/modes", json={"name": "own", "reset": True})
    assert not list(home.iterdir())


def test_a_full_disk_is_said_in_words(page, home, monkeypatch):
    monkeypatch.setattr(own_pictures, "_save", lambda *a: (_ for _ in ()).throw(OSError(28, "no space")))
    said = page.post("/v1/ultron/pictures/pride/mark", content=drawing("#ffffff"), headers={"Content-Type": "image/png"})
    assert said.status_code == 507 and "disk" in said.json()["detail"]


def test_never_inside_the_project(monkeypatch):
    project = Path(own_pictures.__file__).resolve().parents[3]
    monkeypatch.setattr(own_pictures, "get_config_dir", lambda: project / "data")
    with pytest.raises(ValueError, match="could be published"):
        own_pictures.keep("wrath", "figure", drawing("#ffffff"))
    assert own_pictures.listed() == {} and not (project / "data" / "pictures").exists()
