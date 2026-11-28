# Etapa 4 · Arquitectura de la biblioteca

La primera versión tendrá una aplicación web/API en FastAPI y una base de datos relacional en la nube. La aplicación servirá la pantalla de inicio de sesión y expondrá la API desde un solo despliegue. El catálogo, la circulación y las recomendaciones se organizarán en módulos dentro de la aplicación.

## C4 · Nivel 1 · Contexto

El sistema permite consultar el catálogo y gestionar los préstamos de ejemplares. Una cuenta registrada puede consultar el catálogo. El socio con ficha vinculada también puede consultar su historial, gestionar sus autores favoritos y recibir recomendaciones.

```mermaid
C4Context
    title Biblioteca - Nivel 1: contexto

    Person(socio, "Socio", "Accede al catálogo y a las funciones de su cuenta")
    Person(bibliotecario, "Bibliotecario", "Administra el catálogo y la circulación")
    System(biblioteca, "Sistema de gestión bibliotecaria", "Gestiona el catálogo, los préstamos y las recomendaciones")

    Rel(socio, biblioteca, "Consulta el catálogo y sus préstamos")
    Rel(bibliotecario, biblioteca, "Gestiona ejemplares, socios y préstamos")
```

## C4 · Nivel 2 · Contenedores

```mermaid
C4Container
    title Biblioteca - Nivel 2: contenedores

    Person(socio, "Socio", "Consulta el catálogo y usa las funciones de su cuenta")
    Person(bibliotecario, "Bibliotecario", "Gestiona el catálogo y la circulación")

    Container_Boundary(biblioteca, "Sistema de gestión bibliotecaria") {
        Container(app, "Aplicación web y API", "Python y FastAPI", "Sirve el login y aplica permisos y reglas de negocio")
        ContainerDb(db, "Base de datos de biblioteca", "PostgreSQL administrado", "Guarda cuentas, catálogo, préstamos y favoritos")
    }

    Rel(socio, app, "Consulta catálogo, historial y sugerencias", "HTTPS")
    Rel(bibliotecario, app, "Gestiona el inventario, los socios y los préstamos", "HTTPS")
    Rel(app, db, "Consulta y actualiza los datos", "SQL sobre TLS")
```

El [archivo Mermaid del nivel 2](arquitectura.mmd) es el entregable solicitado en la consigna. La base administrada forma parte del sistema porque aloja sus datos. Para la Etapa 7 se eligió PostgreSQL en Supabase. La conexión remota se verificará desde el equipo local y Google Colab.

| Contenedor | Responsabilidad | Tecnología |
|---|---|---|
| Aplicación web y API | Sirve `login.html`, procesa las solicitudes, emite y valida JWT, aplica los permisos y coordina las operaciones de negocio. | Python, FastAPI, Pydantic v2 y SQLAlchemy 2.0. |
| Base de datos | Mantiene las relaciones y restricciones, conserva el historial y ejecuta las operaciones de lectura y escritura en transacciones. | PostgreSQL administrado en Supabase. |

La aplicación correrá en el equipo local y en Google Colab para verificar la conexión con la base remota. En ambos casos utilizará la misma capa de persistencia y una configuración de conexión provista por el entorno. Las credenciales se mantienen fuera del repositorio.

## Capas dentro de la aplicación

| Capa | Responsabilidad |
|---|---|
| Presentación y API | Sirve la vista de login. Valida las entradas y define las respuestas con Pydantic. Las rutas privadas comprueban la identidad y el rol antes de delegar la operación. |
| Servicios de aplicación | Aplica las reglas de negocio de cada operación. Obtiene el socio vinculado para controlar el acceso al historial y a los favoritos. Coordina el préstamo, la devolución, la baja lógica y la recomendación. |
| Persistencia | Implementa las consultas, los modelos relacionales y el acceso a la base con SQLAlchemy. Ejecuta las escrituras dentro de la transacción que corresponde a cada operación. |

El flujo de una operación es **ruta → servicio → persistencia**. Por ejemplo, para registrar un préstamo, la ruta identifica al bibliotecario, el servicio valida la disponibilidad y la persistencia registra el préstamo en una transacción. La comprobación y el registro deben ser atómicos. PostgreSQL impide dos préstamos abiertos del mismo ejemplar mediante un índice único parcial. La coordinación entre préstamo y baja lógica se verificará con solicitudes simultáneas cuando se implemente el servicio.

## Reglas que condicionan el diseño

| Reglas | Implicación arquitectónica |
|---|---|
| RB-01 a RB-04 | El login y la validación del JWT se concentran en la aplicación. Las operaciones del socio usan la ficha vinculada a la cuenta autenticada. |
| RB-07 a RB-09 y RB-11 a RB-15 | El catálogo, los préstamos y las recomendaciones comparten el criterio de disponibilidad. La baja lógica conserva el historial. La escritura del préstamo requiere una garantía contra duplicados concurrentes. |
| RB-16 y RB-17 | La API recibe el rango de fechas. Persistencia ejecuta la consulta parametrizada con `JOIN` y `GROUP BY`. |
| RB-18 a RB-20 | El servicio de recomendaciones aplica las reglas sobre favoritos, disponibilidad y popularidad con datos del catálogo y de circulación. |

Las reglas completas y los casos de aceptación están en [reglas_negocio.md](reglas_negocio.md).

## Decisiones y validación

- **Una aplicación con módulos.** El login, el catálogo, la circulación y las recomendaciones comparten despliegue. Las capas permiten probar las reglas de los servicios sin iniciar la API en cada prueba.
- **Recomendaciones basadas en reglas.** El servicio usa favoritos y disponibilidad en tiempo de ejecución. La IA se usa durante el desarrollo y consulta la documentación del proyecto. La configuración del agente y la recuperación contextual se desarrollarán en la Etapa 5. El alcance de un RAG dentro de la aplicación queda sujeto a la interpretación de la consigna.
- **Validación posterior.** Cuando exista código, se cotejará que las rutas deleguen en servicios, que el acceso SQL quede en persistencia y que los casos críticos de permisos, baja lógica y concurrencia se cubran con pruebas.

El siguiente paso es configurar el agente, las skills locales y la bitácora de prompts usando este diseño y las reglas de negocio como contexto.
