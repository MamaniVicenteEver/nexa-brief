# Pruebas visuales de NodeVisual

Estos guiones construyen datos sintéticos e interceptan las respuestas de una vista temporal del reproductor. No modifican las demos, no crean producciones y no graban ni publican videos. Ejecutar desde `nexa-brief-server`, con la API local disponible y el navegador de Playwright instalado. Por defecto usan `http://127.0.0.1:8002`; `NODEVISUAL_QA_BASE` permite seleccionar otra API de prueba. Escribe resultados en un directorio temporal dedicado, configurable con `NODEVISUAL_QA_OUTPUT`.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/visual/nodevisual/qa_stencil.py
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/visual/nodevisual/qa_frontline.py
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/visual/nodevisual/qa_covers.py
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/visual/nodevisual/qa_relationships.py
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/visual/nodevisual/qa_variants.py
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/visual/nodevisual/qa_lyrics_improved.py
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/visual/nodevisual/prepare_video_pilot.py
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/visual/nodevisual/qa_video_pilot.py
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tests/visual/nodevisual/qa_demo_ab.py
```

El piloto usa medios generados solo para la prueba y un directorio identificado por un marcador; no sustituye la prueba pendiente de carga de un archivo propio desde la interfaz ni una grabación final. La comparación A/B usa la revisión `e20b08ea` como referencia de los archivos del motor Sovereign. `qa_frontline.py` verifica los filtros y las transiciones entre planos de archivo; otros tipos de plano requieren sus propias pruebas.
