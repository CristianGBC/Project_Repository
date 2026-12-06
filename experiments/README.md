# Evaluación experimental de YachayRepo

Esta carpeta contiene los instrumentos reproducibles de la Fase 9.1. No ejecuta pruebas físicas al instalarse y no publica el dataset automáticamente. `json-interchange/` conserva el experimento histórico independiente.

## Preparación

Ejecuta desde la raíz del repositorio con Python 3.11 o posterior:

```bash
cp experiments/config/experiment.example.yaml experiments/config/experiment.local.yaml
export YACHAYREPO_EXPERIMENT_EMAIL='cuenta-autorizada@example.edu'
export YACHAYREPO_EXPERIMENT_PASSWORD='valor-privado'
python3 -m experiments.scripts.generate_dataset
python3 -m unittest discover -s experiments/tests -v
```

La configuración usa sintaxis JSON, que es un subconjunto válido de YAML. Los archivos locales de configuración, resultados, gráficos y dataset generado deben mantenerse fuera del control de versiones. Nunca escribas contraseñas o tokens en YAML o CSV.

## Instrumentos

- `retrieval_latency.py`: descarga completa autenticada, cronometraje monotónico e integridad.
- `failure_detection.py`: genera un plan por defecto; `--execute` requiere autorización explícita y bloquea `node-agro`.
- `replica_recovery.py`: muestrea réplicas registradas y accesibles en hosts distintos.
- `successful_request_rate.py`: calcula éxitos íntegros sobre solicitudes totales.
- `storage_overhead.py`: separa bytes originales, catálogo, verificación física y sistema de archivos.
- `replication_comparison.py`: resume dos ejecuciones independientes con el mismo dataset.

Ejemplo de latencia:

```bash
python3 -m experiments.scripts.retrieval_latency \
  --config experiments/config/experiment.local.yaml --experiment-id E1 \
  --document-id UUID --version-id UUID --version-number 1 --rf 3 \
  --size-bytes 1048576 --sha256 HEX --repetitions 30 \
  --output experiments/results/e1-retrieval.csv
```

Consulta [la guía completa](../docs/experimental-evaluation.md) antes de una prueba física.
