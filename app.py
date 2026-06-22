import logging
import math
import os
import warnings
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from flask import Flask, jsonify, render_template, request
from sklearn.exceptions import InconsistentVersionWarning


BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "pipeline_extra_trees_final.joblib"
MODEL_SKLEARN_VERSION = "1.7.1"

FEATURES = [
    {
        "name": "age",
        "label": "Edad",
        "type": "integer",
        "unit": "anos",
        "description": "Edad de la persona al iniciar el estudio.",
        "min": 36,
        "max": 85,
        "step": 1,
        "default": 65,
    },
    {
        "name": "sex",
        "label": "Sexo",
        "type": "choice",
        "unit": "codificacion original",
        "description": "Sexo registrado en el conjunto de datos.",
        "options": [("0", "Hombre"), ("1", "Mujer")],
        "default": "0",
    },
    {
        "name": "test_time",
        "label": "Tiempo de seguimiento",
        "type": "number",
        "unit": "dias",
        "description": "Dias transcurridos desde el ingreso al estudio; puede incluir mediciones basales negativas.",
        "min": -4.2625,
        "max": 215.49,
        "step": 0.0001,
        "default": 91.523,
    },
    {
        "name": "Jitter(%)",
        "label": "Jitter relativo",
        "type": "number",
        "unit": "% (valor original)",
        "description": "Variacion relativa de la frecuencia fundamental de la voz.",
        "min": 0.00083,
        "max": 0.09999,
        "step": 0.00001,
        "default": 0.0049,
    },
    {
        "name": "Jitter(Abs)",
        "label": "Jitter absoluto",
        "type": "number",
        "unit": "segundos",
        "description": "Variacion absoluta entre periodos consecutivos de la voz.",
        "min": 0.00000225,
        "max": 0.00044559,
        "step": 0.00000001,
        "default": 0.00003453,
    },
    {
        "name": "DFA",
        "label": "DFA",
        "type": "number",
        "unit": "adimensional",
        "description": "Exponente de fluctuacion sin tendencia de la senal de voz.",
        "min": 0.51404,
        "max": 0.8656,
        "step": 0.00001,
        "default": 0.6436,
    },
]

FEATURE_NAMES = [feature["name"] for feature in FEATURES]
DEFAULT_VALUES = {feature["name"]: feature["default"] for feature in FEATURES}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))

if not MODEL_PATH.is_file():
    raise FileNotFoundError(f"No se encontro el pipeline en {MODEL_PATH}")

with warnings.catch_warnings():
    warnings.simplefilter("ignore", InconsistentVersionWarning)
    model = joblib.load(MODEL_PATH)

# scikit-learn 1.9 incorporo un estado interno nuevo en SimpleImputer. El
# entorno de Render usa 1.7.1, pero este ajuste permite una ejecucion local en 1.9.
imputer = model.named_steps.get("imputer")
if (
    sklearn.__version__ != MODEL_SKLEARN_VERSION
    and imputer is not None
    and not hasattr(imputer, "_fill_dtype")
):
    imputer._fill_dtype = imputer._fit_dtype
    app.logger.warning(
        "Compatibilidad local activada: modelo sklearn %s, entorno sklearn %s.",
        MODEL_SKLEARN_VERSION,
        sklearn.__version__,
    )

app.logger.info("Pipeline de prediccion cargado desde %s", MODEL_PATH.name)


def validate_feature(feature, raw_value):
    """Validate one original, human-readable model input."""
    label = feature["label"]

    if raw_value is None or str(raw_value).strip() == "":
        raise ValueError(f"{label} es obligatorio.")

    raw_text = str(raw_value).strip()

    if feature["type"] == "choice":
        allowed = {value for value, _ in feature["options"]}
        if raw_text not in allowed:
            raise ValueError(f"Selecciona una opcion valida para {label.lower()}.")
        return int(raw_text)

    try:
        value = float(raw_text)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} debe ser un numero.") from exc

    if not math.isfinite(value):
        raise ValueError(f"{label} debe ser un numero finito.")

    if feature["type"] == "integer" and not value.is_integer():
        raise ValueError(f"{label} debe ser un numero entero.")

    if value < feature["min"] or value > feature["max"]:
        raise ValueError(
            f"{label} debe estar entre {feature['min']} y {feature['max']} {feature['unit']}."
        )

    return int(value) if feature["type"] == "integer" else value


def get_validated_values(source):
    values = {}
    errors = {}

    for feature in FEATURES:
        field_name = feature["name"]
        try:
            values[field_name] = validate_feature(feature, source.get(field_name))
        except ValueError as exc:
            errors[field_name] = str(exc)

    return values, errors


def predict_motor_updrs(values):
    input_frame = pd.DataFrame([values], columns=FEATURE_NAMES)
    prediction = float(model.predict(input_frame)[0])

    if not math.isfinite(prediction):
        raise ValueError("El modelo genero un resultado no finito.")

    return prediction


@app.route("/", methods=["GET", "POST"])
def home():
    prediction = None
    errors = {}
    general_error = None
    form_values = DEFAULT_VALUES.copy()
    status_code = 200

    if request.method == "POST":
        form_values.update(
            {feature["name"]: request.form.get(feature["name"], "") for feature in FEATURES}
        )
        values, errors = get_validated_values(request.form)

        if not errors:
            try:
                predicted_score = predict_motor_updrs(values)
                prediction = {
                    "raw": round(predicted_score, 4),
                    "formatted": f"{predicted_score:.2f}",
                }
                form_values.update(values)
            except Exception:
                app.logger.exception("No fue posible generar la prediccion")
                general_error = "No fue posible calcular la prediccion. Intenta nuevamente."
                status_code = 500

    return (
        render_template(
            "index.html",
            features=FEATURES,
            form_values=form_values,
            prediction=prediction,
            errors=errors,
            general_error=general_error,
        ),
        status_code,
    )


@app.post("/api/predict")
def api_predict():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"ok": False, "error": "Envia un objeto JSON valido."}), 400

    values, errors = get_validated_values(payload)
    if errors:
        return jsonify({"ok": False, "errors": errors}), 400

    try:
        predicted_score = predict_motor_updrs(values)
    except Exception:
        app.logger.exception("No fue posible generar la prediccion de la API")
        return jsonify({"ok": False, "error": "No fue posible calcular la prediccion."}), 500

    return jsonify(
        {
            "ok": True,
            "prediction": round(predicted_score, 4),
            "target": "motor_UPDRS",
            "unit": "puntos UPDRS motor",
        }
    )


@app.get("/health")
def health():
    return jsonify({"status": "ok", "model": "loaded"})


@app.errorhandler(413)
def payload_too_large(_error):
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "La solicitud es demasiado grande."}), 413
    return "La solicitud es demasiado grande.", 413


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
