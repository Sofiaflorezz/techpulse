# TechPulse

TechPulse es un pipeline de inteligencia tecnológica escrito en Python. Obtiene las
historias más recientes de Hacker News, conserva los datos de origen, los normaliza
y genera métricas agregadas para facilitar su posterior análisis.

> Estado del proyecto: versión `0.1.0`; el MVP ya permite ejecutar el flujo completo
> desde la línea de comandos.

## Características

- Obtención asíncrona de historias desde la API pública de Hacker News.
- Descarga concurrente de elementos individuales.
- Validación y normalización con Pydantic.
- Arquitectura medallón: `Bronze`, `Silver` y `Gold`.
- Archivos JSON y JSON Lines almacenados localmente.
- Comandos independientes para ingesta, procesamiento y análisis.
- Comando agregado para ejecutar el pipeline completo.
- Pruebas con pytest, lint con Ruff y análisis de tipos con mypy.

## Arquitectura

```text
Hacker News API
      |
      v
Ingesta asincrónica
      |
      v
Bronze ----> datos JSONL sin transformar
      |
      v
Silver ----> datos validados, limpios y deduplicados
      |
      v
Gold ------> resumen JSON con métricas agregadas
```

### Capas de datos

| Capa | Ubicación | Contenido |
|---|---|---|
| Bronze | `data/bronze/` | Respuestas normalizadas de Hacker News tal como fueron obtenidas |
| Silver | `data/silver/` | Historias válidas, depuradas y únicas |
| Gold | `data/gold/` | Métricas agregadas listas para análisis o publicación |

Los snapshots generados dentro de `data/` se excluyen de Git mediante
`.gitignore`. Los directorios se conservan como estructura operativa mediante
archivos `.gitkeep`; cada ejecución crea de nuevo sus snapshots locales.

### Componentes

- `src/techpulse/ingestion/hackernews.py`: consulta de la API y obtención concurrente.
- `src/techpulse/ingestion/models.py`: modelo Pydantic `HackerNewsStory`.
- `src/techpulse/storage/`: escritura de snapshots JSONL en Bronze.
- `src/techpulse/processing/`: limpieza, validación y deduplicación para Silver.
- `src/techpulse/analytics/`: agregaciones y generación del resumen Gold.
- `src/techpulse/cli.py`: interfaz de línea de comandos.
- `tests/`: pruebas unitarias de la ingesta, el almacenamiento, el procesamiento y las métricas.

Más información en [docs/architecture.md](docs/architecture.md).

## Requisitos

- Windows, Linux o macOS.
- Python **3.13 o superior**.
- Acceso de red a `https://hacker-news.firebaseio.com/v0`.

El proyecto incluye un entorno virtual preconfigurado en `.venv` para Windows.

## Instalación

Desde la raíz del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

En PowerShell, si la ejecución de scripts está bloqueada:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Uso

El paquete instala el ejecutable `techpulse`.

### Ejecutar el pipeline completo

```powershell
.\.venv\Scripts\techpulse.exe pipeline --limit 10
```

Opciones disponibles:

```text
--limit       Número máximo de historias nuevas a consultar
--bronze      Directorio de salida Bronze
--silver      Directorio de salida Silver
--gold-output Directorio de salida Gold
```

Este comando:

1. Solicita los identificadores de las historias nuevas.
2. Descarga hasta `limit` historias concurrentemente.
3. Guarda una instantánea en `data/bronze/`.
4. Limpia y deduplica los datos en `data/silver/`.
5. Produce un resumen agregado en `data/gold/`.

### Ejecutar cada fase por separado

Ingesta:

```powershell
.\.venv\Scripts\techpulse.exe ingest --limit 10 --output data\bronze
```

Procesamiento:

```powershell
.\.venv\Scripts\techpulse.exe process --bronze data\bronze --output data\silver
```

Análisis:

```powershell
.\.venv\Scripts\techpulse.exe gold --silver data\silver --output data\gold
```

### Ayuda de la CLI

```powershell
.\.venv\Scripts\techpulse.exe --help
.\.venv\Scripts\techpulse.exe pipeline --help
```

## Formato de los datos

### Modelo de una historia

```json
{
  "id": 123456,
  "title": "Ejemplo de noticia",
  "by": "usuario",
  "time": "2026-11-24T20:00:00Z",
  "type": "story",
  "url": "https://example.com/articulo",
  "score": 42,
  "descendants": 8,
  "kids": []
}
```

La API original usa campos como `by` y `time`. Pydantic los expone como
`author` y `created_at` respectivamente, conservando compatibilidad con los
nombres originales mediante alias.

### Resumen Gold

El archivo generado contiene:

- fecha de generación;
- cantidad de historias únicas;
- puntuación promedio;
- número total de comentarios;
- autores con más historias;
- dominios externos con más historias.

## Diseño del pipeline

### 1. Bronze

Bronze recibe los modelos validados y los escribe en formato JSON Lines. Cada
ejecución genera un archivo distinto mediante un identificador temporal UTC.
Su objetivo es conservar una instantánea trazable de los datos obtenidos.

### 2. Silver

Silver recorre todos los archivos `.jsonl` encontrados en Bronze:

- valida cada registro;
- acepta únicamente objetos de tipo `story`;
- elimina espacios de título, autor y texto;
- descarta registros con identificadores inválidos;
- ignora líneas dañadas o JSON no válido;
- conserva una sola versión por identificador.

Si aparece el mismo identificador en varias instantáneas, gana el registro
encontrado por último en el recorrido ordenado de archivos.

### 3. Gold

Gold lee las instantáneas Silver, vuelve a validar los registros, elimina
duplicados por ID y calcula las métricas agregadas. Después escribe un único
archivo JSON legible por humanos.

## Desarrollo

### Ejecutar pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

### Ejecutar Ruff

```powershell
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\ruff.exe format --check src tests
```

### Ejecutar mypy

```powershell
.\.venv\Scripts\mypy.exe src
```

## Integración continua

El repositorio incluye [GitHub Actions](.github/workflows/ci.yml). En cada
`push` y `pull_request`, el workflow:

- usa Python 3.13;
- instala el proyecto con sus dependencias de desarrollo;
- ejecuta las pruebas de pytest;
- valida lint con Ruff;
- verifica el formato con Ruff;
- ejecuta el análisis de tipos con mypy.

## Dependencias

Dependencias de ejecución:

- `httpx`: cliente HTTP asíncrono.
- `pydantic`: validación de datos y serialización.
- `typer`: construcción de la interfaz de línea de comandos.

Dependencias de desarrollo:

- `pytest`
- `pytest-asyncio`
- `ruff`
- `mypy`

## Solución de problemas

### `Limit must be greater than zero`

Se produjo una llamada con `--limit 0` o un valor negativo. Usa un entero mayor que cero.

### Error de conexión o timeout

Comprueba tu conexión y que el host `hacker-news.firebaseio.com` sea accesible.
La conexión HTTP configurada tiene un timeout de 20 segundos.

### El directorio Silver no contiene datos

Verifica que haya archivos `.jsonl` válidos en `data/bronze`. Ejecuta primero
`ingest` o `pipeline`.

### `techpulse` no se reconoce

Activa el entorno virtual o usa la ruta completa del ejecutable:

```powershell
.\.venv\Scripts\techpulse.exe pipeline
```

## Limitaciones actuales

- Los datos se almacenan en el sistema de archivos local.
- Gold genera resúmenes, no una base de datos analítica.
- No existe programación automática de ejecuciones.
- Las pruebas de integración HTTP todavía pueden ampliarse.
- El pipeline no conserva metadatos de ejecución como duración o fuente exacta.

## Hoja de ruta

1. Añadir pruebas mockeadas de la API con `httpx.MockTransport`.
2. Incorporar logging estructurado y métricas de ejecución.
3. Introducir modelos Pydantic específicos para los resúmenes Gold.
4. Añadir validación numérica y opciones a la CLI.
5. Automatizar calidad y pruebas con GitHub Actions.
6. Incorporar nuevas fuentes de datos y reglas de clasificación tecnológica.

## Información del proyecto

- Nombre: `techpulse`
- Versión: `0.1.0`
- Python requerido: `>=3.13`
- Descripción: *Technology market intelligence data pipeline*
