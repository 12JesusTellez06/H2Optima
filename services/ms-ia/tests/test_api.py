"""Pruebas de la API FastAPI (requieren fastapi y httpx instalados)."""

import time

import jwt
import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402

from .test_predictor import predictor_with  # noqa: E402


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "get_predictor", lambda: predictor_with(1250))
    return TestClient(main.app)


def token():
    now = int(time.time())
    claims = {"sub": "5", "role": "trabajador", "iss": "ms-usuarios", "iat": now, "exp": now + 60}
    return jwt.encode(claims, main.JWT_SECRET, algorithm="HS256")


PAYLOAD = {
    "fecha": "2026-12-10",
    "zona": "Centro",
    "temperatura_c": 18,
    "precipitacion_mm": 0,
    "humedad_pct": 50,
    "nivel_tanque_pct": 70,
    "horas_suministro": 10,
    "reportes_fuga": 0,
    "reportes_sin_agua": 0,
    "consumo_ayer_m3": 1200,
    "consumo_hace_7_dias_m3": 1190,
    "promedio_consumo_7_dias_m3": 1180,
    "desviacion_consumo_7_dias_m3": 25,
}


def test_health_is_public(client):
    assert client.get("/api/ia/health").json()["status"] == "ok"


def test_prediction_requires_token(client):
    assert client.post("/api/ia/predecir", json=PAYLOAD).status_code == 401


def test_predicts_with_valid_token(client):
    response = client.post(
        "/api/ia/predecir", json=PAYLOAD, headers={"Authorization": f"Bearer {token()}"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["demanda_predicha_m3"] == 1250


def test_validates_ranges(client):
    response = client.post(
        "/api/ia/predecir",
        json={**PAYLOAD, "humedad_pct": 150},
        headers={"Authorization": f"Bearer {token()}"},
    )
    assert response.status_code == 422
