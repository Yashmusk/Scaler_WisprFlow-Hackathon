import sqlite3

import httpx

from app import backup, config


def test_save_then_restore_roundtrip(tmp_path, monkeypatch):
    store = {}
    monkeypatch.setattr(config, "SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setattr(config, "SUPABASE_SERVICE_KEY", "k")
    db_file = tmp_path / "a.db"
    monkeypatch.setattr(config, "DB_PATH", str(db_file))
    c = sqlite3.connect(db_file); c.execute("create table t(x)"); c.execute("insert into t values ('chintu')"); c.commit(); c.close()
    monkeypatch.setattr(httpx, "post", lambda url, **kw: store.update(data=kw["content"]) or httpx.Response(200))
    monkeypatch.setattr(httpx, "get", lambda url, **kw: httpx.Response(200, content=store["data"]))
    assert backup.save() is True
    db_file.unlink()                       # a redeploy wipes the disk
    assert backup.restore() is True
    assert sqlite3.connect(db_file).execute("select x from t").fetchone()[0] == "chintu"


def test_disabled_without_keys(monkeypatch):
    monkeypatch.setattr(config, "SUPABASE_URL", "")
    assert backup.enabled() is False and backup.save() is False and backup.restore() is False
