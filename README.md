# Estimador motor UPDRS

Aplicacion Flask para estimar la variable continua `motor_UPDRS` del conjunto
Parkinson's Telemonitoring. Usa el pipeline final generado por
`Proyecto Mes 2.ipynb`: seleccion de seis caracteristicas, imputacion por
mediana y `ExtraTreesRegressor` con 500 arboles.

## Variables del formulario

| Variable | Significado | Rango aceptado |
|---|---|---:|
| `age` | Edad en anos | 36 a 85 |
| `sex` | 0 = hombre, 1 = mujer | 0 o 1 |
| `test_time` | Dias desde el ingreso al estudio | -4.2625 a 215.49 |
| `Jitter(%)` | Variacion relativa de frecuencia de voz | 0.00083 a 0.09999 |
| `Jitter(Abs)` | Variacion absoluta en segundos | 0.00000225 a 0.00044559 |
| `DFA` | Exponente de fluctuacion sin tendencia | 0.51404 a 0.8656 |

Los limites corresponden a los valores observados en el dataset usado para
entrenar. La salida se presenta en puntos UPDRS motor. Es un proyecto academico
y no una herramienta diagnostica.

## Estructura

```text
Parkinsons_UPDRS_Web/
|-- app.py
|-- pipeline_extra_trees_final.joblib
|-- requirements.txt
|-- Procfile
|-- runtime.txt
|-- render.yaml
|-- templates/
|   `-- index.html
`-- static/
    `-- css/
        `-- styles.css
```

## Ejecutar localmente

La forma recomendada en Windows es ejecutar el lanzador incluido. Este crea
`.venv`, instala las versiones correctas y abre la aplicacion con Python 3.10:

```powershell
.\run_local.ps1
```

El proyecto no debe iniciarse con Python 3.14 porque el pipeline fue guardado
con Python 3.10.11 y `scikit-learn 1.7.1`. La configuracion manual equivalente
es:

```powershell
py -3.10 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Abrir `http://127.0.0.1:5000/`. La comprobacion de disponibilidad esta en
`GET /health`.

## API

`POST /api/predict` recibe JSON con las seis variables originales:

```json
{
  "age": 72,
  "sex": 0,
  "test_time": 5.6431,
  "Jitter(%)": 0.00662,
  "Jitter(Abs)": 0.0000338,
  "DFA": 0.54842
}
```

Ejemplo de respuesta:

```json
{
  "ok": true,
  "prediction": 28.199,
  "target": "motor_UPDRS",
  "unit": "puntos UPDRS motor"
}
```

## Publicar en Render

1. Subir el contenido de esta carpeta a un repositorio de GitHub.
2. En Render, crear un **Web Service** conectado al repositorio, o usar el
   archivo `render.yaml` como Blueprint.
3. Usar `python -m pip install -r requirements.txt` como comando de construccion.
4. Usar `gunicorn --workers 1 --threads 2 --timeout 120 app:app` como comando
   de inicio.
5. Configurar `/health` como ruta de comprobacion si no se usa el Blueprint.
6. Verificar la pagina, una prediccion valida, los mensajes de error y la API.

Se utiliza un solo worker para evitar duplicar en memoria el pipeline de 500
arboles. El proceso completo consume aproximadamente 341 MB y cabe en los
512 MB del servicio gratuito. El pipeline fue serializado con `joblib 1.5.0`
y `scikit-learn 1.7.1`; las versiones de `requirements.txt` deben conservarse.
La version de Python queda fijada tanto mediante `PYTHON_VERSION` en el
Blueprint como mediante `.python-version` para un Web Service creado
manualmente.

## Resultados que respaldan el despliegue

- R2 medio en validacion cruzada de siete particiones: `0.9899`.
- MAE medio: `0.3215` puntos.
- R2 en la evaluacion final 80/20: `0.9887`.
- MAE en la evaluacion final: `0.3435` puntos.
