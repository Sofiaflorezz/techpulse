# TechPulse

TechPulse es un pipeline de inteligencia tecnológica escrito en Python. Obtiene las
historias más recientes de Hacker News, conserva los datos de origen, los normaliza
y genera métricas agregadas para facilitar su posterior análisis.

> Estado del proyecto: versión `0.1.0`; el MVP ya permite ejecutar el flujo completo
> desde la línea de comandos.

## Características

- Obtención asíncrona de historias desde la API pública de Hacker News.
- Ingesta de repositorios populares creados recientemente desde GitHub.
- Descarga concurrente de elementos individuales.
- Validación y normalización con Pydantic.
- Arquitectura medallón: `Bronze`, `Silver` y `Gold`.
- Snapshots locales JSON/JSON Lines y persistencia en tablas separadas de PostgreSQL.
- Comandos independientes para ingesta, procesamiento y análisis.
- Comando agregado para ejecutar el pipeline completo.
- Pruebas con pytest, lint con Ruff y análisis de tipos con mypy.

## Arquitectura

```text
Hacker News API
      |
      v
Pipeline Hacker News
      |
      v
Bronze -> Silver -> PostgreSQL -> Gold

GitHub API
    |
    v
Bronze -> Silver -> PostgreSQL
```

### Capas de datos

| Capa | Ubicación | Contenido |
|---|---|---|
| Bronze | `data/bronze/` | Respuestas normalizadas de Hacker News tal como fueron obtenidas |
| Silver | `data/silver/` | Historias válidas, depuradas y únicas |
| PostgreSQL | `hackernews_stories` | Historias Hacker News Silver persistentes, con upsert por ID |
| PostgreSQL | `github_repositories` | Repositorios GitHub Silver, actualizados por ID |
| Gold | `data/gold/` | Métricas agregadas listas para análisis o publicación |

Los snapshots generados dentro de `data/` se excluyen de Git mediante
`.gitignore`. Los directorios se conservan como estructura operativa mediante
archivos `.gitkeep`; cada ejecución crea de nuevo sus snapshots locales.

### Componentes

- `src/techpulse/ingestion/hackernews.py`: consulta de la API y obtención concurrente.
- `src/techpulse/ingestion/github.py`: búsqueda de repositorios recientes ordenados por estrellas.
- `src/techpulse/ingestion/models.py`: modelos Pydantic de ambas fuentes.
- `src/techpulse/storage/`: escritura de snapshots Bronze e integración con PostgreSQL.
- `src/techpulse/processing/`: limpieza, validación y deduplicación Silver por fuente.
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

En la primera ejecución, configura `.env` siguiendo la sección
«Ejecutar con Docker Compose».

```powershell
docker compose run --build --rm techpulse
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
5. Hace upsert de Silver en PostgreSQL usando el ID como clave.
6. Calcula Gold desde el histórico persistido en PostgreSQL.

Además del resumen histórico, el pipeline guarda un archivo
`hackernews_run_*.json` en Gold con los datos de esa ejecución: límite
solicitado, elementos descargados, filas Silver sincronizadas, duración,
marcas de tiempo, rutas de los snapshots y cantidad acumulada de historias
únicas. La salida muestra por separado los elementos descargados y el total
histórico.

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

El comando independiente `gold` lee los snapshots Silver locales. El comando
completo `pipeline` persiste Silver en PostgreSQL y calcula Gold desde esa base.

### Ingerir repositorios de GitHub

El comando `github` consulta repositorios creados en los últimos siete días,
ordenados por cantidad de estrellas. No requiere token para el uso básico; GitHub
aplica límites de solicitudes a las consultas sin autenticar.

```powershell
docker compose run --build --rm techpulse github --limit 10 --days 7
```

La fuente tiene directorios separados (`data/bronze/github/` y
`data/silver/github/`) para no mezclar sus registros con Hacker News. Los datos
se validan y deduplican por ID, y luego se sincronizan con upsert a
`github_repositories`. La consulta puede repetirse sin duplicar repositorios.

### Ayuda de la CLI

```powershell
.\.venv\Scripts\techpulse.exe --help
.\.venv\Scripts\techpulse.exe pipeline --help
```

### Ejecutar con Docker Compose

Con Docker Desktop instalado y en ejecución, prepara la contraseña local de la
base de datos una vez:

```powershell
Copy-Item .env.example .env
```

Edita `.env` y reemplaza el valor de `POSTGRES_PASSWORD` por una contraseña
local que use solo letras, números, guiones o guiones bajos. No reutilices una
contraseña real. Después, desde la raíz del proyecto:

```powershell
docker compose run --build --rm techpulse
```

Compose inicia PostgreSQL, espera a que esté listo y ejecuta `pipeline --limit
10`. Los registros se guardan en la tabla `hackernews_stories`; el volumen
`postgres_data` conserva la base incluso cuando el contenedor se detiene.
PostgreSQL queda publicado solo en tu equipo, en el puerto configurado como
`POSTGRES_PORT` en `.env` (por defecto, `5432`).

Para cambiar el límite:

```powershell
$env:LIMIT = "25"
docker compose run --build --rm techpulse
Remove-Item Env:LIMIT
```

Para consultar cuántas historias hay en PostgreSQL:

```powershell
docker compose exec postgres psql -U techpulse -d techpulse -c "SELECT COUNT(*) FROM hackernews_stories;"
```

`docker compose down` detiene los servicios sin borrar la base. Evita `docker
compose down -v` salvo que quieras eliminar permanentemente el volumen y todos
los registros de PostgreSQL.

Los snapshots quedan en `data/` en el equipo anfitrión gracias al volumen
montado. En Linux, configura `LOCAL_UID` y `LOCAL_GID` con los valores de
`id -u` e `id -g` antes de construir, para que el contenedor pueda escribir
los archivos con los permisos del usuario local. En Docker Desktop para
Windows, los valores predeterminados suelen ser suficientes.

Para consultar las opciones de la CLI dentro del contenedor:

```powershell
docker compose run --build --rm techpulse --help
```

Para ejecutar la CLI instalada en el host, inicia PostgreSQL con Compose y
configura `DATABASE_URL` con la contraseña de `.env`:

```powershell
docker compose up -d postgres
$env:DATABASE_URL = "postgresql://techpulse:<tu-contraseña-local>@localhost:<puerto-de-.env>/techpulse"
.\.venv\Scripts\techpulse.exe pipeline --limit 10
```

Si PostgreSQL no puede publicar el puerto local, cambia `POSTGRES_PORT` en
`.env` (por ejemplo, `15435`) y usa ese mismo puerto en `DATABASE_URL`.

### Programar una ejecución diaria en Windows

El proyecto incluye `scripts/run-pipeline.ps1`, que ejecuta el contenedor y
guarda la salida en `logs/`. Primero construye la imagen y verifica el script
desde la raíz del proyecto:

```powershell
Copy-Item .env.example .env
# Cambia POSTGRES_PASSWORD en .env antes de continuar.
docker compose build
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\scripts\run-pipeline.ps1"
```

Para programarlo, abre **Programador de tareas** desde el menú Inicio y crea
una tarea básica:

1. Elige un nombre, por ejemplo `TechPulse pipeline`.
2. Selecciona el desencadenador **Diariamente** y la hora local deseada.
3. En **Iniciar un programa**, usa `powershell.exe`.
4. En **Agregar argumentos**, reemplaza la ruta por la ubicación del proyecto:

   ```text
   -NoProfile -ExecutionPolicy Bypass -File "C:\ruta\al\proyecto\scripts\run-pipeline.ps1"
   ```

Deja la tarea configurada para ejecutarse con tu usuario conectado y comprueba
que Docker Desktop esté iniciado a esa hora. El script usa la imagen ya
construida y falla explícitamente si Docker no está disponible o Compose
devuelve un error. Cada ejecución deja un log en `logs/`; los snapshots y
metadatos quedan en `data/`.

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
- `psycopg`: conexión con PostgreSQL.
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

- Los snapshots se almacenan localmente y la tabla PostgreSQL es una base
  analítica consultable, pero todavía no hay API ni dashboard.
- La tarea diaria debe configurarse manualmente en Windows Task Scheduler; no
  se registra automáticamente.
- Las pruebas de integración HTTP todavía pueden ampliarse.
- Los metadatos por ejecución solo se guardan cuando `pipeline` termina correctamente;
  no se registran ejecuciones fallidas ni contadores detallados de descartes.

## Hoja de ruta

1. Exponer las métricas de Hacker News y GitHub mediante una API o dashboard.
2. Registrar ejecuciones fallidas y descartes detallados por capa.
3. Añadir validación numérica y opciones a la CLI.
4. Incorporar reglas de clasificación tecnológica.

## Información del proyecto

- Nombre: `techpulse`
- Versión: `0.1.0`
- Python requerido: `>=3.13`
- Descripción: *Technology market intelligence data pipeline*
