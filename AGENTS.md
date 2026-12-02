# Reqs-Asistant — guía para agentes

Lee únicamente los archivos estrictamente necesarios para la tarea actual y evita imprimir salidas largas en consola.

## Estructura
- `src/` (25 archivos)
- `tests/` (13 archivos)
- `sandbox/` (2 archivos)
- `.github/` (1 archivo)

## Comandos
- Pruebas: `pytest -q`
- Instalar: `pip install -e .`

## Reglas
- Pruebas y linters en modo silencioso (`-q`) y salida recortada (`| tail -n 40`).
- No leas carpetas generadas o de dependencias: `build/`, `venv/`.
- Documentación: README.md (sin carpeta docs).
