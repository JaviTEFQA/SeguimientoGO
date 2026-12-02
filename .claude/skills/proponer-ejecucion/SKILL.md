---
name: proponer-ejecucion
description: Propuesta de quién ejecuta las User Stories Resolved de la 27.03.100 (o de otra versión o estado). Dice quién tiene la subtarea [QA] US Test Execution de cada US y, para las que no la tienen asignada, propone a alguien según quién hizo el diseño, quién ejecutó esa épica JEFE en versiones anteriores, los responsables R1/R2 y la carga de cada uno. Publica la tabla en claude.ai y, si el usuario la da por buena, asigna las subtareas en Jira. Úsalo cuando el usuario pregunte quién tiene las subtareas de ejecución, pida "propón quién ejecuta", "reparte las ejecuciones", "asigna las [QA] US Test Execution" o una propuesta de asignación por diseño o por histórico.
---

# Propuesta de ejecución de las US

Creado el 30/11/2026 a petición del usuario («de 27.03 las users a resolved... dime quién tiene asignadas las subtareas de ejecución y hazme una propuesta de las que no estén asignadas en función de diseño o ejecución de versiones anteriores de funcionalidad parecida»). El 30/11/2026 había 123 US de la 27.03.100 en Resolved y solo 10 tenían la ejecución asignada.

## Reglas de la propuesta

Las aplica `scripts/informes_mcp/proponer_ejecucion.py`. Para cada US sin dueño en su `[QA] US Test Execution` toma el primer candidato que pueda la plataforma y no pase del tope de carga (`--tope`, 16 por defecto, contando las ejecuciones no cerradas de la versión):

1. **Misma funcionalidad**: quien ya tiene la US hermana en otra plataforma. La funcionalidad es el título sin el prefijo de plataforma.
2. **Diseño**: quien tiene la `[QA] US Test Design` de esa funcionalidad.
3. **Solo esa plataforma**: quien solo hace esa plataforma, por ejemplo Web, empezando por quien menos carga tiene.
4. **Histórico**: quien más ha ejecutado esa épica JEFE en otras versiones (US con `[JEFE-xxx]` en el título).
5. **Responsables**: R1 y R2 de la JEFE en `datos/responsables_jefe_27.02.csv`.
6. **Épica en la versión**: quien más ejecuciones lleva de esa JEFE en la versión.
7. **Por carga**: la persona activa con menos carga que pueda esa plataforma.

- Cada funcionalidad va entera a una persona si puede todas sus plataformas sin pasar del tope. Si nadie puede, se reparte por plataforma.
- Se procesan primero las funcionalidades ya empezadas y las que menos gente puede hacer.
- Si todos los candidatos pasan del tope, se elige al menos cargado y el motivo lo dice.

## Equipo

`scripts/informes_mcp/datos/equipo_qa.json` guarda las restricciones (actualízalo cuando el usuario diga algo nuevo del equipo):
- `plataformas`: las únicas que puede ejecutar. Laura Señoret y Leonardo Larios solo Web (dicho el 30/11/2026).
- `baja`: no se le asigna nada nuevo. Maria Jose Lozano sale del proyecto el 02/12/2026; además tenía diseños `[QA] US Test Design` sin cerrar que hay que reasignar.
- `no_ejecuta`: no hace ejecuciones.
- `alias`: los nombres cortos del CSV de responsables.

## Pasos

Desde la raíz del repo, con el venv y `PYTHONIOENCODING=utf-8`, en el scratchpad (`<scratch>`):

1. **Propuesta** (solo lee Jira):
   ```bash
   .venv/Scripts/python.exe scripts/informes_mcp/proponer_ejecucion.py --version 27.03.100 --estado Resolved --md <scratch>/propuesta.md --json <scratch>/propuesta.json --html <scratch>/propuesta.html
   ```
   Tarda unos minutos porque busca el histórico de cada épica JEFE. Si falla por handshake TLS o timeout contra jira.tid.es, reintenta.

2. **Revisar antes de enseñarla.** Lee el markdown y mira:
   - la carga por persona: nadie muy por encima del resto;
   - las filas con «todos los candidatos pasan del tope», «Por carga» o «Sin candidato»;
   - que nadie de baja ni nadie fuera de su plataforma tenga US.

   Si algo no cuadra, ajusta `propuesta` y `motivo` en el JSON (las columnas «Otras» dan alternativas razonables) y regenera la página.

3. **Publicar.** Publica el HTML con la herramienta Artifact. La primera vez se crea una página nueva; para actualizarla, publica el mismo fichero o pasa su URL como `url` (léela antes con `action: "read"`). Página del 30/11/2026: https://claude.ai/artifact/H5uwres1mV3V8UF5Mott6L.

4. **Respuesta.** Da el enlace y:
   - quién tiene ya asignadas las ejecuciones;
   - la carga por persona con la propuesta;
   - los cambios respecto a la regla pura (por tope o por restricciones del equipo) y los casos dudosos.

   Si el usuario pide la tabla en el chat, dásela completa.

5. **Asignar en Jira, solo si el usuario lo confirma.** Escribe en Jira, así que primero simula:
   ```bash
   .venv/Scripts/python.exe scripts/informes_mcp/proponer_ejecucion.py --asignar <scratch>/propuesta.json
   .venv/Scripts/python.exe scripts/informes_mcp/proponer_ejecucion.py --asignar <scratch>/propuesta.json --si
   ```
   - Asigna la `[QA] US Test Execution` de cada fila propuesta. Busca al usuario de Jira por su nombre visible y salta la persona si no hay un único usuario con ese nombre.
   - No toca las subtareas que ya tengan assignee.
   - Di cuántas ha asignado por persona y cuáles ha saltado.

## Notas

- Las US de Chromecast tienen ejecución, aunque sin label de campaña.
- El histórico solo encuentra US cuyo título lleva la épica (`[JEFE-xxx]`). Las funcionalidades sin épica, como consumerKey o Imágenes, se proponen por diseño o por carga.
- Si el usuario cambia algo a mano («Laura y Leo solo Web», «X ya no está»), guárdalo en `equipo_qa.json` y vuelve a lanzar la propuesta en vez de editar la tabla.

Responde en español, como el resto del repo.
