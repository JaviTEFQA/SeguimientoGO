# SeguimientoGO

Informes de seguimiento QA a partir de Jira (`jira.tid.es`), pensados para lanzarse como skills de Claude Code.
Las credenciales se leen de `.env` (nunca del código).

## Skills

Las instrucciones de cada una están en `.claude/skills/<skill>/SKILL.md`; el reparto de scripts por skill, en `CLAUDE.md`.

| Skill | Qué hace |
|---|---|
| `lanzar-2703` | Lanza a la vez todas las de datos de la 27.03.100 y deja sus páginas en `salidas/2703/`. |
| `seguimiento-2703` | Seguimiento de la 27.03.100 por plataforma, ejecuciones diarias y GOSPECS. |
| `seguimiento-viernes` | US y ejecuciones de campaña por dispositivo. |
| `us-acceptance-tests` | Estado de las US y de sus subtareas `[DEV] Automation Test` y `[QA] US Test Design`. |
| `proponer-ejecucion` | Quién ejecuta las US Resolved y propuesta para las que no tienen dueño. |
| `revisar-autoustest` | Check AutoUSTest Done frente al comentario de la `[DEV] Automation Test`. |
| `regresion-movil-2611` | Regresión móvil (y PC) de la 26.11.100. |

## Configuración

`.env` en la raíz:

```env
JIRA_TOKEN=tu_token_personal_de_jira
```

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Estructura

```
SeguimientoGO/
├── .claude/skills/                  # Las skills
├── jira_tc_report.py                # Conexión a Jira (token, jira_search, cabeceras)
├── jira_tc_labels_by_version.json   # Labels de campaña por versión y plataforma
├── requirements.txt
└── scripts/informes_mcp/
    ├── refrescar_datos.py           # Helpers comunes (TCs de una US, subtareas QA, troceo de claves)
    ├── lanzar_2703.py               # Lanza todo lo de la 27.03.100 en paralelo
    ├── seguimiento_diario.py        # Ejecuciones diarias por persona y plataforma
    ├── seguimiento_versiones.py     # US abiertas, bugs en Resolved y diseño pendiente por plataforma
    ├── seguimiento_versiones_html.py
    ├── seguimiento_gospecs.py
    ├── seguimiento_viernes.py
    ├── us_acceptance_tests.py
    ├── proponer_ejecucion.py
    ├── revisar_autoustest.py
    ├── regresion_movil.py
    ├── crear_ejecuciones_faltantes.py   # Solo a petición: crea en Jira
    └── datos/                       # Equipo QA, responsables JEFE y ejemplo de titulares
```
