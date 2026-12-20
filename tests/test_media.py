import asyncio

import pytest

from whatsapp._media_utils import safe_extension
from whatsapp.errors import Handler

from _helpers_net import FakeResp, install_fake, make_async, make_client, patch_request, resp

GOOD = "https://lookaside.fbsbx.com/whatsapp_business/attachments/?mid=1"


@pytest.mark.parametrize(
    "mime,exp",
    [
        ("audio/ogg; codecs=opus", "ogg"),
        ("image/jpeg", "jpeg"),
        ("IMAGE/PNG", "png"),
        ("application/pdf", "pdf"),
    ],
)
def test_safe_extension_good(mime, exp):
    assert safe_extension(mime) == exp


@pytest.mark.parametrize("mime", ["../../etc/passwd", "image", "", None, "a/../../b", "image/..", "x/y/z", "a/b\\c", "image/jp eg"])
def test_safe_extension_hostile(mime):
    ext = safe_extension(mime)
    assert ext and "/" not in ext and ".." not in ext and "\\" not in ext and " " not in ext


@pytest.mark.parametrize("url", ["http://lookaside.fbsbx.com/a", "https://evil.io/a", "https://facebook.com.evil.io/a"])
def test_download_untrusted_sync_no_request(monkeypatch, url):
    calls = patch_request(monkeypatch, resp(200, {}, content=b"x"))
    with pytest.raises(ValueError):
        make_client().download_media(url, "image/jpeg")
    assert calls == []


@pytest.mark.parametrize("url", ["http://lookaside.fbsbx.com/a", "https://evil.io/a"])
def test_download_untrusted_async_no_request(monkeypatch, url):
    fs = install_fake(monkeypatch, FakeResp(200, data=b"x"))
    with pytest.raises(ValueError):
        asyncio.run(make_async().download_media(url, "image/jpeg"))
    assert fs.calls == [] and fs.instances == []


def test_download_sync_saves_file_with_auth(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    calls = patch_request(monkeypatch, resp(200, {}, content=b"DATA"))
    p = make_client().download_media(GOOD, "audio/ogg; codecs=opus", "out")
    assert p == "out.ogg"
    assert (tmp_path / "out.ogg").read_bytes() == b"DATA"
    assert calls[0][2]["headers"]["Authorization"] == "Bearer t"


def test_download_sync_hostile_mime_stays_in_dir(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    patch_request(monkeypatch, resp(200, {}, content=b"D"))
    p = make_client().download_media(GOOD, "../../etc/passwd", "o")
    assert "/" not in p and (tmp_path / p).exists()


def test_download_sync_error(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    patch_request(monkeypatch, resp(404, {"error": {"code": 100, "message": "m"}}))
    with pytest.raises(Exception):
        make_client().download_media(GOOD, "image/png")
    assert not list(tmp_path.iterdir())


def test_download_async_saves_file(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    fs = install_fake(monkeypatch, FakeResp(200, data=b"ADATA"))
    p = asyncio.run(make_async().download_media(GOOD, "image/jpeg", "a"))
    assert p == "a.jpeg" and (tmp_path / "a.jpeg").read_bytes() == b"ADATA"
    assert fs.calls[0][2]["headers"]["Authorization"] == "Bearer t"


def test_download_async_error(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    install_fake(monkeypatch, FakeResp(404, {"error": {"code": 100, "message": "m"}}))
    with pytest.raises(Exception):
        asyncio.run(make_async().download_media(GOOD, "image/png"))


def test_upload_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        make_client().upload_media(str(tmp_path / "nope.png"))
    with pytest.raises(FileNotFoundError):
        asyncio.run(make_async().upload_media(str(tmp_path / "nope.png")))


def test_upload_sync_png(monkeypatch, tmp_path):
    f = tmp_path / "a.png"
    f.write_bytes(b"png")
    calls = patch_request(monkeypatch, resp(200, {"id": "M1"}))
    assert make_client().upload_media(str(f)) == {"id": "M1"}
    m, url, kw = calls[0]
    assert m == "POST" and url.endswith("/123/media")
    name, fh, mime = kw["files"]["file"]
    assert mime == "image/png" and name == "a.png" and fh.closed
    assert kw["data"]["type"] == "image/png"
    assert "Content-Type" not in kw["headers"]
    assert kw["headers"]["Authorization"] == "Bearer t"


def test_upload_sync_unknown_ext(monkeypatch, tmp_path):
    f = tmp_path / "a.zzqq9"
    f.write_bytes(b"x")
    calls = patch_request(monkeypatch, resp(200, {"id": "M"}))
    make_client().upload_media(str(f))
    assert calls[0][2]["files"]["file"][2] == "application/octet-stream"


def test_upload_sync_error(monkeypatch, tmp_path):
    f = tmp_path / "a.png"
    f.write_bytes(b"x")
    patch_request(monkeypatch, resp(400, {"error": {"code": 100, "message": "m"}}))
    with pytest.raises(Exception):
        make_client().upload_media(str(f))


def test_upload_async(monkeypatch, tmp_path):
    f = tmp_path / "a.zzqq9"
    f.write_bytes(b"x")
    fs = install_fake(monkeypatch, FakeResp(200, {"id": "M2"}))
    assert asyncio.run(make_async().upload_media(str(f))) == {"id": "M2"}
    m, url, kw = fs.calls[0]
    assert m == "POST" and url.endswith("/123/media") and "Content-Type" not in kw["headers"]


def test_upload_async_error(monkeypatch, tmp_path):
    f = tmp_path / "a.png"
    f.write_bytes(b"x")
    install_fake(monkeypatch, FakeResp(400, {"error": {"code": 100, "message": "m"}}))
    with pytest.raises(Exception):
        asyncio.run(make_async().upload_media(str(f)))


def test_delete_and_query_sync(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {"success": True}))
    assert make_client().delete_media("9") == {"success": True}
    assert calls[0][0] == "DELETE" and calls[0][1].endswith("/v27.0/9")
    calls = patch_request(monkeypatch, resp(200, {"url": "U"}))
    assert make_client().query_media_url("9") == "U"
    assert calls[0][0] == "GET"


def test_delete_and_query_sync_errors(monkeypatch):
    patch_request(monkeypatch, resp(400, {"error": {"code": 100, "message": "m"}}))
    with pytest.raises(Exception):
        make_client().delete_media("9")
    with pytest.raises(Exception):
        make_client().query_media_url("9")


def test_delete_and_query_async(monkeypatch):
    fs = install_fake(monkeypatch, FakeResp(200, {"success": True}))
    assert asyncio.run(make_async().delete_media("9")) == {"success": True}
    assert fs.calls[0][0] == "DELETE"
    fs = install_fake(monkeypatch, FakeResp(200, {"url": "U"}))
    assert asyncio.run(make_async().query_media_url("9")) == "U"
    install_fake(monkeypatch, FakeResp(400, {"error": {"code": 100, "message": "m"}}))
    with pytest.raises(Exception):
        asyncio.run(make_async().delete_media("9"))
    with pytest.raises(Exception):
        asyncio.run(make_async().query_media_url("9"))
