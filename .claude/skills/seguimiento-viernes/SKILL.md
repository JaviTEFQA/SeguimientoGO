---
name: seguimiento-viernes
description: Seguimiento de los viernes de la 27.03.100 (o de otra versión), por dispositivo (Android, iOS, tvOS, Web, BFF y Chromecast). Da las User Stories totales y las que están en Resolved + Closed, y de los TCs con el label CC_<versión>_<Dispositivo> el total, los Passed y los Passed + Impeded + Failed. Úsalo cuando el usuario pida "el seguimiento del viernes", "las cifras del viernes", "seguimiento viernes" o US y TCs por dispositivo de la versión.
---

# Seguimiento del viernes

Creado el 04/12/2026 a petición del usuario. Saca una sola tabla por dispositivo:

- **US total** y **US Resolved + Closed**: User Stories de la versión en GO y GOMOBILE. El dispositivo sale del componente de la US (Mobile Android, Mobile iOS, tvOS, PC Client → Web, GoBFF → BFF, Chromecast), y una US con varios componentes cuenta en cada dispositivo.
- **TCs total**, **Passed** y **Passed + Impeded + Failed**: ejecuciones con el label de campaña `CC_<versión>_<Android|iOS|tvOS|Web|BFF>`, sacado de `jira_tc_labels_by_version.json`. Hay una por TC y plataforma; si algún TC tiene más de una, el script avisa. Las ejecuciones de TCs cerrados no cuentan, igual que en el resto del seguimiento. Chromecast no tiene label de campaña y sale con «—».

## Cómo ejecutarlo

Desde la raíz del repo:

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe scripts/informes_mcp/seguimiento_viernes.py
```

- Por defecto usa la **27.03.100**. Para otra versión: `--version <versión>`. La versión tiene que tener sus labels en `jira_tc_labels_by_version.json`.
- Solo lee Jira y no escribe ficheros.
- Si falla por handshake TLS o timeout contra jira.tid.es, reintenta tal cual.

## Cómo presentarlo

1. Muestra la tabla tal cual sale, con los enlaces. Cada cifra abre su búsqueda en Jira. Los enlaces de TCs incluyen las ejecuciones de TCs cerrados, que el recuento excluye, así que en Jira puede salir alguna más.
2. Debajo pon los avisos que haya impreso el script (TCs con varias ejecuciones o estados no esperados) y una o dos líneas con lo más llamativo, por ejemplo qué dispositivo va más retrasado en Passed.
3. No publiques página salvo que el usuario la pida.

Responde en español, como el resto del repo.
