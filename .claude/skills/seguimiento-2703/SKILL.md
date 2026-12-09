---
name: seguimiento-2703
description: Seguimiento de la 27.03.100 publicado en claude.ai, con una pestaña de GOSPECS. Solo saca datos (no crea ejecuciones ni revisa sobrantes). Tiene ejecuciones diarias, una pestaña por plataforma (Android, iOS, PC + BFF, tvOS y Chromecast) con US abiertas, ejecuciones, bugs en Resolved, diseño pendiente y titulares, y la pestaña GOSPECS con el estado de su [TPM] US Specification y, por tecnología, el de la US, su [QA] US Test Design (con quién lo tiene) y su [DEV] Automation Test. Úsalo cuando el usuario pida "el seguimiento de la 27.03", "actualiza la 27.03", "actualiza datos", "las GOSPECS de la 27.03" o el estado de la especificación, el diseño o los acceptance tests de esa versión.
---

# Seguimiento 27.03.100

Página publicada: https://claude.ai/artifact/7A9tXdxkZk91KFSH4Ebh3g. Cada ejecución del skill la actualiza en el mismo enlace.

Versión 27.03.100, ámbitos `*2703` y pestaña GOSPECS (pedido del usuario el 04/11/2026). Los labels de campaña son `CC_27.03.100_<Android|iOS|tvOS|Web|BFF>` (en `jira_tc_labels_by_version.json`). Hasta el 26/11/2026 había un skill gemelo para la 26.11.100 (`seguimiento-2611`), retirado a petición del usuario; copia en `C:\Users\JMARTIN\Documents\SeguimientoGO_retirado_20261126`.

## Pasos

Trabaja en el scratchpad de la sesión (`<scratch>`). Desde la raíz del repo, con el venv y `PYTHONIOENCODING=utf-8`:

Desde el 03/12/2026 el skill solo saca datos (pedido del usuario: «quita de la skill el chequeo de los tcs creados y de los que sobran, limítame a escupirme los datos»). No lances `crear_ejecuciones_faltantes.py` ni hables de ejecuciones creadas o sobrantes salvo que el usuario lo pida aparte (ver Notas).

1. **Datos** (solo leen de Jira):
   ```bash
   .venv/Scripts/python.exe scripts/informes_mcp/seguimiento_versiones.py android2703 ios2703 pcbff2703 tvos2703 chromecast2703 > <scratch>/corte_2703.md
   .venv/Scripts/python.exe scripts/informes_mcp/seguimiento_diario.py --version 27.03.100 --labels CC_27.03.100_Android CC_27.03.100_iOS CC_27.03.100_tvOS CC_27.03.100_Web CC_27.03.100_BFF --solo-ejecuciones > <scratch>/diario_2703.md
   .venv/Scripts/python.exe scripts/informes_mcp/seguimiento_gospecs.py --version 27.03.100 --responsables scripts/informes_mcp/datos/responsables_jefe_27.02.csv --fragmento <scratch>/gospecs_2703.html > <scratch>/gospecs_2703.md
   ```
   El diario es lo mismo que «actualiza datos»: hoy por persona frente al día laborable anterior a la misma hora, totales de campaña por persona con su delta y desglose por label. El dueño de una ejecución sin assignee se hereda de la subtarea `[QA] US Test Execution` de su US. Si falla por handshake TLS o timeout contra jira.tid.es, reintenta tal cual.

2. **Titulares.** Lee los cortes (sobre todo el bloque «D. Cifras» de cada plataforma, las tablas 1, 2 y 2b del diario y las cifras del principio de `gospecs_2703.md`) y escribe `<scratch>/titulares_2703.json` con este formato (ejemplo real en `scripts/informes_mcp/datos/titulares_26.11.100_ejemplo.json`):
   ```json
   {"global": ["..."], "plataformas": {"diario": ["..."], "android": ["..."], "ios": [], "pc": [], "tvos": [], "chromecast": [], "gospecs": []}, "notas": {"pc": "..."}}
   ```
   - Las claves son `diario` (pestaña de ejecuciones diarias), `android`, `ios`, `pc`, `tvos`, `chromecast` y `gospecs`. `notas` va debajo de la tabla de bugs de esa plataforma y es opcional.
   - En `diario`: el pulso de hoy frente a ayer a la misma hora, quién ha ejecutado y quién no (con su última ejecución), los Failed/Impeded del día agrupados si caen en el mismo bloque, la cola sin asignar y algún logro real con nombre.
   - Formato «registro A»: cada titular empieza con dos cifras reales que se contradicen, en `<b>…</b>`, seguidas de una frase corta. El remate apunta al sistema o a la cola, nunca a una persona.
   - `global` recoge lo que afecta a varias plataformas.
   - Usa solo cifras del corte; no inventes ni arrastres las del ejemplo.

3. **Página.**
   ```bash
   .venv/Scripts/python.exe scripts/informes_mcp/seguimiento_versiones_html.py <scratch>/corte_2703.md <scratch>/seguimiento_27.03.100.html <scratch>/titulares_2703.json --diario <scratch>/diario_2703.md --version 27.03.100 --gospecs <scratch>/gospecs_2703.html
   ```
   - La pestaña «Ejecuciones diarias» sale la primera y abierta por defecto.
   - La tabla 2b del diario (por plataforma, ejecuciones de hoy y de campaña) lleva al final «Bugs abiertos (total)»: todos los Bugs y Sub-Bugs abiertos en la plataforma, estén en el estado que estén (sub-bugs de sus US de la versión, con fixVersion de la versión y su componente, o detectados por sus ejecuciones de campaña), con enlace a Jira (pedido del usuario el 09/12/2026).
   - Al final de la pestaña «Ejecuciones diarias» va el gráfico «Bugs y Sub-Bugs abiertos por persona» (sección 2c del diario): esos mismos bugs por quién los abrió (reporter), en barras apiladas por estado actual con un color fijo por estado, el total al final de la barra (enlace a Jira) y la tabla en «Ver la tabla» (pedido del usuario el 09/12/2026).
   - En cada plataforma hay una sola tabla de US, «User Stories» (sección A del corte): primero las no cerradas y al final las Closed (pedido del usuario el 09/12/2026; sustituye a la antigua «Avance de todas las User Stories»). Lleva la columna «Automation Test» con la subtarea `[DEV] Automation Test` de la US y su estado (pedido del usuario el 26/11/2026). Se ordena por el estado de la US (Resolved primero, Closed al final) y, dentro de cada estado, por el de la Automation Test: Closed, Resolved, Code Review, In Progress, Open, Impeded y sin subtarea.
   - Los porcentajes de cada plataforma (tarjeta y línea «TCs con ejecución» del bloque D) cuentan todas las US de la versión, cerradas incluidas, y solo los TCs con ejecución, por su última ejecución (pedido del usuario el 22/10/2026). Las ejecuciones con label de la versión de TCs que ya no cuelgan de ninguna US de la versión no cuentan. En los titulares usa esas cifras.
   - «% P + auto» (línea «Todos los TCs» del bloque D y debajo del % en la tarjeta): todos los TCs de todas las US, contando como Passed los que no tienen ejecución y están automatizados en la plataforma de la US y no son End2End ni Integration (la misma regla que `crear_ejecuciones_faltantes.py`); la misma línea da los que quedan sin ejecución ni automatizar.
   - En la tabla «User Stories» las cifras son clicables (pedido del usuario el 19/10/2026): TCs abre los TCs de la US en Jira; P, F, I y Pe la última ejecución de cada TC en ese estado; Sin eje. los TCs sin ejecución. Si muestras las tablas en el chat, quita los enlaces y deja solo la cifra.

4. **Publicar.** Con la herramienta Artifact, lee primero la página (`action: "read"` con la URL de arriba) y publica el HTML pasando esa URL como `url`. No pases `icon`.

5. **Respuesta.** Da el enlace y, en pocas líneas, las cifras y qué ha cambiado desde el corte anterior (ejecuciones, US cerradas, bugs en Resolved, diseño, [TPM] y Automation Test). Nada de ejecuciones creadas ni sobrantes. Si el usuario pide las tablas en el chat, muéstralas completas por plataforma.

## Pestaña GOSPECS

Es una única tabla (formato pedido por el usuario el 04/11/2026; no añadas avisos ni tablas aparte):
- Una fila por GOSPECS con fixVersion 27.03.100. La primera columna tiene el id del GOSPECS, su título y el estado de su `[TPM] US Specification` con quién la tiene. Si hay copias «CLONE - …», manda la original.
- Luego van Android, iOS, tvOS, PC y Chromecast, por ese orden. Cada una tiene dos subcolumnas: el estado de `[QA] US Test Design` con quién lo tiene, y el de `[DEV] Automation Test`. Salen de las US de GO/GOMOBILE de la 27.03.100 que cuelgan del GOSPECS con un enlace Depends, según su componente. PC junta PC Client y GoBFF, y en la celda se distinguen como Web y BFF.
- Debajo de la `[TPM]` va la épica JEFE del GOSPECS con su responsable 1 y 2 (pedido del usuario el 04/11/2026). La épica sale del enlace Mention o del `[JEFE-xxx]` del título. Los responsables salen de `scripts/informes_mcp/datos/responsables_jefe_27.02.csv`, que es una copia del Excel del usuario `epicas_JEFE_27.02.xlsx` (OneDrive de Telefónica, columnas Jira, Responsable y Responsable 2), pasada de una captura del 04/11/2026. Si el usuario cambia el reparto o pasa uno nuevo, actualiza el CSV; `--responsables` acepta también el `.xlsx`.
- Las filas se ordenan por el estado de la `[TPM] US Specification`: Closed, Resolved, Reopened, Impeded, el resto de estados, luego las que no tienen la subtarea y al final las US sin GOSPECS (pedido del usuario el 04/11/2026).
- Encima de la tabla hay botones para filtrar por la `[TPM]`: todas, con `[TPM]`, cada estado, sin `[TPM]` y US sin GOSPECS. Debajo hay desplegables por columna (pedido del usuario el 04/11/2026): Responsable 1, Responsable 2 y el estado del diseño QA en cada tecnología. El diseño puede filtrarse también por «Sin US», «Sin subtarea» u «Otra versión». Todos los filtros se combinan entre sí, hay un botón «Quitar filtros» y se ve cuántas filas quedan.
- En cada US de tecnología sale también el estado de la propia US («US <estado>», debajo del sprint).
- Encima de los estados de cada US va su sprint, el último de `customfield_11000`, o «sin sprint» si no tiene. Si un GOSPECS no tiene US de una tecnología, sale un aspa roja (✗) en sus dos subcolumnas.
- Cada estado enlaza a su subtarea y al pasar el ratón se ve la US.
- Las US enlazadas con otra fixVersion también salen (pedido del usuario el 04/11/2026; por ejemplo, el Web de GOSPECS-3926 se cerró en la 26.10.100). Llevan «Fix <versión>» y el estado de la US en lugar del diseño y el AT, y no cuentan en los avisos. El aspa roja sale solo cuando no hay ninguna US de esa tecnología. Al final de la tabla, en un grupo aparte, van las US de la 27.03.100 que no cuelgan de ningún GOSPECS de la versión.
- Los avisos (especificación TPM cerrada con el diseño QA en Open, diseño QA sin asignar, US entregadas con AT sin cerrar, GOSPECS sin `[TPM]` o sin US) solo salen en `gospecs_2703.md`, para los titulares de la pestaña.
- `seguimiento_gospecs.py --html <ruta>` saca la misma tabla como página suelta.

## Notas

- «PC» es PC Client + GoBFF (ámbito `pcbff2703`).
- La 27.03 es casi toda de móvil: el 04/11/2026 había 54 US de Android, 52 de iOS, 46 de tvOS, 16 de Chromecast y 6 de PC + BFF.
- Los TCs cerrados (Closed, Deprecated, Obsolete…) y sus ejecuciones no cuentan en ningún lado (pedido del usuario el 05/11/2026; `test_cases(f, sin_cerrados=True)` y `tc_cerrado` de `refrescar_datos.py`).
- Chromecast no tiene label de campaña: sale con US, bugs y diseño, sin ejecuciones.
- El diseño pendiente no cuenta las subtareas `[QA] US Test Design` en Resolved. La tabla de diseño pendiente lleva el GOSPECS del que cuelga la US y el estado de su `[TPM] US Specification` (pedido del usuario el 20/10/2026). Especificación Closed con diseño QA parado es lo que hay que señalar.
- La página la comparte el usuario desde su menú Share; Claude no puede cambiar eso.
- Crear ejecuciones y revisar sobrantes, solo si el usuario lo pide aparte (fue el paso 0 del skill hasta el 03/12/2026): `crear_ejecuciones_faltantes.py --version 27.03.100 --automation-cerrada` (con `--crear` para crearlas; nunca sin `--automation-cerrada`). Sin `--crear` solo lista: «A crear», «Sobran» y «Esperan a que se cierre su [DEV] Automation Test». No crea a TCs automatizados en esa plataforma (label `AUTO_ACCEPTANCE_<plataforma>` o AutoUSTest Done) salvo End2End o Integration. Para borrar sobrantes, criterio en la memoria `sobrantes-sin-integration` y confirmación del usuario.

Responde en español, como el resto del repo.
