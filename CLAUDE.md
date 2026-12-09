# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Idioma

El código, los comentarios, la salida por consola y la documentación están en español. Mantén ese idioma al añadir código o documentación.

## Qué hay

El repo solo contiene lo que usan las skills de `.claude/skills/` (limpieza del 19/10/2026; lo retirado está en `C:\Users\JMARTIN\Documents\SeguimientoGO_retirado_20261019` y en `SeguimientoGO_backup_20261019.zip`):

- `seguimiento-2703` → `scripts/informes_mcp/seguimiento_versiones.py`, `seguimiento_diario.py`, `seguimiento_versiones_html.py` (ámbitos `*2703`) y `seguimiento_gospecs.py`. Desde el 03/12/2026 solo saca datos; `crear_ejecuciones_faltantes.py` (crear ejecuciones y listar sobrantes) se lanza solo si el usuario lo pide aparte.
- `us-acceptance-tests` → `scripts/informes_mcp/us_acceptance_tests.py` (27.03.100 por defecto desde el 26/11/2026).
- `regresion-movil-2611` → `scripts/informes_mcp/regresion_movil.py` (RFA_26.11.100_Android/iOS/tvOS, desde el 19/11/2026 también PC con RFA_26.11.100_Web + _Web_Aut en Passed, y bugs con fix 26.11.100; creado el 10/11/2026).
- `revisar-autoustest` → `scripts/informes_mcp/revisar_autoustest.py` (`volcar` y `cruzar`): check AutoUSTest Done frente al comentario de la `[DEV] Automation Test` de cada US en Resolved/Closed; la lectura de los comentarios la hacen agentes con `prompt_lectura.md` del skill (creado el 27/11/2026).
- `proponer-ejecucion` → `scripts/informes_mcp/proponer_ejecucion.py`: quién tiene la `[QA] US Test Execution` de las US Resolved y propuesta para las que no (diseño, histórico de la épica JEFE, R1/R2, carga); restricciones del equipo en `scripts/informes_mcp/datos/equipo_qa.json`; `--asignar` escribe en Jira (creado el 30/11/2026).
- `seguimiento-viernes` → `scripts/informes_mcp/seguimiento_viernes.py`: por dispositivo, US de la versión (total y Resolved + Closed) y ejecuciones `CC_<versión>_<Dispositivo>` (total, Passed y Passed + Impeded + Failed) (creado el 04/12/2026).

- `lanzar-2703` → `scripts/informes_mcp/lanzar_2703.py`: lanza a la vez todas las de datos de la 27.03.100 (seguimiento-2703, viernes, us-acceptance-tests, proponer-ejecucion sin asignar y revisar-autoustest), con titulares automáticos y la caché de lecturas de AutoUSTest en `salidas/2703/` (gitignored). Es lo que se usa con «lanza las skills» (creado el 08/12/2026 para gastar pocos tokens).

El skill `regresion-2610` se retiró el 04/11/2026 (copia en `C:\Users\JMARTIN\Documents\SeguimientoGO_retirado_20261104`); sus scripts (`scripts/informes_mcp/regresion_pc/`) se borraron del repo el 09/12/2026 y siguen en el historial de git.

El skill `seguimiento-2611` se retiró el 26/11/2026 (copia en `C:\Users\JMARTIN\Documents\SeguimientoGO_retirado_20261126`); sus scripts siguen porque los usa `seguimiento-2703`.

Cada `SKILL.md` describe los pasos; síguelos en vez de improvisar.

## Comandos

```bash
.venv\Scripts\activate
pip install -r requirements.txt
```

Lanza los scripts desde la raíz con `PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe ...` (la consola de Windows es cp1252 y la salida lleva caracteres que no caben).

No hay tests ni linter. Los scripts consultan Jira real (y algunos escriben: `crear_ejecuciones_faltantes.py --crear`, `proponer_ejecucion.py --asignar ... --si`); para validar un cambio usa `python -m py_compile <ficheros>` en vez de lanzarlos. Si falla por handshake TLS o timeout contra jira.tid.es, es un corte habitual: `jira_search` ya reintenta cada petición; si aun así falla, relanza.

## Credenciales

`JIRA_TOKEN` se lee de `.env` (gitignored) con un parser inline al principio de `jira_tc_report.py`. Las variables de entorno ya definidas tienen prioridad. Nunca escribas tokens en el código.

## Arquitectura

- `jira_tc_report.py` es el módulo de conexión que importan todos los scripts: `jira_search` (paginada, sin tope salvo `max_results`, con `expand` opcional, una sesión HTTP por proceso y reintentos ante cortes), `JIRA_BASE_URL`, `SSL_VERIFY`, `get_headers`, `extract_sprint_name`. No lo borres. El informe HTML suelto de TCs por US se retiró el 09/12/2026.
- `scripts/informes_mcp/refrescar_datos.py` tiene solo los helpers comunes: `test_cases` (enlace Tests en los dos sentidos), `tc_cerrado`, `subtareas_qa`, `trozos`, `nombre`.
- `scripts/informes_mcp/seguimiento_diario.py` aporta `buscar` (atajo de `jira_search` con `expand`), `tabla`, `corto` y `TIPOS_BUG`.
- Los scripts añaden la raíz y su carpeta a `sys.path` para importarse entre sí.

### Versiones y labels

`jira_tc_labels_by_version.json` guarda `{versión: {android|ios|tvos|pc|gobff: label}}`, con la convención `CC_<versión>_<Android|iOS|tvOS|Web|BFF>` (`pc` → `Web`, `gobff` → `BFF`). Para un ciclo nuevo, añade su clave.

### Ejecuciones automatizadas

`crear_ejecuciones_faltantes.py` no crea ejecución de Android/iOS/tvOS a los TCs automatizados en esa plataforma (label `AUTO_ACCEPTANCE_<plataforma>` o la plataforma en AutoUSTest Done) salvo que sean End2End o Integration (Test Scope); las de Integration nunca se borran.

## Campos personalizados de Jira (instancia `jira.tid.es`)

| Campo | Id | Uso |
|---|---|---|
| Sprint | `customfield_11000` | String legado; se parsea con regex `name=...` |
| Epic Link | `customfield_11600` | Agrupar por épica |
| Test Scope | `customfield_10163` | Multi-select (System, End2End…) |
| AutoUSTest Done | `customfield_33700` | Multicheckbox: CORE, Mobile Android, Mobile iOS, PC Client, tvOS |
| Automation Done | `customfield_30800` | Multicheckbox (Mobile_Android, Mobile_iOS, PC Client…) |
