Tarea de extracción (solo lectura, no toques Jira ni el repo). Responde en español.

Fichero de entrada: {ENTRADA}
Es una lista de User Stories de Jira de la tecnología {TEC}. Cada una trae su subtarea "[DEV] Automation Test" (`at`, en Resolved o Closed), la descripción y los comentarios de esa subtarea (`comentarios`, con autor, fecha y texto en wiki de Jira), y los Test Cases enlazados a la US (`tcs`: {clave MULTISTC: título}).

Para cada US, lee TODOS los comentarios (y la descripción si la hay) y decide qué dice el desarrollador de la cobertura automática de cada TC en {TEC}:
- `completos`: TCs que el comentario da por cubiertos al 100 % (p. ej. "Covered", "cubierto", "AutoUSTest Done marcado", "All N linked Test Cases have an automated test").
- `parciales`: TCs con cobertura incompleta (p. ej. "Partial", "parcial", "cubierto salvo…", "Test Data X sin automatizar", "pendiente para QA (E2E): …" sobre parte del TC). Indica en una frase corta qué falta.
- `no_cubiertos`: TCs que el comentario dice expresamente que no se automatizan (manual, E2E para QA, sin test, pendiente de TPM…).
- TCs del enlace que el comentario no menciona: no los pongas en ninguna lista.

Reglas:
- Los números abreviados ("78748, 78749" o "78750 / 78751") son MULTISTC-78748 etc. Devuelve siempre la clave completa MULTISTC-NNNNN.
- Si hay varios comentarios, el más reciente manda sobre lo anterior para el mismo TC (una actualización puede pasar un TC de parcial a completo o al revés).
- Muchos comentarios hablan de varias plataformas a la vez (p. ej. "iOS: 72100, 78062…; tvOS: 72100…"). Quédate solo con lo que dice de {TEC}. Si un TC está cubierto en otra plataforma pero no en {TEC}, no lo pongas en completos.
- Un TC que tiene parte cubierta y parte "pendiente para QA/E2E" o con algún Test Data sin cubrir es PARCIAL, no completo.
- Si el comentario dice que el TC queda cubierto aunque mencione que además QA hará un E2E complementario, sin decir que falte nada del TC, es completo. Si dudas, ponlo en parciales y explica la duda en `nota`.
- Incluye en las listas también TCs mencionados que no estén en `tcs` (márcalos con nota "no enlazado a la US").
- Si no hay comentarios o el comentario no dice nada de cobertura por TC, deja las listas vacías y explica en `resumen`.
- No inventes: cada TC que pongas tiene que estar dicho en el texto.

Escribe el resultado como JSON en {SALIDA} con este formato, una entrada por subtarea del fichero de entrada (todas, también las que no tengan nada; si una US aparece dos veces con subtareas distintas, una entrada por cada una):
[{"us": "GOMOBILE-…", "at": "GOMOBILE-…", "completos": ["MULTISTC-…"], "parciales": [{"tc": "MULTISTC-…", "falta": "…"}], "no_cubiertos": [{"tc": "MULTISTC-…", "motivo": "…"}], "resumen": "una frase sobre lo que dice el comentario", "nota": "dudas, o vacío"}]

Al terminar, valida que el JSON se carga con Python y responde solo con: número de US procesadas, cuántas tienen completos/parciales, y las dudas más relevantes (máx. 10 líneas).
