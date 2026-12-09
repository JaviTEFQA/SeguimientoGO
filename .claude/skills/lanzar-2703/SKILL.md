---
name: lanzar-2703
description: Lanza de una vez, con muy pocos tokens, todas las skills de datos de la 27.03.100 (seguimiento-2703, seguimiento-viernes, us-acceptance-tests, proponer-ejecucion sin asignar y revisar-autoustest) y publica sus cuatro páginas. Úsalo cuando el usuario diga "lanza las skills", "lanza las skills 27.03.100", "lanza todo" o pida todos los datos de la 27.03 a la vez.
---

# Lanzar todas las skills de la 27.03.100

Creado el 08/12/2026 a petición del usuario: «quiero que esto sea de la manera más cómoda, ya que solo escupe datos, y que no consuma casi tokens». Las demás skills siguen valiendo para cuando el usuario pida una sola o algo a medida.

## Pasos

1. Desde la raíz del repo (tarda unos 5 minutos, en segundo plano si quieres):
   ```bash
   PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe scripts/informes_mcp/lanzar_2703.py
   ```
   Lanza en paralelo todos los scripts, reintenta los cortes de jira.tid.es, escribe titulares automáticos y deja todo en `salidas/2703/` (gitignored). No leas los cortes ni reescribas los titulares.

2. **AutoUSTest.** Las lecturas de los comentarios de `[DEV] Automation Test` están guardadas en `salidas/2703/lecturas/` y solo se reutilizan si los comentarios no han cambiado. Si el resumen dice «PENDIENTE DE LEER», lee tú solo esas subtareas (`salidas/2703/autocheck/pendiente_<tec>.json`) con las reglas de `.claude/skills/revisar-autoustest/prompt_lectura.md`, escribe `nueva_<tec>.json` con el mismo formato y lanza `lanzar_2703.py --cerrar`. Usa un agente solo si son muchas (más de unas 15 subtareas en una tecnología).

3. **Publicar.** Una llamada a `publish_files` por página, con la ruta y el slug que imprime el script (no hace falta leer las páginas). El `base_version` es la versión que devolvió la última publicación; si no la tienes, sácala con `get_artifact`. Para las páginas con `read: users`, pasa `shared_live: "users"`. Si la herramienta lo rechaza porque hay invitados de fuera de la organización, repite la misma llamada.

4. **Respuesta.** Pocas líneas: los cuatro enlaces y las cifras del resumen (ejecuciones de hoy frente al día anterior, % Passed por plataforma, la tabla del viernes, US con el check de AutoUSTest mal por tecnología). No crea ejecuciones, no asigna nada en Jira y no revisa sobrantes.

## Solo el seguimiento, cada hora

`lanzar_2703.py --solo seguimiento` saca solo el corte, el diario y GOSPECS y deja la página del seguimiento (unos 2-3 minutos). Desde el 08/12/2026 está programado con CronCreate (`7 8-18 * * 1-5`, de lunes a viernes de 8 a 18) en la sesión de VS Code: solo corre con el ordenador encendido y esa sesión abierta, y caduca a los 30 días. Si se pierde, vuelve a programarlo igual. La versión en la nube (sin el ordenador encendido) depende de que jira.tid.es sea accesible desde fuera.

Páginas:
- Seguimiento: https://claude.ai/artifact/7A9tXdxkZk91KFSH4Ebh3g
- US y subtareas: https://claude.ai/artifact/EMeppsPUYkH8aGW9jvJ7Us
- Propuesta de ejecución: https://claude.ai/artifact/H5uwres1mV3V8UF5Mott6L
- AutoUSTest Done: https://claude.ai/artifact/BnVtKTKcezXLKoSc7v8wg5

Responde en español, como el resto del repo.
