"""ms-ia · Microservicio de inteligencia artificial de H2Optima.

Expone el modelo XGBoost entrenado mediante una API FastAPI.  No tiene base
de datos: recibe variables, responde la demanda estimada y nada más.
Documentación interactiva: http://localhost:8080/api/ia/docs
"""

import logging
import os
from datetime import date
from functools import lru_cache
from pathlib import Path

import jwt
from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from .predictor import DemandPredictor, ModelArtifactError, UnknownZoneError

logging.basicConfig(level=logging.INFO)

MODEL_DIR = Path(os.environ.get("MODEL_DIR", "/app/modelo"))
MODEL_FILE = os.environ.get("MODEL_FILE", "h2optima_xgboost_pipeline.joblib")
METADATA_FILE = os.environ.get("METADATA_FILE", "metadatos_modelo.json")
JWT_SECRET = os.environ.get("JWT_SECRET", "unsafe-development-jwt-secret")
JWT_ISSUER = "ms-usuarios"


@lru_cache(maxsize=1)
def get_predictor() -> DemandPredictor:
    """El modelo se carga una sola vez y se reutiliza en cada petición."""
    return DemandPredictor(MODEL_DIR / MODEL_FILE, MODEL_DIR / METADATA_FILE)


bearer = HTTPBearer(auto_error=False)


def require_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Falta el token Bearer.")
    try:
        return jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=["HS256"],
            issuer=JWT_ISSUER,
            options={"require": ["exp", "sub", "iss"]},
        )
    except jwt.PyJWTError as error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token inválido o expirado.") from error


class PredictionInput(BaseModel):
    """Variables que el modelo necesita para estimar la demanda de un día."""

    fecha: date
    zona: str = Field(min_length=1, max_length=120, examples=["Centro"])
    temperatura_c: float = Field(ge=-5, le=50)
    precipitacion_mm: float = Field(ge=0, le=500)
    humedad_pct: float = Field(ge=0, le=100)
    nivel_tanque_pct: float = Field(ge=0, le=100)
    horas_suministro: float = Field(ge=0, le=24)
    reportes_fuga: int = Field(ge=0, le=10000)
    reportes_sin_agua: int = Field(ge=0, le=10000)
    consumo_ayer_m3: float = Field(ge=0)
    consumo_hace_7_dias_m3: float = Field(ge=0)
    promedio_consumo_7_dias_m3: float = Field(ge=0)
    desviacion_consumo_7_dias_m3: float = Field(ge=0)


app = FastAPI(
    title="H2Optima · ms-ia",
    description="Predicción de demanda de agua potable por colonia (XGBoost).",
    version="2.0.0",
    docs_url="/api/ia/docs",
    openapi_url="/api/ia/openapi.json",
    redoc_url=None,
)
router = APIRouter(prefix="/api/ia")


@router.get("/health", tags=["Sistema"])
def health():
    return {"status": "ok", "service": "ms-ia"}


@router.get("/modelo", tags=["Modelo"])
def model_status(_claims: dict = Depends(require_token)):
    try:
        return get_predictor().status()
    except ModelArtifactError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


@router.post("/predecir", tags=["Modelo"])
def predict(payload: PredictionInput, _claims: dict = Depends(require_token)):
    try:
        return get_predictor().predict(payload.model_dump())
    except UnknownZoneError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(error)) from error
    except ModelArtifactError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


app.include_router(router)
