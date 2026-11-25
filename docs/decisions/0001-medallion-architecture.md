# ADR 0001: Arquitectura de datos medallón

- Estado: aceptada
- Fecha: 2026-11-24

## Contexto

TechPulse necesita almacenar datos obtenidos de una fuente externa y convertirlos
en métricas confiables. La API puede cambiar su respuesta, devolver elementos
nulos o entregar datos incompletos. Además, una ejecución fallida no debería
destruir automáticamente datos obtenidos previamente.

## Decisión

Se adopta una arquitectura medallón con tres niveles:

1. `Bronze`: conservación de datos obtenidos y serializados.
2. `Silver`: datos validados, limpios y deduplicados.
3. `Gold`: métricas agregadas listas para uso.

Las capas se almacenan como directorios locales dentro de `data/`.

## Motivos

### Bronze

Bronze conserva una copia trazable de los registros compatibles con el modelo
interno. Permite diagnosticar cambios de la API y repetir el procesamiento
sin volver a consultar el origen.

### Silver

Silver define el conjunto de datos confiable usado por el resto del proyecto.
Centraliza validación, limpieza y deduplicación, evitando repetir esas reglas
en las funciones analíticas.

### Gold

Gold contiene resultados derivados pensados para consumo directo. Al separar
las agregaciones de los datos normalizados, las métricas pueden cambiar sin
modificar la fuente ni el modelo Silver.

## Consecuencias positivas

- Los datos se pueden reprocesar sin perder la fuente.
- Cada capa tiene responsabilidades claras.
- Bronze y Silver son versiones independientes del pipeline.
- Gold puede evolucionar sin alterar la ingesta.
- Las instantáneas permiten depuración y auditoría básica.

## Consecuencias negativas

- Se duplican datos entre capas.
- El almacenamiento local puede crecer con el tiempo.
- No existe particionado por fecha.
- No hay registro formal de lineage entre snapshots.
- Las agregaciones se recalculan desde todos los archivos Silver disponibles.

## Alternativas consideradas

### Procesamiento directo de la API a métricas

Descartada por acoplar la fuente, la limpieza y las agregaciones. Tampoco
conservaría datos recuperables ante cambios o errores posteriores.

### Base de datos única

Descartada para el MVP por introducir configuración adicional antes de validar
el flujo de datos y las necesidades analíticas.

### Particionado inmediato por fecha

Pospuesto hasta disponer de criterios de retención y actualización. Los nombres
temporales ya permiten evolucionar hacia particionado sin cambiar los datos.

## Revisión futura

Esta decisión debe revisarse si el proyecto incorpora:

- ejecución distribuida;
- miles de snapshots;
- múltiples fuentes externas;
- persistencia remota;
- requisitos de calidad o retención;
- métricas incrementales.
