# Etapa 5 · Desarrollo asistido por IA

Abrí Codex desde la raíz de `TP-final`. Codex toma las instrucciones de `AGENTS.md`. El archivo `AGENT.md` documenta la configuración con el nombre que usa la consigna.

| Skill local | Uso | Ejemplo de invocación |
|---|---|---|
| Revisar el modelo | Inspeccionar tablas, migraciones e integridad según las reglas RB. | `$revisar-modelo-biblioteca Auditá RB-08 y RB-12 con el SQL que te adjunto.` |
| Verificar las pruebas | Seleccionar casos de aceptación y ejecutar Pytest con evidencia reproducible. | `$verificar-pruebas-biblioteca Verificá las pruebas de RB-04 y RB-09.` |

## Recuperación contextual durante el desarrollo

1. Identificá las reglas relacionadas con la tarea. Si el prompt incluye sus identificadores, recuperá directamente las filas de reglas. Para el registro de un préstamo, por ejemplo, ejecutá desde la raíz

   ```bash
   rg -n '^\| RB-(07|09|11|12|13|14|15) \|' docs/reglas_negocio.md
   ```

   Si conocés el tema pero todavía no tenés identificadores, buscá por términos del dominio

   ```bash
   rg -in 'préstamo pendiente|disponibilidad' docs/reglas_negocio.md docs/arquitectura.md
   ```

2. Leé las filas y los casos de aceptación correspondientes. Contrastá las responsabilidades de las capas en [arquitectura.md](arquitectura.md) antes de proponer una solución.
3. Pedí que la propuesta cite las reglas y vincule cada validación con un caso comprobable. Si la búsqueda carece de resultados o hay reglas contradictorias, registrá la brecha para revisión humana.
4. Para login JWT y recomendaciones, dejá la propuesta escrita antes de implementar. Incluí restricciones de acceso, escenarios de error y cualquier cambio de base de datos aplicable.
5. Registrá en [bitacora_prompts.md](bitacora_prompts.md) los intercambios que hayan cambiado una decisión o corregido una respuesta.

La recuperación de esta etapa es textual y se ejecuta durante el desarrollo. El material de la Clase 3 también presenta búsqueda semántica con embeddings. El alcance de un RAG dentro de la aplicación queda pendiente de confirmar con el docente.

## Ejemplo para usar en Codex

> Recuperá RB-07, RB-11 y RB-12 de `docs/reglas_negocio.md`. Proponé cómo separar la validación de disponibilidad entre las capas y qué debería comprobar una prueba con dos solicitudes simultáneas. Citá la regla detrás de cada validación y señalá las decisiones que dependen del motor. Entregá un plan antes del código.

## Referencias

- [Instrucciones de proyecto en Codex](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [Ubicación y uso de skills locales](https://learn.chatgpt.com/docs/build-skills)
