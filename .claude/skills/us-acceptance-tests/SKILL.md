---
name: us-acceptance-tests
description: Estado de las User Stories de la 27.03.100 (o de otra versión) y de sus subtareas [DEV] Automation Test y [QA] US Test Design, en gráficos por tecnología que abren la búsqueda en Jira. Úsalo cuando el usuario pida ver las US de una versión con sus acceptance tests de desarrollo, "el estado de los acceptance tests", "las [DEV] Automation Test" (antes "[DEV] Acceptance tests") o qué US no tienen esa subtarea.
---

# US y [DEV] Automation Test

Saca, para cada User Story de la versión (GO + GOMOBILE, todas las plataformas), su estado y el estado y assignee de su subtarea `[DEV] Automation Test`.

El 04/11/2026 se renombraron a petición del usuario las 99 subtareas de la 26.11.100 y las 156 de la 27.03.100 de «[DEV] Acceptance tests» a «[DEV] Automation Test» (sin crear nuevas). El script busca el nombre nuevo y, para versiones anteriores, también el viejo. Si hay que crear la subtarea, usa el nombre nuevo.

## Cómo ejecutarlo

Desde la raíz del repo, con el venv:

```bash
.venv/Scripts/python.exe scripts/informes_mcp/us_acceptance_tests.py
```

- Por defecto usa la versión **27.03.100** (desde el 26/11/2026, pedido del usuario; antes 26.11.100). Si el usuario pide otra: `--version <versión>`.
- Por defecto saca dos subtareas, `[DEV] Automation Test` y `[QA] US Test Design`. Para otras, `--subtarea "<summary>"` (se puede repetir). En el markdown sale, por subtarea, el reparto de estados por tecnología. La página de diseño QA de la 27.02.100 está en https://claude.ai/artifact/6yAAqZ3HHP3qNhxqNggudc.
- Consulta Jira real con el token de `.env` y solo lee; no escribe ficheros ni toca Jira.
- Si falla con un error de handshake TLS o timeout contra jira.tid.es, reintenta tal cual: es un corte habitual de la red.
- En Windows, lanza con `PYTHONIOENCODING=utf-8` si la salida sale con caracteres rotos.

## Cómo presentarlo

El script imprime un resumen y la tabla en markdown, ordenada con lo que bloquea primero (subtarea Impeded, Open, In Progress…), después lo cerrado y al final las US sin subtarea.

1. Muestra el resumen (US totales, con y sin subtarea, reparto de estados) y la tabla completa, sin recortar filas.
2. Debajo, destaca en pocas viñetas:
   - Las subtareas en **Impeded** u **Open** cuya US ya está Resolved o Closed: el desarrollo está entregado y faltan sus acceptance tests.
   - Las US **sin la subtarea** agrupadas por plataforma. Si sale alguna US sin ella, ofrece crearla con el mismo resumen y el componente de la US. Excepción: Chromecast no se actualiza (dicho por el usuario el 23/10/2026), así que GO-35827 y cualquier otra US de Chromecast sin la subtarea se dejan así y no se ofrece crearla.
   - Las subtareas sin asignar.
3. Si el usuario pide filtrar (solo una plataforma, solo las que no están cerradas…), filtra la tabla al presentarla; no hace falta tocar el script.

## Página en claude.ai

Desde el 26/11/2026 (pedido del usuario) la página va en gráficos: por cada subtarea ([DEV] Automation Test y [QA] US Test Design, las dos por defecto) una barra apilada por tecnología (Android, iOS, tvOS, Web, BFF, Chromecast) con un tramo por estado, más avisos y una tabla de cifras. Cada tramo, cifra y aviso abre en Jira la búsqueda `key in (...)` de esas subtareas (o de las US, en «US sin la subtarea»); el detalle por US va plegado al final. Una US con varios componentes cuenta en cada tecnología.

Genera la página con `--html <ruta en el scratchpad>.html` y publícala con la herramienta Artifact. La página ya está publicada en https://claude.ai/artifact/EMeppsPUYkH8aGW9jvJ7Us: para actualizarla, regenera el HTML y publícalo pasando esa URL como `url` (léela antes con `action: "read"`), así se conserva el enlace y quien lo tenga compartido ve la versión nueva.

Responde en español, como el resto del repo.
