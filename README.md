# Reqs-Asistant

Entorno de AI local (Gemma 4 servido por [Ollama](https://ollama.com)) para elicitación de requisitos DO-178C, generación de pruebas Gherkin / Robot Framework y trazabilidad.

## Requisitos

- Linux (`run.sh` apunta a Debian y Arch Linux)
- Python 3.11 o superior, con soporte de `venv`
- Ollama, ejecutándose localmente o reachable sobre red
- El modelo, descargado una vez: `ollama pull gemma4:12b`

## Inicio rápido

```bash
ollama serve          # en otra terminal, si Ollama no está ya corriendo
./run.sh setup        # crea venv/, instala las dependencias y comprueba el sistema
./run.sh              # inicia la interfaz web en http://127.0.0.1:8000
```

### Instalación completa en Debian 11

`install_debian11.sh` instala todo: paquetes del sistema (incluido `poppler-utils`), compila Python 3.12 junto al 3.9 del sistema sin reemplazarlo, crea `venv/` con las dependencias, instala Ollama como servicio systemd, descarga el modelo y la guía pública de FAA/NASA en `standards/publicos/`.

```bash
./install_debian11.sh                     # descargas SIN verificar SSL (por defecto)
INSECURE=0 ./install_debian11.sh          # verificando SSL
CA_CERT=/ruta/ca-empresa.crt INSECURE=0 ./install_debian11.sh   # lo recomendable tras un proxy con inspección SSL
SKIP_MODEL=1 ./install_debian11.sh        # sin descargar el modelo
```

Con `INSECURE=1`, curl usa `-k`, apt desactiva la verificación HTTPS y `venv/pip.conf` marca PyPI como `trusted-host`. Ollama no permite desactivar la verificación: si `ollama pull` falla por el certificado, el script confía en la cadena que presenta `registry.ollama.ai` solo para el servicio de Ollama (`/etc/ollama/ca-bundle.pem`). Úsalo solo en redes de confianza: sin verificación nadie garantiza que lo descargado no se haya alterado.

## Comandos de `run.sh`

| Comando | Qué hace |
|---|---|
| `./run.sh` o `./run.sh web` | Instala si hace falta y arranca la interfaz web |
| `./run.sh setup` | Crea `venv/`, (re)instala las dependencias y comprueba el sistema |
| `./run.sh check` | Comprueba Python, `venv/`, dependencias, `.env`, Ollama y el modelo; no instala nada |
| `./run.sh test` | Instala si hace falta y ejecuta `pytest -q` |
| `./run.sh --ids HLR-001` | Genera las pruebas de requisitos guardados desde línea de comandos |
| `./run.sh help` | Muestra la ayuda |

Pon `PYTHON` para elegir el intérprete usado para crear `venv/`, p. ej. `PYTHON=python3.12 ./run.sh setup`.

## Estructura del proyecto

| Ámbito | Subdirectorio | Contenido |
|---|---|---|
| **Núcleo** | `src/reqs_asistant/core/` | Elicitación, validación (comprobaciones automáticas + IA), revisión de cumplimiento, Gherkin, Robot, KPIs, sandbox y asistente DO-178C |
| **Norma** | `src/reqs_asistant/knowledge/do178c.md` | Resumen propio de DO-178C (estructura, objetivos del Anexo A, glosario) |
| **Persistencia** | `src/reqs_asistant/persistence/` | SQLite: requisitos, trazabilidad, historial de validaciones |
| **Chat** | `src/reqs_asistant/chat/templates/` | Interfaz web |
| **Pruebas** | `tests/` | Pruebas unitarias e integración |
| **Documentos locales** | `standards/` (ignorado por git) | Tu copia licenciada de la norma y guía pública de FAA/NASA |

### Navegación en la interfaz web

El sidebar da acceso a:

- **Chat**: Interactúa con el asistente, describe necesidades y genera requisitos.
- **Validar requisito**: Evalúa un requisito contra los criterios DO-178C (no se guarda), con su requisito padre opcional y marca de derivado.
- **Compliance**: Revisa todos los requisitos guardados y genera `compliance_report.md`/`.csv`; muestra los huecos de verificación frente a las tablas A-6/A-7.
- **KPIs**: Muestra métricas de trazabilidad desde la base de datos local o Enterprise Architect.
- **DO-178C**: Preguntas sobre el estándar; consulta local con contextos relevantes.
- **Archivos**: Visualiza los archivos generados en el sandbox (requisitos, features, suites Robot).

El botón ☰ oculta/muestra la barra lateral.

1. Arranca la interfaz web y describe una necesidad en el chat. Los requisitos se guardan.
2. Pide las pruebas en el chat, o ejecuta `./run.sh --ids HLR-001`.
3. Implementa los paso keywords en los `.resource` generados.
4. Ejecuta las suites generadas desde el chat:

```bash
venv/bin/robot --outputdir output/results sandbox/robot
```

## Variables de entorno opcionales

Variables de entorno opcionales. `run.sh` también las carga desde un archivo `.env` en el directorio raíz del proyecto.

| Variable | Predeterminado | Significado |
|---|---|---|
| `REQS_AI_MODEL` | `gemma4:12b` | Modelo de Ollama |
| `REQS_AI_URL` | `http://localhost:11434` | Dirección de Ollama |
| `REQS_AI_TIMEOUT` | `300` | Tiempo máximo de cada llamada al AI, en segundos |
| `REQS_AI_NUM_CTX` | `16384` | Ventana de contexto que se pide a Ollama (entrada + respuesta). Ollama usa 4096 si no se indica |
| `REQS_AI_THINK` | `0` | `1` activa el razonamiento de los modelos que lo tienen (gemma4, qwen3...); consume ventana |
| `REQS_DB_PATH` | `reqs.db` | Base de datos SQLite de requisitos y trazabilidad |
| `REQS_OUTPUT_DIR` | `output` | Carpeta de salida del comando CLI |
| `REQS_EA_PATH` | (vacío) | Repositorio Enterprise Architect (`.qea` / `.qeax`) usado por los KPIs |
| `REQS_STANDARD_PATH` | `standards` | Fichero o carpeta con documentos de consulta (.txt, .md, .pdf), opcional |

## Generación de pruebas Robot Framework

Los requisitos se guardan en `sandbox/requirements.md`. Las pruebas se generan solo cuando lo solicitas. El modelo local lee cada mensaje de la conversación para detectar la intención (español, inglés o mixto), lo que añade una llamada al AI por mensaje. Si la respuesta no es válida, aparece un error y no se guarda nada.

Ejemplos del comportamiento esperado:

| Mensaje en el chat | Resultado |
|---|---|
| `Pilots need a low altitude warning.` | Solo requisitos nuevos |
| `Pilots need a low altitude warning. Generate the tests.` | Requisitos nuevos y sus pruebas |
| `Genera las pruebas robot para HLR-001` | Pruebas de ese requisito existente |
| `Hazme la prueba del requisito HLR-010 sobre autopilot system` | Pruebas del requisito HLR-010; el texto después del ID no es una nueva necesidad |
| `Genera las pruebas` | Pruebas de cada requisito guardado |

Por cada requisito obtienes `sandbox/<REQ>.feature` (Given/When/Then),
`sandbox/robot/<REQ>.robot`, `sandbox/robot/<REQ>.resource` (step stubs) y, cuando el contexto
justifica, `sandbox/robot/<REQ>.libs.md` con bibliotecas propuestas. Un archivo `.feature` existente
se reutiliza; bórralo para generar sus escenarios de nuevo.

Los escenarios son cortos (a lo sumo un `And`). Números y textos citados repetidos en los pasos
se convierten en `*** Variables ***` de la suite `.robot`, y nuevos step stubs reciben esos argumentos.
Las keywords ya escritas con un valor literal en el `.resource` se mantienen, y sus pasos siguen
literales.

Desde línea de comandos: `./run.sh --ids HLR-001`, o `reqs-asistant --ids HLR-001` con `venv/`
activada (salida en `output/features/`). Los requisitos deben ya estar guardados.

## KPIs

Abre **KPIs** en el sidebar y elige la fuente de datos.

| Fuente | Indicadores |
|---|---|
| Base de datos local (`REQS_DB_PATH`) | Número de requisitos (HLR, LLR), HLRs refinados por LLRs, con pruebas y con pruebas aprobadas, requisitos con criterios de aceptación; desglose por estado de trazabilidad, prioridad y método de verificación |
| Enterprise Architect (`REQS_EA_PATH`) | Número de requisitos, con descripción, con relaciones y `Approved`; desglose por estado y estereotipo |

Las pruebas aprobadas solo se cuentan desde los resultados registrados en la base de datos local; ejecutar `robot` a mano no los registra.

El repositorio de Enterprise Architect se abre solo de lectura. Se admiten solo repositorios basados en archivos SQLite (`.qea`, `.qeax`) y no `.eap` / `.eapx` ni servidores de base de datos. Por ejemplo, en `.env`:

```bash
REQS_EA_PATH=/path/to/model.qea
```

## Validación de requisitos

En la interfaz web, abre **Validar requisito**, pega un requisito, elige HLR o LLR y pulsa **Validar**. Nada se guarda. El informe se escribe en español y da, por cada criterio, su referencia DO-178C, por qué tiene su estado y cómo mejorarlo, más una redacción propuesta donde faltan datos como `<TBD: ...>`.

| Estado | Significado |
|---|---|
| `CUMPLE` | El criterio está satisfecho |
| `MEJORABLE` | Está parcialmente satisfecho |
| `FALTA` | Información ausente o el criterio se viola |
| `NO_APLICA` | No concierne a este requisito |
| `NO_EVALUABLE` | No puede ser juzgado desde el texto, o el modelo no lo evaluó |

Los criterios cubren los objetivos de revisión del §6.3.1 (HLR) y §6.3.2 (LLR), y robustez (§6.4.2.2). Atomicidad, redacción obligatoria y ausencia de detalles de implementación se listan bajo cumplimiento de estándares: compáralos contra tus Software Requirements Standards. La lista es un resumen, no el texto del estándar, y el resultado es indicativo: no reemplaza la revisión formal.

## Preguntas sobre DO-178C

Abre la sección **DO-178C** en el sidebar y haz una pregunta. Funciona offline: el modelo recibe las secciones relacionadas de un resumen escrito para este proyecto ([do178c.md](src/reqs_asistant/knowledge/do178c.md)) y la respuesta lista el contexto utilizado. Nada se guarda. Las respuestas son indicativas.

El estándar (RTCA DO-178C / EUROCAE ED-12C) tiene copyright y no está incluido. No uses copias no autorizadas. Si tienes una copia licenciada y sus términos lo permiten, conviértela a texto:

```bash
mkdir -p standards
pdftotext -layout /path/to/DO-178C.pdf standards/do-178c.txt
```

`REQS_STANDARD_PATH` puede apuntar a un fichero o a una carpeta (por defecto `standards/`): se indexan todos sus `.txt`, `.md` y `.pdf` (los PDF se convierten con `pdftotext` si está instalado) y cada fragmento cita su fichero. Guía pública útil, de libre descarga:

```bash
mkdir -p standards/publicos && cd standards/publicos
curl -LO https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_20-115D.pdf
curl -LO https://www.faa.gov/documentLibrary/media/Order/FAA_Order_8110.49A.pdf
curl -LO https://www.faa.gov/sites/faa.gov/files/aircraft/air_cert/design_approvals/air_software/AR-08-32.pdf
curl -LO https://shemesh.larc.nasa.gov/fm/papers/Hayhurst-2001-tm210876-MCDC.pdf
for f in *.pdf; do pdftotext -layout "$f"; done
```

Los fragmentos que coinciden con la pregunta se añaden luego al contexto. La búsqueda es por palabras, así que para una copia en inglés usa los términos del estándar o números de sección. `standards/` es ignorado por git. Si `REQS_AI_URL` apunta a otra máquina, esos fragmentos se envían a ella.

### Validación trazada a la norma

**Validate requirement** usa el mismo contexto: el modelo recibe las secciones de revisión de requisitos (§5.1, §6.3.1/§6.3.2, §6.4.2.2, tablas A-3, A-4 y A-6) y los fragmentos de tu copia local. Cada criterio se traza de forma fija a su cláusula y objetivo del Anexo A (por ejemplo `DO-178C §6.3.1.d · Tabla A-3 obj. 4`), el modelo justifica el estado en *evidence* citando el fragmento, y el veredicto global (`CUMPLE`, `CUMPLE_CON_OBSERVACIONES`, `CUMPLE_PARCIALMENTE_EVALUADO`, `NO_CUMPLE`) se calcula a partir de los hallazgos, no lo decide el modelo.

### Comprobaciones automáticas

Antes de llamar al modelo se buscan defectos de redacción sin IA: falta de "shall" (o uso de should/may/will), varios "shall", términos vagos, cláusulas de escape ("if possible", "cuando proceda"), TBD/TBC, límites sin unidad y requisitos derivados sin justificación. Cada comprobación sube el estado del criterio afectado; el modelo nunca puede bajarlo.

### Revisión de todo el repositorio

```bash
./run.sh --validate                      # todos los requisitos
./run.sh --validate --ids HLR-001 LLR-002 --report out/informe.md
```

Cada requisito se valida con su padre como contexto, se guarda en el historial (`/api/validations/<id>`) y se escribe un informe Markdown y un CSV (una fila por requisito y criterio). El código de salida es 1 si algún requisito queda `NO_CUMPLE`, así que sirve como puerta en CI. `GET /api/gaps` lista lo que falta para las tablas A-6/A-7: requisitos sin casos de prueba, sin escenario de robustez, sin procedimiento ejecutable o con pruebas fallidas o sin ejecutar.

## Respuestas vacías del AI

Si Ollama devuelve una respuesta vacía, el error muestra lo que reporta Ollama (`done_reason`, tokens de entrada y salida, `num_ctx`, `think`).

- `done_reason=length`: la entrada más la respuesta no caben en la ventana de contexto. Sube `REQS_AI_NUM_CTX` o deja `REQS_AI_THINK=0`. En este caso no se pregunta al modelo, porque inventaría un motivo.
- Otra causa: se pide al modelo, una sola vez, que diga si algo de la petición es confuso. Esa respuesta es solo orientativa.

Una ventana mayor ocupa más memoria (VRAM o RAM). Si el modelo no cabe, baja `REQS_AI_NUM_CTX` a `8192`, que basta para la validación.

## Solución de problemas

Ejecuta `./run.sh check` primero.

| Problema | Solución |
|---|---|
| Ollama no responde | Arrancarlo con `ollama serve`, o arregla `REQS_AI_URL` |
| Falta el modelo | `ollama pull gemma4:12b` (o el modelo puesto en `REQS_AI_MODEL`) |
| `venv/` no se puede crear en Debian | `sudo apt install python3-venv` |
| `venv/` está roto | Bórralo y ejecuta `./run.sh setup` |

## Desarrollo

```bash
./run.sh setup
./run.sh test
venv/bin/ruff check .
```

## License

MIT, see [LICENSE](LICENSE).
