---
name: regresion-movil-2611
description: Regresión móvil de la 26.11.100 publicada en claude.ai, con una pestaña por plataforma (Android, iOS y tvOS). Cada una tiene un rosco de las ejecuciones RFA_26.11.100_<plataforma> por estado, en el que cada estado abre su búsqueda en Jira, y dos tablas de Bugs y Sub-Bugs con fix version 26.11.100, una con los que no están en Resolved ni Closed y otra con los que están en Resolved. Úsalo cuando el usuario pida "la regresión móvil", "las RFA de Android, iOS y tvOS", "el rosco de la regresión" o "actualiza la regresión de la 26.11".
---

# Regresión móvil 26.11.100

Página publicada: https://claude.ai/artifact/BeVCXMwYbp9HZVrXwhkCZ4. Cada ejecución del skill la actualiza en el mismo enlace.

## Pasos

Trabaja en el scratchpad de la sesión (`<scratch>` abajo). Desde la raíz del repo, con el venv:

1. **Datos y página.**
   ```bash
   PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe scripts/informes_mcp/regresion_movil.py --html <scratch>/regresion_movil_26.11.100.html
   ```
   - Solo lee Jira (token de `.env`). Si falla por handshake TLS o timeout contra jira.tid.es, reintenta tal cual.
   - Por plataforma (Android, iOS, tvOS y PC) saca:
     - Las ejecuciones con label `RFA_26.11.100_Android`, `RFA_26.11.100_iOS` y `RFA_26.11.100_tvOS`, por estado.
     - En PC (añadido el 19/11/2026), las subtareas de los TCs de regresión de PC Client no cerrados (`issueFunction in subtasksOf(... Regression in (regression) AND affectedVersion = "PC Client")`) con label `RFA_26.11.100_Web`, más las `RFA_26.11.100_Web_Aut` en Passed (`JQL_RFA_PC` en el script).
     - Los Bugs y Sub-Bugs (`TIPOS_BUG`) con `fixVersion = 26.11.100` y el componente de la plataforma (`Mobile Android`, `Mobile iOS`, `tvOS`, `PC Client`). Una tabla tiene los que no están en Resolved ni Closed, ordenados por prioridad. La otra tiene los que están en Resolved, primero los más recientes. Un bug con dos componentes (p. ej. `Mobile iOS,tvOS`) sale en las dos pestañas.
   - En el rosco, cada segmento y cada fila de la leyenda abren en Jira la búsqueda `labels = "<label>" AND status = "<estado>"`, y el nombre del label abre todas las ejecuciones. Cada tabla tiene un enlace «Abrir en Jira» con su JQL.
   - Cuenta todas las ejecuciones con el label, como Jira. A diferencia del seguimiento, no quita los TCs cerrados, para que el número coincida con la búsqueda que abre cada segmento.
   - Para otra versión: `--version <versión>` (los labels siguen el formato `RFA_<versión>_<Android|iOS|tvOS>`).

2. **Publicar.** Con la herramienta Artifact, lee primero la página (`action: "read"` con la URL de arriba) y publica el HTML pasando esa URL como `url` para conservar el enlace. No pases `icon`.

3. **Respuesta.** Da el enlace y, en pocas líneas, cuántas RFA hay por plataforma y en qué estado, los bugs sin resolver (sobre todo Blocker/Critical o sin asignar) y los Resolved pendientes de verificar. Si ha habido un corte anterior en la sesión, di qué ha cambiado. Si el usuario pide las tablas en el chat, copia las de la salida por consola.

Responde en español, como el resto del repo.
