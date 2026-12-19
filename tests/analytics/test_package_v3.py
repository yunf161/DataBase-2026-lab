"""用微型示例验证打包边界，无需 SQL Server 或仓库写权限。"""

import zipfile

import pytest

from tools import package_v3 as pkg


def test_roundtrip_and_no_overwrite(monkeypatch, tmp_path):
    data = {"README.md": b"demo", "test/说明.md": b"test"}
    monkeypatch.setattr(pkg, "REQUIRED", {"README.md"})
    monkeypatch.setattr(pkg, "indexed_files", data.items)
    path = tmp_path / "demo.zip"
    pkg.build(path)
    assert set(pkg.verify(path)) == set(data)
    original = path.read_bytes()
    pkg.build(path)
    data["README.md"] = b"revision"
    with pytest.raises(FileExistsError):
        pkg.build(path)
    assert path.read_bytes() == original
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr(pkg.PREFIX + "unexpected.txt", "example")
    with pytest.raises(ValueError, match="清单"):
        pkg.verify(path)


def test_reject_unsafe_metadata_and_credentials():
    for unsafe in ("../outside", "x/../outside", "x\\file", "D:/x", "CON", "/absolute"):
        with pytest.raises(ValueError):
            pkg.allowed(unsafe)
    for excluded in (
        "instance/settings.json",
        ".env",
        "x/.venv/python.exe",
        "output/archive.zip",
        "x/__pycache__/a.pyc",
        "x/nl2sql-key.txt",
        "x/token.key",
        "~$a.docx",
    ):
        assert not pkg.allowed(excluded)
    with pytest.raises(ValueError, match="凭据"):
        pkg.checksum("test.txt", b"sk-" + b"x" * 32)
