"""Reconstruye el artefacto de inferencia para la plataforma local.

XGBoost recomienda su formato nativo para mover modelos entre plataformas. El
pipeline joblib se reconstruye con el dataset y los hiperparametros documentados
para que Django pueda cargarlo en Windows sin depender del pickle de Colab.
"""

import json
import platform
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.compose import ColumnTransformer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBRegressor

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = (
    PROJECT_ROOT / "data" / "processed" / "h2optima_jiquilpan_dataset_sintetico.csv"
)
ARTIFACT_DIR = PROJECT_ROOT / "ml" / "artifacts"
METADATA_PATH = ARTIFACT_DIR / "metadatos_modelo.json"
MODEL_PATH = ARTIFACT_DIR / "h2optima_xgboost_pipeline.joblib"
PREPROCESSOR_PATH = ARTIFACT_DIR / "h2optima_preprocessor.joblib"
BOOSTER_PATH = ARTIFACT_DIR / "h2optima_xgboost_booster.json"

REAL_ZONES = (
    "Centro", "18 de Marzo", "Arboledas", "Camelinas", "Candelillas",
    "El Fresno", "El Estadio", "Independencia", "La Selva", "Las Palmas",
)


def calculate_metrics(actual, predicted):
    return {
        "MAE_m3": round(float(mean_absolute_error(actual, predicted)), 3),
        "RMSE_m3": round(float(np.sqrt(mean_squared_error(actual, predicted))), 3),
        "MAPE_pct": round(
            float(
                np.mean(
                    np.abs(
                        (np.asarray(actual) - predicted)
                        / np.maximum(np.abs(np.asarray(actual)), 1)
                    )
                )
                * 100
            ),
            3,
        ),
        "R2": round(float(r2_score(actual, predicted)), 4),
    }


def main():
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"No se encontro el dataset: {DATASET_PATH}")
    if not METADATA_PATH.exists():
        raise FileNotFoundError(f"No se encontraron metadatos: {METADATA_PATH}")

    with METADATA_PATH.open(encoding="utf-8-sig") as file:
        metadata = json.load(file)

    data = pd.read_csv(DATASET_PATH, parse_dates=["fecha"])
    unknown_zones = sorted(set(data["zona"]) - set(REAL_ZONES))
    if unknown_zones:
        raise ValueError(f"El dataset contiene zonas fuera del catálogo real: {unknown_zones}")
    features = metadata["columnas_modelo"]
    target = metadata["objetivo"]
    test_start = pd.Timestamp(metadata["inicio_prueba_final"])
    development = data[data["fecha"] < test_start].copy()
    test = data[data["fecha"] >= test_start].copy()

    parameters = {
        key.removeprefix("modelo__"): value
        for key, value in metadata["mejores_parametros"].items()
    }
    parameters.update(
        objective="reg:squarederror",
        tree_method="hist",
        random_state=metadata.get("semilla", 42),
        n_jobs=-1,
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("zona", OneHotEncoder(handle_unknown="ignore"), ["zona"]),
        ],
        remainder="passthrough",
    )
    pipeline = Pipeline(
        [
            ("preparacion", preprocessor),
            ("modelo", XGBRegressor(**parameters)),
        ]
    )

    print(f"Entrenando con {len(development):,} registros...")
    pipeline.fit(development[features], development[target])
    predictions = pipeline.predict(test[features])
    local_metrics = calculate_metrics(test[target], predictions)

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    temporary_path = MODEL_PATH.with_suffix(".tmp.joblib")
    joblib.dump(pipeline, temporary_path)

    # Verificacion de lectura antes de sustituir el artefacto activo.
    reloaded = joblib.load(temporary_path)
    smoke_prediction = reloaded.predict(test[features].head(1))
    if not np.isfinite(smoke_prediction).all():
        raise RuntimeError("El artefacto reconstruido no produce valores finitos.")
    temporary_path.replace(MODEL_PATH)

    joblib.dump(pipeline.named_steps["preparacion"], PREPROCESSOR_PATH)
    pipeline.named_steps["modelo"].save_model(BOOSTER_PATH)

    metadata.setdefault("metricas_prueba_colab", metadata.get("metricas_prueba", {}))
    metadata["metricas_prueba"] = local_metrics
    metadata["artefacto_plataforma"] = platform.platform()
    metadata["versiones_reconstruccion_local"] = {
        "python": sys.version.split()[0],
        "pandas": pd.__version__,
        "scikit_learn": sklearn.__version__,
        "xgboost": xgboost.__version__,
        "joblib": joblib.__version__,
    }
    metadata["artefactos"] = {
        "pipeline_joblib": MODEL_PATH.name,
        "preprocesador_joblib": PREPROCESSOR_PATH.name,
        "booster_nativo_xgboost": BOOSTER_PATH.name,
    }
    metadata["zonas_modelo"] = list(REAL_ZONES)
    metadata["catalogo_zonas_fuente"] = (
        "Inventario de bienes inmuebles del Ayuntamiento de Jiquilpan"
    )
    with METADATA_PATH.open("w", encoding="utf-8") as file:
        json.dump(metadata, file, ensure_ascii=False, indent=2)

    print("Artefactos reconstruidos correctamente.")
    print(json.dumps(local_metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
