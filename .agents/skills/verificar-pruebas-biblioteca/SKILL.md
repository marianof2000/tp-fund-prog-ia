---
name: verificar-pruebas-biblioteca
description: Planificar y ejecutar Pytest para cambios de la biblioteca. Usar al verificar autenticación, permisos, baja lógica, préstamos concurrentes, informes, recomendaciones o cobertura.
---

# Verificar las pruebas de biblioteca

1. Identificá el cambio y leé los casos de aceptación pertinentes en `docs/reglas_negocio.md`. Armá una lista con regla, escenario, entrada y resultado esperado. Incluí un caso de rechazo cuando la regla defina permisos, restricciones o precondiciones.
2. Buscá el comando establecido en el proyecto o en CI. Si existe una suite y todavía no hay un comando documentado, usá `python -m pytest` desde la raíz con el entorno del proyecto. Corré primero el alcance afectado y luego la suite completa cuando esté disponible.
3. Usá fixtures y mocks para dependencias aislables. Probá consultas, migraciones y préstamos concurrentes con el motor elegido en una base de pruebas desechable. Las comprobaciones con mocks aportan evidencia sobre los servicios, mientras que las pruebas de integración comprueban las garantías del motor.
4. Para verificar el umbral final del TP, medí con pytest-cov el paquete real de la aplicación y aplicá un mínimo del 80 %. Conservá el comando y el valor obtenido.
5. Registrá comando, cantidad de pruebas, fallos, cobertura medida y reglas cubiertas. Si todavía no hay suite, informá que la ejecución queda pendiente y entregá la lista de escenarios para implementarla.
