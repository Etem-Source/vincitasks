"""Tests de non-régression des failles corrigées au Jour 3."""
import runpy
from pathlib import Path

from flask import Flask

from app.config import Config

WSGI = Path(__file__).resolve().parent.parent / "wsgi.py"


def test_recherche_injection_sql(client):
    client.post("/tasks", json={"title": "Tâche confidentielle"})
    resp = client.get("/tasks/search", query_string={"q": "' OR '1'='1"})
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_import_yaml_dangereux_refuse(client):
    document = '!!python/object/apply:os.system ["exit 0"]'
    resp = client.post("/tasks/import", data=document)
    assert resp.status_code == 400


def test_import_yaml_valide(client):
    resp = client.post("/tasks/import", data="- Relire la PR\n- Corriger la CI\n")
    assert resp.status_code == 201
    assert resp.get_json()["imported"] == 2


def test_serveur_de_developpement(monkeypatch, tmp_path):
    options = {}
    monkeypatch.setattr(Config, "DATABASE", str(tmp_path / "dev.db"))
    monkeypatch.setattr(Flask, "run", lambda self, **kwargs: options.update(kwargs))
    runpy.run_path(str(WSGI), run_name="__main__")
    assert not options.get("debug")
    assert options.get("host", "127.0.0.1") == "127.0.0.1"
