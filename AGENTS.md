# Instrucciones para Codex

## Contexto y alcance

- Trabajá en el repositorio independiente `TP-final`. Usá el SQL del TP de Bases de Datos como antecedente cuando se provea.
- Antes de cambiar comportamiento, leé las reglas pertinentes de `docs/reglas_negocio.md` y los límites de `docs/arquitectura.md`. Citá los identificadores RB que respaldan las decisiones. Si una regla falta o hay una contradicción, dejá la decisión pendiente de revisión humana.
- Seguí el [flujo de desarrollo asistido](docs/flujo_ia.md). Documentá los intercambios relevantes en [la bitácora](docs/bitacora_prompts.md).

## Estándares del código

- Aplicá PEP 8 y usá anotaciones de tipo en las interfaces públicas y los servicios.
- Organizá el código en `src/` con presentación/API, servicios de aplicación y persistencia. Las rutas validan con Pydantic v2 y delegan. Los servicios aplican las reglas de negocio. Persistencia concentra las consultas y transacciones con SQLAlchemy 2.0.
- Usá Python y FastAPI según el diseño de la Etapa 4. Usá PostgreSQL como motor relacional. El esquema de referencia está en `sql/postgresql/`.
- Mantené secretos y credenciales en la configuración del entorno. Usá parámetros en las consultas. Preservá los historiales al aplicar baja lógica.
- Para autenticación JWT y recomendaciones, escribí primero el plan en `docs/` con reglas, pruebas y cambios de datos aplicables. Implementá en un paso posterior al plan.

## Verificación

- Usá las skills locales de revisión de modelo o de pruebas cuando la tarea corresponda a su alcance.
- Vinculá los cambios con sus casos de aceptación. Corré las pruebas pertinentes e informá comandos, resultados y cualquier verificación que siga pendiente.
- Mantené los diagramas y la documentación alineados con los cambios aprobados.
