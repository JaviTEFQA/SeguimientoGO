#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Seguimiento por versión y plataforma (US abiertas, bugs a Resolved, diseño pendiente).

Para cada ámbito (versión + componentes + labels de campaña) vuelca por consola:
  A. User Stories no cerradas: estado, QA de ejecución, avance de sus TCs
     (última ejecución por TC: Passed / Failed / Impeded / Pending / sin ejecución)
     y bugs asociados sin cerrar (sub-bugs hijos + enlazados con "detects").
  B. Bugs y Sub-Bugs que están ahora en Resolved (pendientes de verificar).
  C. User Stories con la subtarea [QA] US Test Design ni Closed ni Resolved (o sin subtarea).
  E. Avance de todas las User Stories, cerradas incluidas: % Passed sobre los TCs con ejecución
     (última ejecución por TC) y % Passed + auto sobre todos los TCs, contando como Passed los que no
     tienen ejecución y están automatizados en la plataforma; el total cuenta cada TC una vez.
  D. Cifras de resumen de la campaña para redactar los titulares.

Uso:
    python scripts/informes_mcp/seguimiento_versiones.py            # todos los ámbitos
    python scripts/informes_mcp/seguimiento_versiones.py ios android
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from refrescar_datos import nombre, subtareas_qa, tc_cerrado, test_cases, trozos  # noqa: E402
from seguimiento_diario import TIPOS_BUG, buscar, corto, tabla  # noqa: E402
from crear_ejecuciones_faltantes import AUTOUSTEST_DONE, TEST_SCOPE, automatizado  # noqa: E402
from us_acceptance_tests import DEV_ACCEPTANCE, buscar_subtarea  # noqa: E402

AMBITOS = {
    "pcbff10": {"titulo": "26.10.100 · PC Client + GoBFF", "version": "26.10.100",
                "comps": ("PC Client", "GoBFF"), "labels": ("CC_26.10.100_Web", "CC_26.10.100_BFF"), "diseno": False},
    "ios": {"titulo": "26.11.100 · iOS", "version": "26.11.100",
            "comps": ("Mobile iOS",), "labels": ("CC_26.11.100_iOS",), "diseno": True},
    "android": {"titulo": "26.11.100 · Android", "version": "26.11.100",
                "comps": ("Mobile Android",), "labels": ("CC_26.11.100_Android",), "diseno": True},
    "tvos": {"titulo": "26.11.100 · tvOS", "version": "26.11.100",
             "comps": ("tvOS",), "labels": ("CC_26.11.100_tvOS",), "diseno": True},
    "pcbff11": {"titulo": "26.11.100 · PC Client + GoBFF", "version": "26.11.100",
                "comps": ("PC Client", "GoBFF"), "labels": ("CC_26.11.100_Web", "CC_26.11.100_BFF"), "diseno": True},
    # A 15/10/2026 no hay ejecuciones con este label: sale sin TCs ejecutados, pero con US, bugs y diseño
    "chromecast": {"titulo": "26.11.100 · Chromecast", "version": "26.11.100",
                   "comps": ("Chromecast",), "labels": ("CC_26.11.100_Chromecast",), "diseno": True},
}
# 27.03.100: mismos ámbitos que la 26.11 (a 04/11/2026 aún sin ejecuciones con label de campaña)
for _k, _tit, _comps, _labels in (("android", "Android", ("Mobile Android",), ("Android",)),
                                  ("ios", "iOS", ("Mobile iOS",), ("iOS",)),
                                  ("pcbff", "PC Client + GoBFF", ("PC Client", "GoBFF"), ("Web", "BFF")),
                                  ("tvos", "tvOS", ("tvOS",), ("tvOS",)),
                                  ("chromecast", "Chromecast", ("Chromecast",), ("Chromecast",))):
    AMBITOS[f"{_k}2703"] = {"titulo": f"27.03.100 · {_tit}", "version": "27.03.100", "comps": _comps,
                            "labels": tuple(f"CC_27.03.100_{l}" for l in _labels), "diseno": True}
ESTADOS = ["Passed", "Failed", "Impeded", "Pending"]
TIPOS = ("Bug", "Sub-Bug", "Bug SubTask")
ABREV = {"PC Client": "Web", "GoBFF": "BFF", "Mobile iOS": "iOS", "Mobile Android": "Android", "tvOS": "tvOS", "Chromecast": "Chromecast"}


def lista(xs):
    return ",".join(f'"{x}"' for x in xs)


def enlace_jql(keys):
    """Celda markdown "[n](búsqueda de Jira)" con esas claves; "0" si no hay ninguna."""
    if not keys:
        return 0
    jql = f'key in ({",".join(sorted(keys))}) ORDER BY key'
    return f"[{len(keys)}](https://jira.tid.es/issues/?jql={quote(jql)})"


def especificacion_tpm(us):
    """US -> (GOSPECS, estado de su [TPM] US Specification). La US cuelga del GOSPECS con un enlace Depends;
    si hay copias "CLONE - ..." de la subtarea manda la original."""
    spec_de = {}
    for u in us:
        for l in u["fields"].get("issuelinks") or []:
            o = l.get("outwardIssue") or l.get("inwardIssue")
            if o and o["key"].startswith("GOSPECS-"):
                spec_de.setdefault(u["key"], o["key"])
    specs = {}
    for bloque in trozos(sorted(set(spec_de.values()))):
        for x in buscar(f'key in ({",".join(bloque)})', ["subtasks"]):
            t = [s for s in x["fields"]["subtasks"] if "[TPM] US Specification" in s["fields"]["summary"]]
            t.sort(key=lambda s: s["fields"]["summary"].strip() != "[TPM] US Specification")
            specs[x["key"]] = f'{t[0]["key"]} {t[0]["fields"]["status"]["name"]}' if t else "*sin subtarea*"
    return {k: (s, specs.get(s, "—")) for k, s in spec_de.items()}


def ambito(a):
    print(f"\n# {a['titulo']}\n")
    comps = a["comps"]
    us = buscar(f'(project = "GO" OR project = "GOMOBILE") AND issuetype = "User Story"'
                f' AND fixVersion = "{a["version"]}" AND component in ({lista(comps)}) ORDER BY key',
                ["summary", "status", "components", "issuelinks", "assignee", "subtasks"])
    keys = [u["key"] for u in us]
    subs = subtareas_qa(keys) if keys else {}

    def dueno(k, tipo="eje"):
        s = subs.get(k, {}).get(tipo) or []
        return nombre(s[0]["fields"].get("assignee")).title() if s else ""

    def plat(f):
        return "+".join(ABREV[c["name"]] for c in f["components"] if c["name"] in comps)

    # Ejecuciones de la campaña: la última por TC manda
    # Las de TCs cerrados no cuentan en ningún lado (pedido del usuario el 05/11/2026)
    ejes = [e for e in buscar(f"labels in ({lista(a['labels'])})",
                              ["status", "parent", "labels", "updated", "assignee", "issuelinks"])
            if not tc_cerrado(e["fields"]["parent"])]
    por_label = Counter(l for e in ejes for l in e["fields"]["labels"] if l in a["labels"])
    ult = {}
    for e in ejes:
        tc = e["fields"]["parent"]["key"]
        if tc not in ult or ult[tc][1] < e["fields"]["updated"]:
            ult[tc] = (e["fields"]["status"]["name"], e["fields"]["updated"], e["key"])
    tot = Counter(e["fields"]["status"]["name"] for e in ejes)

    # Bugs abiertos por US: sub-bugs hijos + enlazados con "detects"
    abiertas = [u for u in us if u["fields"]["status"]["name"] != "Closed"]
    hijos = defaultdict(list)
    for bloque in trozos([u["key"] for u in abiertas]):
        for s in buscar(f'issuetype in {TIPOS_BUG} AND parent in ({",".join(bloque)}) AND status != Closed',
                        ["status", "parent"]):
            hijos[s["fields"]["parent"]["key"]].append(f'{s["key"]} ({s["fields"]["status"]["name"]})')
    for u in abiertas:
        for l in u["fields"].get("issuelinks") or []:
            o = l.get("outwardIssue") or l.get("inwardIssue")
            if (l["type"]["outward"] != "detects" or not o or o["fields"]["issuetype"]["name"] not in TIPOS
                    or o["fields"]["status"]["name"] == "Closed"
                    or any(h.startswith(o["key"] + " ") for h in hijos[u["key"]])):
                continue
            hijos[u["key"]].append(f'{o["key"]} ({o["fields"]["status"]["name"]}, enlazado)')

    # A. US no cerradas
    print(f"## A. User Stories no cerradas ({len(abiertas)} de {len(us)})\n")
    orden = {"Resolved": 0, "Reopened": 1, "Impeded": 2, "In Progress": 3, "Code Review": 4}
    filas, tc_tot = [], Counter()
    # Dentro de cada estado de la US, por el de su [DEV] Automation Test: de lo hecho a lo parado
    # (pedido del usuario el 26/11/2026: Resolved primero y dentro Closed … In Progress … Open)
    orden_at = {"closed": 0, "resolved": 1, "code review": 2, "in progress": 3, "open": 4, "impeded": 5}

    def clave_at(u):
        s = buscar_subtarea(u, DEV_ACCEPTANCE)
        return orden_at.get(s["fields"]["status"]["name"].lower(), 6) if s else 7

    for u in sorted(abiertas, key=lambda u: (orden.get(u["fields"]["status"]["name"], 9), clave_at(u), u["key"])):
        f = u["fields"]
        tcs = test_cases(f, sin_cerrados=True)
        c = Counter(ult.get(t, ("Sin ejecución",))[0] for t in tcs)
        tc_tot += c
        # Cada cifra enlaza a su búsqueda en Jira: TCs, última ejecución por estado o TCs sin ejecución
        ej = {s: [ult[t][2] for t in tcs if t in ult and ult[t][0] == s] for s in ESTADOS}
        # Estado de la subtarea [DEV] Automation Test (pedido del usuario el 26/11/2026): "CLAVE Estado"
        at = buscar_subtarea(u, DEV_ACCEPTANCE)
        at = f'{at["key"]} {at["fields"]["status"]["name"]}' if at else "*sin subtarea*"
        filas.append([u["key"], f["status"]["name"], plat(f), corto(f["summary"], 60),
                      dueno(u["key"]) or "*sin asignar*", at, enlace_jql(tcs), *(enlace_jql(ej[s]) for s in ESTADOS),
                      enlace_jql([t for t in tcs if t not in ult]), ", ".join(hijos[u["key"]]) or "—"])
    tabla(["US", "Estado", "Plat.", "Asunto", "QA ejecución", "Automation Test", "TCs", "P", "F", "I", "Pe", "Sin eje.",
           "Bugs sin cerrar"], filas)

    # B. Bugs en Resolved
    detectados = {l["outwardIssue"]["key"] for e in ejes for l in e["fields"].get("issuelinks") or []
                  if "outwardIssue" in l and l["type"]["outward"] == "detects"}
    campos = ["summary", "issuetype", "status", "parent", "components", "reporter", "assignee", "updated", "fixVersions"]
    bugs = {b["key"]: b for b in buscar(
        f'issuetype in {TIPOS_BUG} AND status = Resolved AND fixVersion = "{a["version"]}"'
        f' AND component in ({lista(comps)})', campos)}
    for bloque in trozos(keys):
        for b in buscar(f'issuetype in {TIPOS_BUG} AND status = Resolved AND parent in ({",".join(bloque)})', campos):
            bugs[b["key"]] = b
    for bloque in trozos(detectados):
        for b in buscar(f'issuetype in {TIPOS_BUG} AND status = Resolved AND key in ({",".join(bloque)})', campos):
            bugs[b["key"]] = b
    print(f"## B. Bugs y Sub-Bugs en Resolved ({len(bugs)})\n")
    filas = []
    for b in sorted(bugs.values(), key=lambda b: b["fields"]["updated"], reverse=True):
        f = b["fields"]
        par = (f.get("parent") or {}).get("key", "")
        filas.append([b["key"], f["issuetype"]["name"], ",".join(c["name"] for c in f["components"]) or "—",
                      ",".join(v["name"] for v in f["fixVersions"]) or "—", par or "—",
                      (dueno(par) or "*sin QA*") if par in subs else f"reporter: {nombre(f.get('reporter')).title()}",
                      f["updated"][:10], corto(f["summary"])])
    tabla(["Bug", "Tipo", "Comp.", "Fix", "US padre", "Verifica", "Actualizado", "Asunto"], filas)

    # C. Diseño de pruebas pendiente
    sin_dis = []
    if a["diseno"]:
        for u in us:
            d = subs.get(u["key"], {}).get("dis") or []
            # Resolved cuenta como diseño hecho (solo falta cerrar la subtarea)
            pend = [s for s in d if s["fields"]["status"]["name"] not in ("Closed", "Resolved")]
            if not d:
                sin_dis.append((u, None))
            for s in pend:
                sin_dis.append((u, s))
        print(f"## C. US con diseño de pruebas pendiente ({len(sin_dis)})\n")
        tpm = especificacion_tpm([u for u, _ in sin_dis])
        filas = []
        for u, s in sorted(sin_dis, key=lambda x: (x[1] is None, x[0]["key"])):
            f = u["fields"]
            spec, st_tpm = tpm.get(u["key"], ("—", "—"))
            filas.append([u["key"], f["status"]["name"], plat(f), corto(f["summary"], 60),
                          s["key"] if s else "*sin subtarea*", s["fields"]["status"]["name"] if s else "—",
                          (nombre(s["fields"].get("assignee")).title() or "**sin asignar**") if s else "—",
                          len(test_cases(f, sin_cerrados=True)), spec, st_tpm])
        tabla(["US", "Estado US", "Plat.", "Asunto", "Subtarea diseño", "Estado", "Asignada a", "TCs ya enlazados",
               "GOSPECS", "[TPM] Spec"], filas)

    # E. Avance de todas las US, cerradas incluidas (pedido del usuario el 22/10/2026), con dos porcentajes:
    #   % P        = TCs cuya última ejecución es Passed / TCs con alguna ejecución de la campaña.
    #   % P + auto = (Passed + TCs sin ejecución automatizados) / todos los TCs. Solo cuenta como Passed el TC
    #                sin ejecución que está automatizado en la plataforma de la US y no es End2End ni Integration (la misma regla
    #                que crear_ejecuciones_faltantes.py); el resto sale aparte como «Sin ejec. (manual)»
    #                (pedido del usuario el 28/10/2026).
    print(f"## E. Avance de todas las User Stories ({len(us)}, % P solo TCs con ejecución; % P + auto con todos)\n")
    orden_e = {**orden, "Closed": 8}
    info_tc = {}
    for bloque in trozos(sorted({t for u in us for t in test_cases(u["fields"], sin_cerrados=True) if t not in ult})):
        for t in buscar(f'key in ({",".join(bloque)})', ["labels", AUTOUSTEST_DONE, TEST_SCOPE]):
            info_tc[t["key"]] = t["fields"]
    filas, todos, todos_tc, autos = [], set(), set(), set()
    pct = lambda a, b: f"{100 * a / b:.1f}%" if b else "—"
    for u in sorted(us, key=lambda u: (orden_e.get(u["fields"]["status"]["name"], 7), u["key"])):
        f = u["fields"]
        tcs = test_cases(f, sin_cerrados=True)
        con = [t for t in tcs if t in ult]
        sin = [t for t in tcs if t not in ult]
        plats = [c["name"] for c in f["components"] if c["name"] in comps]
        auto = [t for t in sin if t in info_tc and any(automatizado(info_tc[t], c) for c in plats)]
        manual = [t for t in sin if t not in auto]
        todos.update(con)
        todos_tc.update(tcs)
        autos.update(auto)
        ej = {s: [ult[t][2] for t in con if ult[t][0] == s] for s in ESTADOS}
        filas.append([u["key"], f["status"]["name"], plat(f), corto(f["summary"], 60), enlace_jql(con),
                      *(enlace_jql(ej[s]) for s in ESTADOS), pct(len(ej["Passed"]), len(con)),
                      enlace_jql(auto), enlace_jql(manual), pct(len(ej["Passed"]) + len(auto), len(tcs))])
    tc_ej = Counter(ult[t][0] for t in todos)
    n_tc, n_sin = len(todos), len(todos_tc - todos)
    n_auto = len(autos - todos)
    filas.append(["**Total**", "—", "—", "TCs distintos (un TC de varias US cuenta una vez)", n_tc,
                  *(tc_ej[s] for s in ESTADOS), pct(tc_ej["Passed"], n_tc),
                  n_auto, n_sin - n_auto, pct(tc_ej["Passed"] + n_auto, len(todos_tc))])
    tabla(["US", "Estado", "Plat.", "Asunto", "TCs con ejec.", "P", "F", "I", "Pe", "% P",
           "Sin ejec. (auto)", "Sin ejec. (manual)", "% P + auto"], filas)

    # D. Resumen
    n = sum(tot.values())
    print("## D. Cifras para el resumen\n")
    print(f"- US: {len(us)} total · {Counter(u['fields']['status']['name'] for u in us).most_common()}")
    print(f"- TCs con ejecución (todas las US, última ejecución; {n_tc}): " + ", ".join(
        f"{s} {tc_ej[s]} ({100 * tc_ej[s] / n_tc:.1f}%)" if n_tc else f"{s} 0" for s in ESTADOS))
    print(f"- Todos los TCs, sin ejecución y automatizado = Passed ({len(todos_tc)}): Passed {tc_ej['Passed'] + n_auto}"
          f" ({pct(tc_ej['Passed'] + n_auto, len(todos_tc))}; {n_auto} automatizados sin ejecución),"
          f" Sin ejecución ni automatizar {n_sin - n_auto}, Failed {tc_ej['Failed']},"
          f" Impeded {tc_ej['Impeded']}, Pending {tc_ej['Pending']}")
    print(f"- Ejecuciones ({n}) por label: {dict(por_label)}")
    print("- Ejecuciones por estado: " + ", ".join(
        f"{s} {tot[s]} ({100 * tot[s] / n:.1f}%)" if n else f"{s} 0" for s in ESTADOS))
    print(f"- TCs de US abiertas (última ejecución): {dict(tc_tot)}")
    print(f"- Bugs en Resolved: {len(bugs)} · US abiertas con bugs sin cerrar: "
          f"{sum(1 for u in abiertas if hijos[u['key']])} ({sum(len(h) for h in hijos.values())} bugs)")
    if a["diseno"]:
        print(f"- Diseño pendiente: {len(sin_dis)} · sin asignar: "
              f"{sum(1 for _, s in sin_dis if s and not s['fields'].get('assignee'))}"
              f" · sin subtarea: {sum(1 for _, s in sin_dis if s is None)}")
    print(f"- Ejecuciones por assignee: {Counter(nombre(e['fields'].get('assignee')).title() or 'Sin asignar' for e in ejes).most_common()}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    elegidos = sys.argv[1:] or list(AMBITOS)
    for k in elegidos:
        ambito(AMBITOS[k])


if __name__ == "__main__":
    main()
