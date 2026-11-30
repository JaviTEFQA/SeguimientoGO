---
name: revisar-autoustest
description: Revisa si el check AutoUSTest Done de los TCs cuadra con lo que dice el comentario de la subtarea [DEV] Automation Test de cada User Story de la 27.03.100 (o de otra versión) en Resolved o Closed, y publica en claude.ai el listado de US con el check mal por tecnología y persona, con los TCs parciales y las subtareas sin comentario. Úsalo cuando el usuario diga que hay TCs mal marcados, pida "revisa el AutoUSTest Done", "los checks de automatización", "qué TCs están cubiertos al 100 %" o "actualiza la revisión de AutoUSTest".
---

# AutoUSTest Done frente al comentario de la [DEV] Automation Test

Página publicada: https://claude.ai/artifact/BnVtKTKcezXLKoSc7v8wg5. Cada ejecución del skill la actualiza en el mismo enlace.

Pedido del usuario el 27/11/2026: en las US de tecnología con la subtarea `[DEV] Automation Test` en Resolved o Closed, el desarrollador explica en sus comentarios qué TCs quedan cubiertos por la automatización. El check de AutoUSTest Done (`customfield_33700`) de la tecnología de la US va **solo** en los TCs que el comentario da por cubiertos al 100 %. Un TC con cobertura parcial (un Test Data, un paso o una parte E2E sin automatizar) no lleva el check. El listado dice qué US están mal, agrupadas por tecnología y con la persona; también las que tienen parciales y las que no tienen comentario en la subtarea.

| Tecnología | Componente de la US | Opción de AutoUSTest Done |
|---|---|---|
| Android | Mobile Android | Mobile Android |
| iOS | Mobile iOS | Mobile iOS |
| tvOS | tvOS | tvOS |
| PC | PC Client | PC Client |

## Pasos

Trabaja en `<scratch>/autocheck` (el scratchpad de la sesión). Desde la raíz del repo, con el venv y `PYTHONIOENCODING=utf-8`:

1. **Volcar** (solo lee Jira):
   ```bash
   .venv/Scripts/python.exe scripts/informes_mcp/revisar_autoustest.py volcar --version 27.03.100 --dir <scratch>/autocheck
   ```
   Deja `datos.json` y un `entrada_<android|ios|tvos|pc>.json` por tecnología, con los comentarios y la descripción de cada subtarea y los TCs de la US (enlace Tests en los dos sentidos). Dice cuántos caracteres de comentarios hay por tecnología. Si falla por handshake TLS o timeout contra jira.tid.es, reintenta.

2. **Leer los comentarios.** Hay que leerlos de verdad: son texto libre con formatos muy distintos (tablas Covered/Partial, listas de números abreviados como «78748, 78749», «Ningún TC se marca», actualizaciones posteriores que corrigen las anteriores). No uses expresiones regulares.
   - Para cada tecnología con muchos comentarios (el 27/11/2026: Android ~120.000 caracteres, iOS ~95.000, tvOS ~80.000), lanza un agente `general-purpose` en paralelo con el encargo de [prompt_lectura.md](prompt_lectura.md), cambiando `{TEC}`, `{ENTRADA}` y `{SALIDA}` (`<scratch>/autocheck/salida_<tec>.json`).
   - Las tecnologías con pocas US (PC tenía 4) léelas tú y escribe `salida_pc.json` con el mismo formato.
   - Si el usuario pide repetir solo porque hay comentarios nuevos, no relances todo: en `datos.json` mira los comentarios con fecha posterior a la lectura anterior, relee solo esas subtareas y corrige sus entradas en `salida_<tec>.json` (cada entrada va por la clave de la subtarea, `at`).

3. **Cruzar y generar la página:**
   ```bash
   .venv/Scripts/python.exe scripts/informes_mcp/revisar_autoustest.py cruzar --dir <scratch>/autocheck --html <scratch>/autocheck/autoustest_27.03.100.html
   ```
   Por cada subtarea compara lo leído con el check de la opción de su tecnología:
   - **Falta el check**: el comentario lo da por cubierto al 100 % y no lo tiene. Si el TC tiene el label `AUTO_ACCEPTANCE_<plataforma>` pero no el check, lo avisa (pasó en GOMOBILE-61324).
   - **Sobra el check**: el comentario lo da por parcial o no cubierto y lo tiene.
   - **Parciales**: los TCs que el comentario da por incompletos, con lo que falta (en la página, al pasar el ratón). Las US con parciales y el check bien puesto no salen en la página, solo se cuentan (pedido del usuario el 29/11/2026: «solo publica lo que hay que editar porque no está bien»); en el markdown siguen saliendo.
   - **Sin comentario**: la subtarea no tiene comentarios ni descripción, así que no se puede contrastar (pedido del usuario: indicarlo también).
   - La persona es el assignee de la subtarea; si está sin asignar, el de la US.

   Imprime el listado en markdown y deja `resultado.json`. Las notas de la lectura (dudas) salen debajo de cada tecnología.

4. **Publicar.** Con la herramienta Artifact, lee primero la página (`action: "read"` con la URL de arriba) y publica el HTML pasando esa URL como `url`. No pases `icon`. En la página cada TC enlaza a su ficha de Jira y cada grupo tiene «abrir todos» con la búsqueda `key in (...)` (pedido del usuario).

5. **Respuesta.** Da el enlace y el listado por tecnología: US con el check mal (persona, TCs a los que falta y a los que sobra), las que tienen parciales y las que no tienen comentario. Añade aparte los casos dudosos que dejen las notas: contradicciones entre US que comparten TCs, tests «pendientes de PR», TCs que una actualización marca sin decir que esté cubierta la parte que antes quedaba para QA. Si es una repetición, di qué ha cambiado respecto a la anterior.

## Notas

- Solo lee Jira. Si el usuario pide corregir los checks, confírmalo antes y hazlo TC a TC sobre `customfield_33700`, sin tocar las opciones de las otras tecnologías.
- Chromecast y BFF no tienen opción propia en AutoUSTest Done y no entran.
- Una US puede tener dos subtareas `[DEV] Automation Test` (clones, p. ej. GOMOBILE-62930); salen las dos.
- Primera ejecución, 27/11/2026: 123 US revisadas; 33 con el check mal (8 Android, 13 iOS, 12 tvOS) y 17 sin comentario.

Responde en español, como el resto del repo.
