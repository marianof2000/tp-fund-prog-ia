# Plan del TP: Programación Asistida por IA — Biblioteca

## Decisión de proyecto
Desarrollar una aplicación de biblioteca como proyecto nuevo, en un repositorio independiente del trabajo de Bases de Datos. La base de biblioteca anterior es una posible referencia para reutilizar y adaptar; su esquema y contenidos deben revisarse antes de decidir qué incorporar. No se presupone que el código o el repositorio anterior se reutilicen.

Consigna: TP de Fundamentos de Programación Asistida por IA, entrega 10/12/2026. Aplicar el modelo C4, preferentemente niveles 1 y 2, con arquitectura en Mermaid. Registrar desde el inicio las decisiones y el trabajo asistido por IA. Los planes de login y de una nueva funcionalidad deben elaborarse antes de programarlas.

## Etapas acordadas

1. **Relevar los antecedentes de biblioteca**: revisar el modelo y la base existentes, identificar qué puede servir y compararlo con la consigna; crear una matriz de cumplimiento. Esto no implica trabajar sobre el repositorio anterior.
2. **Definir el alcance** del sistema nuevo, sus usuarios, funciones, entidades y límites; seleccionar una funcionalidad nueva.
3. **Documentar reglas de negocio** en Markdown, revisadas y usadas como contexto para la IA.
4. **Diseñar la arquitectura** y diagramarla en Mermaid con C4, niveles de contexto y contenedores; describir tecnologías y responsabilidades.
5. **Configurar el trabajo con IA**: AGENT.md, al menos dos skills locales, documentación contextual y bitácora de prompts; verificar el nombre de archivo que reconozca la herramienta utilizada.
6. **Revisar y adaptar el modelo de datos**: tres tablas relacionadas como mínimo, incluida users; baja lógica donde corresponda; scripts o migraciones y verificaciones.
7. **Preparar la base en la nube**: proveedor compatible, variables de entorno y conexión desde el equipo local y Google Colab. Elegir motor tras revisar el modelo original.
8. **Planificar e implementar autenticación**: plan previo con IA, registro y login, hashing seguro, JWT, protección de endpoints e interfaz login.html.
9. **Implementar operaciones principales**: creación, consulta, actualización, baja lógica y restauración; aplicar las reglas y la protección de acceso.
10. **Implementar una consulta analítica parametrizada** con JOIN y GROUP BY mediante un endpoint protegido.
11. **Planificar e incorporar una funcionalidad nueva**: documentar primero el plan de IA, reglas y pruebas; luego implementar y documentar cambios de base de datos y su ejecución.
12. **Desarrollar pruebas**: Pytest, fixtures y mocks apropiados para login, reglas y baja lógica; alcanzar al menos 80 % de cobertura. Acompañar la implementación con pruebas desde etapas anteriores.
13. **Configurar el repositorio y automatización**: proteger credenciales, ejemplo de variables y GitHub Actions con pytest y bandit en cada push; publicar el repositorio.
14. **Preparar planes de despliegue y hotfixes**: requisitos, migraciones, comprobaciones, corrección, redespliegue y retorno a una versión anterior.
15. **Completar documentación e informe**: README, instalación, arquitectura, bitácora de tres prompts refinados, desarrollo, enlace al repositorio y conclusión; cotejo final con la consigna.

## Cuestiones a confirmar con el docente
- Si el título sobre recomendación personalizada obliga a implementar recomendaciones, dado que la descripción admite diferentes dominios.
- Si RAG requiere una implementación explícita dentro de la aplicación o la recuperación de documentación Markdown por el agente durante el desarrollo.
- El alcance de la interfaz web más allá del login.

## Estado final

Las etapas 1 a 14 fueron desarrolladas y su cotejo se encuentra en
`docs/informe_final.md`. La aplicación, las migraciones, las pruebas y CI están
implementados; el despliegue se entrega como plan. Permanecen los pendientes
explícitos del informe: publicación del cierre local, evidencia de Colab,
confirmación del historial del socio y prueba manual remota de recomendaciones.
