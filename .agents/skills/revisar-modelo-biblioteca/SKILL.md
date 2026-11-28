---
name: revisar-modelo-biblioteca
description: Revisar el esquema relacional de la biblioteca y los cambios propuestos en DDL, modelos SQLAlchemy o migraciones. Usar al adaptar el SQL anterior, revisar claves y restricciones, diseñar la baja lógica o comprobar la integridad de los préstamos y los favoritos.
---

# Revisar el modelo de biblioteca

1. Identificá el archivo y su papel. Puede ser el SQL anterior provisto como antecedente, un modelo de la aplicación o una migración. Si solo hay documentación, indicá qué parte de la revisión puede hacerse con ella.
2. Recuperá las reglas aplicables en `docs/reglas_negocio.md` y contrastalas con las tablas, claves, relaciones, restricciones e índices presentes. Citá el archivo, la evidencia y los identificadores RB.
3. Revisá estos puntos cuando correspondan al cambio.

   - La cuenta de acceso tiene correo único. El vínculo cuenta–socio respeta la cardinalidad uno a uno y los permisos de alta de bibliotecario (RB-01 a RB-04).
   - El catálogo conserva ISBN, inventario, autoría y disponibilidad. La baja lógica y la restauración conservan relaciones e historial (RB-05 a RB-10 y RB-15).
   - Un ejemplar admite un solo préstamo pendiente. Marcá como brecha un índice de búsqueda que carezca de una garantía de integridad equivalente para escrituras concurrentes (RB-11 a RB-14).
   - La preferencia socio–autor es única y puede alimentar recomendaciones sin duplicar libros (RB-18 a RB-20).

4. Entregá una tabla con regla, evidencia, estado y ajuste propuesto. Usá los estados cumple, brecha y pendiente de validación.
5. Si la tarea solo pide inspección, trabajá sobre archivos en modo de lectura. Para validar migraciones, usá la base de pruebas indicada y registrá el motor, el resultado y las restricciones que requieran validación de integración.
