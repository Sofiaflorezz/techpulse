# Arquitectura de TechPulse

## Propósito

TechPulse proporciona una base pequeña y extensible para convertir datos públicos
de tecnología en indicadores útiles. Las fuentes implementadas son la API
Firebase de Hacker News y la API REST de GitHub.

La arquitectura se organiza en tres capas de datos para separar la adquisición,
la conservación de los datos originales, la limpieza y la generación de métricas.

## Vista general

```text
+----------------------+       +----------------------+
| Hacker News API      |       | GitHub REST API      |
| /v0/newstories.json  |       | /search/repositories |
| /v0/item/{id}.json   |       | sort by stars        |
+----------+-----------+       +----------+-----------+
           |                              |
           v                              v
+---------------------------------------------------------+
| techpulse.ingestion                                      |
| - Obtención asíncrona de ambas fuentes                   |
| - Modelos HackerNewsStory y GithubRepository             |
+---------------------------+-----------------------------+
                            |
                            v
+---------------------------------------------------------+
| Bronze: data/bronze/*.jsonl                              |
+---------------------------+-----------------------------+
                            |
                            v
+---------------------------------------------------------+
| techpulse.processing                                     |
| - Validación                                             |
| - Limpieza                                               |
| - Filtrado por tipo                                      |
| - Deduplicación                                          |
+---------------------------+-----------------------------+
                            |
                            v
+---------------------------------------------------------+
| Silver: data/silver/*.jsonl                              |
+---------------------------+-----------------------------+
                            |
                            v
+---------------------------------------------------------+
| PostgreSQL: hackernews_stories                           |
| - Clave primaria por ID                                  |
| - Upsert de historias Silver                             |
+---------------------------+-----------------------------+
                            |
                            v
+---------------------------------------------------------+
| techpulse.analytics                                      |
| - Autores                                                |
| - Dominios                                               |
| - Puntuación                                             |
| - Comentarios                                            |
+---------------------------+-----------------------------+
                            |
                            v
+---------------------------------------------------------+
| Gold: data/gold/hackernews_summary_*.json                |
+---------------------------------------------------------+

GitHub usa directorios Bronze/Silver separados y persiste en
PostgreSQL: github_repositories.
```

## Modelo de dominio

`HackerNewsStory` representa una historia recuperada de Hacker News.

Campos principales:

- `id`: identificador positivo.
- `title`: título opcional.
- `author`: autor, expuesto mediante el alias de API `by`.
- `created_at`: instante Unix convertido por Pydantic mediante el alias `time`.
- `type`: tipo de elemento; el procesamiento solo conserva `story`.
- `url`: enlace externo opcional.
- `score`: puntuación no negativa.
- `descendants`: cantidad de comentarios.
- `text`: contenido opcional.
- `kids`: identificadores de respuestas.

Pydantic centraliza la validación y permite que el resto del pipeline trabaje
con tipos consistentes.

`GithubRepository` normaliza la respuesta de búsqueda de GitHub. Expone
`stars`, `forks`, `open_issues` y `url` en nombres consistentes, mapeando los
campos originales `stargazers_count`, `forks_count`, `open_issues_count` y
`html_url`. Los temas se conservan como una lista.

## Flujo de ejecución

### Ingesta

`fetch_new_stories(limit)` realiza dos solicitudes:

1. Consulta `newstories.json` para obtener una lista de identificadores.
2. Corta la lista al límite solicitado.
3. Crea una tarea asíncrona por identificador.
4. Ejecuta las tareas con `asyncio.gather`.
5. Descarta elementos que devuelvan `null`.
6. Valida cada elemento y produce `HackerNewsStory`.

Esta operación usa `httpx.AsyncClient` con un timeout de 20 segundos.

### GitHub

`fetch_popular_repositories(limit, days)` consulta
`/search/repositories` con `created:>=<fecha>`, ordenando por estrellas
descendentes. El límite por solicitud está acotado a 100 y no se necesita token
para el uso básico. La API puede responder con errores HTTP, por ejemplo al
alcanzar su límite de solicitudes; esos errores se muestran desde la CLI.

El comando `github` usa `data/bronze/github/` y `data/silver/github/` para
mantener aislados los snapshots de ambas fuentes. Silver vuelve a validar los
registros, limpia espacios y deduplica por el ID global de GitHub.

### Bronze

Bronze utiliza el nombre temporal UTC
`hackernews_YYYYMMDDTHHMMSSffffffZ.jsonl`.

Cada línea contiene un modelo serializado como JSON:

- `model_dump(mode="json")` convierte fechas y valores especiales a formatos serializables.
- `by_alias=True` conserva nombres compatibles con la API, como `by` y `time`.
- `exclude_none=True` omite campos opcionales sin valor.

Esta estrategia permite conservar varias ejecuciones sin sobrescribir datos.

### Silver

La función `process_bronze_jsonl` lee todos los archivos `.jsonl` del directorio
Bronze. El orden de los archivos está definido por el nombre, por lo que los
archivos posteriores producen el registro final si comparten el mismo ID.

Las operaciones realizadas son:

- ignorar líneas vacías;
- validar JSON;
- validar el modelo Pydantic;
- aceptar únicamente `type == "story"`;
- recortar espacios;
- eliminar elementos inválidos;
- deduplicar por `id`.

El resultado se escribe como un archivo JSONL ordenado por identificador.

### Persistencia PostgreSQL

El comando `pipeline` sincroniza el snapshot Silver en la tabla
`hackernews_stories`. El ID de Hacker News es la clave primaria y los registros
se actualizan con `INSERT ... ON CONFLICT DO UPDATE`, por lo que reejecutar el
pipeline no crea duplicados. PostgreSQL conserva el histórico fuera del ciclo
de vida de los contenedores.

El comando `github` crea y sincroniza la tabla `github_repositories` de forma
independiente. El ID de GitHub es su clave primaria; los temas se guardan como
JSONB y cada ejecución actualiza conteos y metadatos de los repositorios
existentes.

### Gold

Gold crea una instantánea agregada en JSON. Sus cálculos incluyen:

- `story_count`: número de historias únicas;
- `average_score`: puntuación media redondeada a dos decimales;
- `total_comments`: suma de `descendants`;
- `top_authors`: diez autores con más historias;
- `top_domains`: diez dominios externos con más historias.

Los dominios se extraen del campo `url` mediante `urllib.parse.urlparse`.
En el comando completo `pipeline`, Gold se calcula a partir de las historias
leídas desde PostgreSQL. El comando independiente `gold` conserva la opción de
calcular desde snapshots Silver locales.

## Interfaz de línea de comandos

Typer expone estos comandos:

- `ingest`: obtiene datos y escribe Bronze.
- `process`: transforma Bronze a Silver.
- `gold`: agrega Silver local a Gold.
- `pipeline`: ejecuta ingesta, procesamiento, upsert en PostgreSQL y análisis.
- `github`: ingiere y persiste repositorios GitHub recientes.

El diseño separa las fases para facilitar depuración y ejecución parcial.
El comando `pipeline` ofrece la experiencia agregada para operaciones normales.

Al completar correctamente el comando `pipeline`, se guarda en Gold un archivo
`hackernews_run_*.json` con el límite solicitado, elementos descargados, hora
de inicio y fin, duración, filas Silver sincronizadas, rutas de los snapshots
y cantidad acumulada de historias únicas. Este conteo por ejecución se
mantiene separado del resumen Gold histórico.

## Ejecución con Docker

`Dockerfile` instala el paquete en una imagen basada en Python 3.13 slim y
ejecuta la CLI con un usuario sin privilegios. `docker-compose.yml` monta el
directorio local `data/` en `/app/data`, de modo que Bronze, Silver y Gold
persisten en el equipo anfitrión entre ejecuciones. También levanta PostgreSQL
con un volumen nombrado `postgres_data` y espera a que el healthcheck confirme
que está disponible antes de ejecutar la CLI.

Compose ejecuta `pipeline --limit 10` de forma predeterminada. El límite puede
configurarse con la variable `LIMIT`. La contraseña de desarrollo se configura
en un archivo `.env` local, no versionado. En Linux, `LOCAL_UID` y `LOCAL_GID`
permiten construir la imagen con el UID/GID del usuario anfitrión para que los
archivos generados mantengan permisos adecuados.

En Windows, `scripts/run-pipeline.ps1` ejecuta una instancia puntual de Compose
y guarda la salida en `logs/`. Puede invocarse desde el Programador de tareas
del sistema operativo para automatizar ejecuciones diarias; la imagen debe
construirse antes y Docker Desktop debe estar disponible cuando se dispare la
tarea.

## Convenciones de almacenamiento

- JSON Lines (`.jsonl`) para colecciones de registros independientes.
- JSON legible (`.json`) para métricas agregadas y resumen humano.
- Nombres con fecha UTC para evitar colisiones y preservar trazabilidad.
- Directorios separados por etapa.
- Snapshots append-only en Bronze y regeneración completa de Silver/Gold.

## Manejo de errores

La ingesta actual deja que `httpx.HTTPStatusError` y las excepciones de red
propaguen hasta el proceso principal. El límite inferior se valida antes de
usar la API.

Silver tolera líneas JSON corruptas y registros que no superan Pydantic.
El comando independiente `gold` tolera errores de JSON y de validación al
recorrer archivos Silver; el comando `pipeline` valida los registros cargados
desde PostgreSQL.

Este comportamiento permite que las instantáneas parcialmente dañadas no
detengan el resto del procesamiento. La CLI registra el total descargado y la
duración de las ejecuciones exitosas; las siguientes mejoras podrían
contabilizar descartes por capa y conservar metadatos de las ejecuciones
fallidas.

## Seguridad y consideraciones operativas

- Las API utilizadas no requieren credenciales para el uso básico.
- Las consultas a GitHub sin autenticar tienen límites de frecuencia.
- La contraseña local de PostgreSQL se configura mediante `.env`, que no se
  versiona; las credenciales de desarrollo no deben reutilizarse en producción.
- La aplicación usa datos públicos.
- No hay validación avanzada de URLs antes de agregarlas.
- Los archivos se escriben con codificación UTF-8.
- Las rutas son configurables desde el CLI.

## Estrategia de pruebas

Las pruebas cubren:

- rechazo de límites menores que uno;
- normalización de campos de Hacker News;
- rechazo de identificadores inválidos;
- escritura JSONL;
- limpieza de títulos y autores;
- deduplicación Silver;
- filtrado de comentarios;
- agregaciones Gold;
- upsert de historias Silver en PostgreSQL.
- mapeo, limpieza y upsert de repositorios GitHub.

Para el siguiente ciclo se recomienda usar `httpx.MockTransport` y respuestas
mockeadas. Esto permitirá probar reintentos, errores HTTP, elementos nulos y
fallos parciales sin depender de Internet.

## Evolución recomendada

1. Exponer las métricas de ambas fuentes mediante una API o dashboard.
2. Registrar ejecuciones fallidas y descartes detallados por capa.
3. Agregar migraciones de esquema para PostgreSQL.
4. Particionar snapshots y añadir metadatos de lineage.
5. Añadir scheduler y ejecución idempotente.

## Decisiones relacionadas

- [ADR 0001: Arquitectura de datos medallón](decisions/0001-medallion-architecture.md)
