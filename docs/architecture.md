# Arquitectura de TechPulse

## Propósito

TechPulse proporciona una base pequeña y extensible para convertir datos públicos
de tecnología en indicadores útiles. La primera fuente implementada es la API
Firebase de Hacker News.

La arquitectura se organiza en tres capas de datos para separar la adquisición,
la conservación de los datos originales, la limpieza y la generación de métricas.

## Vista general

```text
+----------------------+       +----------------------+
| Hacker News API      |       | CLI / Typer          |
| /v0/newstories.json  |       | ingest / process     |
| /v0/item/{id}.json   |       | gold / pipeline      |
+----------+-----------+       +----------+-----------+
           |                              |
           v                              v
+---------------------------------------------------------+
| techpulse.ingestion                                      |
| - Obtención asíncrona                                    |
| - Construcción de HackerNewsStory                        |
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

### Gold

Gold crea una instantánea agregada en JSON. Sus cálculos incluyen:

- `story_count`: número de historias únicas;
- `average_score`: puntuación media redondeada a dos decimales;
- `total_comments`: suma de `descendants`;
- `top_authors`: diez autores con más historias;
- `top_domains`: diez dominios externos con más historias.

Los dominios se extraen del campo `url` mediante `urllib.parse.urlparse`.

## Interfaz de línea de comandos

Typer expone cuatro comandos principales:

- `ingest`: obtiene datos y escribe Bronze.
- `process`: transforma Bronze a Silver.
- `gold`: agrega Silver a Gold.
- `pipeline`: ejecuta las tres fases en secuencia.

El diseño separa las fases para facilitar depuración y ejecución parcial.
El comando `pipeline` ofrece la experiencia agregada para operaciones normales.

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
Gold tolera errores de JSON y de validación al recorrer los archivos.

Este comportamiento permite que las instantáneas parcialmente dañadas no
detengan el resto del procesamiento. El proyecto puede evolucionar hacia
logging estructurado y contadores de registros descartados.

## Seguridad y consideraciones operativas

- La API utilizada no requiere credenciales.
- No se almacenan secretos ni variables de entorno.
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
- agregaciones Gold.

Para el siguiente ciclo se recomienda usar `httpx.MockTransport` y respuestas
mockeadas. Esto permitirá probar reintentos, errores HTTP, elementos nulos y
fallos parciales sin depender de Internet.

## Evolución recomendada

1. Extraer un modelo `GoldSummary` con Pydantic.
2. Agregar configuración central para rutas y timeouts.
3. Incorporar logging con ejecución, duración y registros procesados.
4. Particionar snapshots por fecha.
5. Añadir metadatos de lineage entre capas.
6. Sustituir JSONL local por un almacenamiento compatible con entornos de producción.
7. Añadir scheduler y ejecución idempotente.

## Decisiones relacionadas

- [ADR 0001: Arquitectura de datos medallón](decisions/0001-medallion-architecture.md)
