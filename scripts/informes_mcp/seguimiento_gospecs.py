#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GOSPECS de una versión con su [TPM] US Specification y sus US por tecnología.

Para cada GOSPECS con la fixVersion pedida saca el estado y assignee de su subtarea
[TPM] US Specification y, por tecnología (Android, iOS, tvOS, PC = Web + BFF, Chromecast),
las US de GO/GOMOBILE de esa versión que cuelgan de ella con un enlace Depends: sprint,
estado y assignee de [QA] US Test Design y estado de [DEV] Automation Test; una aspa roja
si no hay US de esa tecnología. Primero van los GOSPECS con [TPM]. Al final lista las US de
la versión que no cuelgan de ningún GOSPECS de la versión.

Imprime markdown; con --html escribe además la página sin esqueleto <html>/<body>,
lista para publicarla como artifact de claude.ai.

Uso:
    python scripts/informes_mcp/seguimiento_gospecs.py [--version 27.03.100] [--html ruta.html]
        [--responsables epicas_JEFE.xlsx]

Con --responsables, debajo de cada GOSPECS salen el responsable 1 y 2 de su épica JEFE (la del
enlace Mention o la del [JEFE-xxx] del título), leídos del Excel de reparto de épicas: columna
"Jira" con la JEFE y una columna por responsable, en orden, cuyo título empieza por "Responsable".
"""
import argparse
import re
import sys
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from jira_tc_report import SPRINT_FIELD, extract_sprint_name  # noqa: E402
from refrescar_datos import trozos  # noqa: E402
from seguimiento_diario import buscar  # noqa: E402
from us_acceptance_tests import CERRADO, DEV_ACCEPTANCE, buscar_subtarea, celda  # noqa: E402

JIRA = "https://jira.tid.es/browse/"
TPM = "[TPM] US Specification"
DISENO = "[QA] US Test Design"
# Componente -> columna de la tabla; PC junta PC Client y GoBFF (en la celda se distinguen como Web y BFF)
TECNOLOGIAS = [("Mobile Android", "Android"), ("Mobile iOS", "iOS"), ("tvOS", "tvOS"),
               ("PC Client", "PC"), ("GoBFF", "PC"), ("Chromecast", "Chromecast")]
COLUMNAS = list(dict.fromkeys(t for _, t in TECNOLOGIAS))
SUBPC = {"PC Client": "Web", "GoBFF": "BFF"}
# Orden de las filas por la [TPM] US Specification (pedido del usuario el 04/11/2026): Closed, Resolved,
# Reopened, Impeded, el resto de estados y al final los GOSPECS sin la subtarea
ORDEN_TPM = ["closed", "resolved", "reopened", "impeded"]


def orden_tpm(estado):
    if estado is None:
        return len(ORDEN_TPM) + 1
    e = estado.lower()
    return ORDEN_TPM.index(e) if e in ORDEN_TPM else len(ORDEN_TPM)


RE_JEFE = re.compile(r"JEFE[-\s]?(\d+)", re.I)


def leer_responsables(ruta):
    """{JEFE-n: [responsable 1, responsable 2, ...]} del Excel de reparto (todas sus hojas) o de un CSV igual."""
    if str(ruta).lower().endswith(".csv"):
        import csv
        hojas = [list(csv.reader(open(ruta, encoding="utf-8-sig", newline="")))]
    else:
        import openpyxl
        hojas = [ws.iter_rows(values_only=True) for ws in openpyxl.load_workbook(ruta, read_only=True, data_only=True)]
    res = {}
    for hoja in hojas:
        filas = iter(hoja)
        for cab in filas:  # la cabecera es la primera fila con una columna "Jira"
            cab = [str(c or "").strip() for c in cab]
            if any(c.lower() == "jira" for c in cab):
                break
        else:
            continue
        i_jira = [c.lower() for c in cab].index("jira")
        i_resp = [i for i, c in enumerate(cab) if c.lower().startswith("responsable")]
        for f in filas:
            m = RE_JEFE.search(str(f[i_jira] or "")) if i_jira < len(f) else None
            if m:
                res[f"JEFE-{m.group(1)}"] = [str(f[i] or "").strip() for i in i_resp if i < len(f)]
    return res


def jefes(spec):
    """Épicas JEFE de un GOSPECS: las enlazadas y las que nombra el título, sin repetir."""
    enl = [(l.get("outwardIssue") or l.get("inwardIssue") or {}).get("key", "") for l in spec["fields"]["issuelinks"]]
    return list(dict.fromkeys([k for k in enl if k.startswith("JEFE-")]
                              + [f"JEFE-{n}" for n in RE_JEFE.findall(spec["fields"]["summary"])]))


def por_clave(claves, campos):
    res = {}
    for bloque in trozos(sorted(set(claves))):
        for x in buscar(f'key in ({",".join(bloque)})', campos):
            res[x["key"]] = x
    return res


def subtarea(issue, nombre, quien):
    """{key, estado, asignada} de la subtarea `nombre` (la original si hay clones) o None."""
    s = buscar_subtarea(issue, nombre)
    if not s:
        return None
    a = (quien.get(s["key"]) or {}).get("fields", {}).get("assignee")
    return {"key": s["key"], "estado": s["fields"]["status"]["name"], "asignada": a["displayName"] if a else None}


def datos(version, responsables=None):
    specs = buscar(f'project = "GOSPECS" AND fixVersion = "{version}" ORDER BY key',
                   ["summary", "status", "issuetype", "subtasks", "issuelinks"])
    deps = {}
    for s in specs:
        for l in s["fields"]["issuelinks"]:
            o = l.get("outwardIssue") or l.get("inwardIssue")
            if l["type"]["name"] == "Depends" and o and o["key"].split("-")[0] in ("GO", "GOMOBILE"):
                deps.setdefault(s["key"], []).append(o["key"])
    del_version = buscar(f'project in ("GO", "GOMOBILE") AND issuetype = "User Story" AND fixVersion = "{version}"',
                         ["summary"])
    us = por_clave({k for v in deps.values() for k in v} | {u["key"] for u in del_version},
                   ["summary", "status", "issuetype", "components", "subtasks", "fixVersions", SPRINT_FIELD])
    # Las US enlazadas de otra versión también salen, con su fixVersion y su estado (pedido del usuario el 04/11/2026)
    de_version = {k for k, u in us.items() if version in {v["name"] for v in u["fields"]["fixVersions"]}}

    # El campo subtasks no trae el assignee: se piden aparte las tres subtareas que se enseñan
    claves = []
    for s in specs:
        t = buscar_subtarea(s, TPM)
        claves += [t["key"]] if t else []
    for u in us.values():
        claves += [t["key"] for t in (buscar_subtarea(u, DISENO), buscar_subtarea(u, DEV_ACCEPTANCE)) if t]
    quien = por_clave(claves, ["assignee"])

    def fila_us(k):
        u = us[k]
        f = u["fields"]
        comps = {c["name"] for c in f["components"]}
        return {"key": k, "estado": f["status"]["name"], "summary": f["summary"],
                "tecs": list(dict.fromkeys(t for comp, t in TECNOLOGIAS if comp in comps)) or ["Sin componente"],
                "sub_pc": "+".join(v for c, v in SUBPC.items() if c in comps),
                "sprint": extract_sprint_name(f),  # el último sprint de la US; "—" si no tiene
                # None si es de la versión; si no, sus fixVersions (la US se enseña con su estado)
                "fix": None if k in de_version else ", ".join(v["name"] for v in f["fixVersions"]) or "sin fixVersion",
                "diseno": subtarea(u, DISENO, quien), "at": subtarea(u, DEV_ACCEPTANCE, quien)}

    filas, colgadas, otras = [], set(), 0
    for s in specs:
        propias = [k for k in dict.fromkeys(deps.get(s["key"], [])) if k in us]
        otras += sum(1 for k in propias if k not in de_version)
        colgadas.update(propias)
        filas.append({"key": s["key"], "estado": s["fields"]["status"]["name"], "summary": s["fields"]["summary"],
                      "tipo": s["fields"]["issuetype"]["name"], "tpm": subtarea(s, TPM, quien),
                      # (JEFE, [responsable 1, responsable 2]) de las épicas que están en el Excel
                      "resp": [(j, responsables[j]) for j in jefes(s) if j in (responsables or {})],
                      "us": [fila_us(k) for k in propias]})
    # Primero las que tienen [TPM] US Specification y, dentro, por su estado (lo bloqueado delante)
    filas.sort(key=lambda r: (orden_tpm(r["tpm"]["estado"] if r["tpm"] else None),
                              r["key"]))
    sueltas = [fila_us(k) for k in sorted(de_version - colgadas)]
    return filas, sueltas, otras


def texto_sub(s, con_quien=True):
    if not s:
        return "sin subtarea"
    quien = f" ({s['asignada'] or 'sin asignar'})" if con_quien else ""
    return f"{s['estado']}{quien}"


def texto_celda(us):
    """Diseño y AT de las US de una columna; con varias US se antepone su clave."""
    return "<br>".join(f"{u['key'] + ': ' if len(us) > 1 else ''}"
                       + (f"{u['fix']} · US {u['estado']}" if u["fix"] else
                          f"{u['sprint']} · US {u['estado']} · D {texto_sub(u['diseno'])} · AT {texto_sub(u['at'], False)}")
                       for u in us) or "✗"


def texto_resp(r):
    return "; ".join(f"{j}: " + " / ".join(f"R{i} {n or '—'}" for i, n in enumerate(rs, 1)) for j, rs in r["resp"]) or "—"


def avisos(filas, sueltas):
    # Solo cuentan las US de la versión; las de otras versiones se enseñan pero no avisan
    todas = [u for r in filas for u in r["us"] if not u["fix"]] + sueltas
    tpm_cerrada = [(r, u) for r in filas if r["tpm"] and r["tpm"]["estado"].lower() in CERRADO
                   for u in r["us"] if not u["fix"] and u["diseno"] and u["diseno"]["estado"].lower() == "open"]
    return {
        "tpm_cerrada": tpm_cerrada,
        "diseno_sin_asignar": [u for u in todas if u["diseno"] and not u["diseno"]["asignada"]
                               and u["diseno"]["estado"].lower() not in CERRADO],
        "at_pendiente": [u for u in todas if u["estado"].lower() in CERRADO and u["at"]
                         and u["at"]["estado"].lower() not in CERRADO],
        "sin_tpm": [r for r in filas if not r["tpm"]],
        "sin_us": [r for r in filas if not any(not u["fix"] for u in r["us"])],
    }


def markdown(version, filas, sueltas, otras):
    av = avisos(filas, sueltas)
    todas = [u for r in filas for u in r["us"] if not u["fix"]]
    print(f"# GOSPECS de la {version}\n")
    print(f"- GOSPECS: **{len(filas)}** · con US de la versión: {len(filas) - len(av['sin_us'])}"
          f" · US de la versión enlazadas: {len(todas)} · US de la versión sin GOSPECS: {len(sueltas)}"
          f" · US enlazadas de otras versiones (salen con su fixVersion): {otras}")
    print("- [TPM] US Specification: " + ", ".join(
        f"{e} {n}" for e, n in Counter(texto_sub(r["tpm"], False) for r in filas).most_common()))
    print("- Diseño QA: " + ", ".join(
        f"{e} {n}" for e, n in Counter(texto_sub(u["diseno"], False) for u in todas + sueltas).most_common()))
    print("- [DEV] Automation Test: " + ", ".join(
        f"{e} {n}" for e, n in Counter(texto_sub(u["at"], False) for u in todas + sueltas).most_common()))
    print(f"- Spec TPM cerrada y diseño QA en Open: {len(av['tpm_cerrada'])} · diseño QA sin asignar: "
          f"{len(av['diseno_sin_asignar'])} · US entregada con AT sin cerrar: {len(av['at_pendiente'])}"
          f" · GOSPECS sin [TPM]: {len(av['sin_tpm'])} · GOSPECS sin US: {len(av['sin_us'])}")
    print("\n| GOSPECS | Asunto | [TPM] | Responsables | " + " | ".join(COLUMNAS) + " |")
    print("|---" * (4 + len(COLUMNAS)) + "|")
    for r in filas:
        celdas = [texto_celda([u for u in r["us"] if t in u["tecs"]]) for t in COLUMNAS]
        print(f"| {r['key']} | {celda(r['summary'])[:70]} | {texto_sub(r['tpm'])} | {texto_resp(r)} | "
              + " | ".join(celdas) + " |")
    for u in sueltas:
        celdas = [texto_celda([u]) if t in u["tecs"] else "✗" for t in COLUMNAS]
        print(f"| sin GOSPECS · {u['key']} | {celda(u['summary'])[:70]} | — | — | " + " | ".join(celdas) + " |")


# Página suelta: tokens y marco; los componentes van en CSS_GS, bajo .gs, para que el fragmento
# quepa como pestaña en la página de seguimiento_versiones_html.py (comparten los nombres de los tokens)
CSS_BASE = """
/* Layout: una sola tabla GOSPECS × tecnología (Diseño QA y AT por columna) con cabecera y primera columna fijas */
:root{--bg:#f4f6f9;--card:#fff;--fg:#1b2231;--mut:#5f6879;--line:#dfe3ea;--acc:#2a56c6;
--ok:#e3f4e8;--okf:#14703a;--warn:#fff2d4;--warnf:#855700;--bad:#fde6e4;--badf:#b42318;--na:#eceff3;--naf:#4f5869;
--sans:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;--mono:ui-monospace,"Cascadia Mono",Consolas,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#11141a;--card:#191e27;--fg:#e4e8ef;--mut:#98a1b1;--line:#2a313d;--acc:#8fb0ff;
--ok:#133420;--okf:#7fdc9c;--warn:#372a0e;--warnf:#f2c46b;--bad:#3b1918;--badf:#f59a96;--na:#242a34;--naf:#b3bbca;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#11141a;--card:#191e27;--fg:#e4e8ef;--mut:#98a1b1;--line:#2a313d;--acc:#8fb0ff;
--ok:#133420;--okf:#7fdc9c;--warn:#372a0e;--warnf:#f2c46b;--bad:#3b1918;--badf:#f59a96;--na:#242a34;--naf:#b3bbca;color-scheme:dark}
*{box-sizing:border-box}body{background:var(--bg);color:var(--fg);font:14px/1.45 var(--sans)}
main{max-width:1600px;margin:0 auto;padding-inline:16px;padding-block:24px 48px;display:grid;gap:20px}
h1{font-size:24px;margin:0;text-wrap:balance}.sub{color:var(--mut);margin:4px 0 0}
a{color:var(--acc);text-decoration:none}a:hover,a:focus-visible{text-decoration:underline}
"""
CSS_GS = """
.gs{display:grid;gap:12px;min-width:0}
.gs .wrap{overflow:auto;max-height:85vh;background:var(--card);border:1px solid var(--line);border-radius:8px}
.gs table{border-collapse:separate;border-spacing:0;width:100%;min-width:1400px}
.gs th,.gs td{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
.gs thead th{position:sticky;background:var(--card);z-index:2;font-size:12px;letter-spacing:.04em;color:var(--mut)}
.gs thead th{white-space:nowrap;line-height:19px}
.gs thead tr:first-child th{top:0;height:33px;text-transform:uppercase;color:var(--fg);text-align:center;border-left:1px solid var(--line)}
.gs thead tr:nth-child(2) th{top:33px;font-weight:600}
.gs th.fija,.gs td.fija{position:sticky;left:0;z-index:1;background:var(--card);border-right:1px solid var(--line);width:320px;min-width:320px;max-width:320px}
.gs thead th.fija{z-index:3;text-align:left;vertical-align:bottom}
.gs td.ini,.gs th.ini{border-left:1px solid var(--line)}
.gs tr.grupo td{background:var(--na);color:var(--naf);font-weight:600;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
.gs .cab{display:flex;gap:6px;align-items:center;flex-wrap:wrap}.gs .t{font-size:13px;margin:3px 0 5px}
.gs .k{font-family:var(--mono);font-size:12.5px;white-space:nowrap}
.gs .ln{min-height:40px;display:grid;align-content:start;gap:3px}
.gs .usl{display:flex;gap:4px;align-items:center;font-size:11px;color:var(--mut)}.gs .usl.oculto{visibility:hidden}
.gs .resp{overflow-wrap:anywhere}.gs .ln+.ln{margin-top:6px}
.gs .eti{font-family:var(--mono);font-size:11px;color:var(--mut)}
.gs .quien{display:block;color:var(--mut);font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:150px}
.gs .spr{display:block;font-size:11px;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:170px}
.gs .spr.fix{color:var(--warnf);font-weight:600}.gs .ln.otra{opacity:.85}
.gs .resp{font-size:12px;color:var(--mut);margin-top:5px}.gs .resp b{color:var(--fg);font-weight:600}
.gs .filtro{display:flex;flex-wrap:wrap;gap:6px}
.gs .filtros{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:flex-end}
.gs .fc{display:grid;gap:3px;font-size:12px;color:var(--mut);min-width:0}.gs .fc span{text-transform:uppercase;letter-spacing:.04em}
.gs .fc select{font:inherit;font-size:13px;color:var(--fg);background:var(--card);border:1px solid var(--line);border-radius:6px;padding:4px 8px;max-width:200px}
.gs .fc select:focus-visible,.gs .limpiar:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.gs .limpiar{font:inherit;font-size:13px;padding:5px 12px;border-radius:6px;border:1px solid var(--line);background:var(--card);color:var(--acc);cursor:pointer}
.gs .cuenta{font-size:13px;color:var(--mut);align-self:center;font-variant-numeric:tabular-nums}
.gs .fb{font:inherit;font-size:13px;padding:4px 12px;border-radius:999px;border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer}
.gs .fb:hover{border-color:var(--acc)}.gs .fb:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.gs .fb[aria-pressed="true"]{background:var(--acc);border-color:var(--acc);color:var(--card);font-weight:600}
.gs td.vacia{text-align:center;vertical-align:middle}.gs .x{color:var(--badf);font-size:18px;font-weight:700;line-height:1}
.gs .b{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap;width:max-content}
.gs .ok{background:var(--ok);color:var(--okf)}.gs .warn{background:var(--warn);color:var(--warnf)}.gs .bad{background:var(--bad);color:var(--badf)}.gs .na{background:var(--na);color:var(--naf)}
.gs .nota{color:var(--mut);font-size:13px;margin:0}
"""


def clase(estado):
    e = (estado or "").lower()
    return "na" if not e else "ok" if e in CERRADO else "bad" if e in ("impeded", "open", "reopened") else "warn"


def cuerpo_html(version, filas, sueltas, otras):
    """Una sola tabla: GOSPECS con su [TPM] y, por tecnología, el diseño QA y los [DEV] Automation Test de sus US."""

    def enlace(k):
        return f'<a href="{JIRA}{k}">{k}</a>'

    def badge(estado):
        return f'<span class="b {clase(estado)}">{escape(estado or "Sin subtarea")}</span>'

    def sub(s, con_quien=False):
        if not s:
            return badge(None)
        quien = f'<span class="quien">{escape(s["asignada"] or "sin asignar")}</span>' if con_quien else ""
        return f'<a href="{JIRA}{s["key"]}">{badge(s["estado"])}</a>{quien}'

    def celdas(us, t):
        if not us:  # sin US de esa tecnología: aspa roja en las dos subcolumnas
            return f'<td class="vacia ini" colspan="2"><span class="x" title="Sin US de {t}">✗</span></td>'
        d, a = [], []
        for u in us:
            # Encima de los estados, el sprint de la US; en PC delante va Web/BFF y con varias US, su clave
            eti = u["sub_pc"] if t == "PC" else (u["key"] if len(us) > 1 else "")
            pre = (f'<a class="eti" href="{JIRA}{u["key"]}">{escape(eti)}</a> ' if eti else "")
            tip = escape(f'{u["key"]} ({u["estado"]}) {u["summary"]}', quote=True)
            # Estado de la US; en la columna AT va una copia invisible para que las dos columnas casen en altura
            est_us = f'<span class="r">US</span>{badge(u["estado"])}'
            usl = f'<a class="usl" href="{JIRA}{u["key"]}">{est_us}</a>'
            hueco = f'<span class="spr">&nbsp;</span><span class="usl oculto" aria-hidden="true">{est_us}</span>'
            if u["fix"]:  # US de otra versión: su fixVersion y el estado de la US
                spr = f'<span class="spr fix">{pre}Fix {escape(u["fix"])}</span>'
                d.append(f'<div class="ln otra" title="{tip}">{spr}{usl}<span class="quien">{u["key"]}</span></div>')
                a.append(f'<div class="ln otra" title="{tip}">{hueco}<span class="quien">otra versión</span></div>')
                continue
            spr = f'<span class="spr">{pre}{escape(u["sprint"]) if u["sprint"] != "—" else "sin sprint"}</span>'
            d.append(f'<div class="ln" title="{tip}">{spr}{usl}{sub(u["diseno"], True)}</div>')
            a.append(f'<div class="ln" title="{tip}">{hueco}{sub(u["at"])}</div>')
        return f'<td class="ini">{"".join(d)}</td><td>{"".join(a)}</td>'

    def resp(r):
        lineas = []
        for j, rs in r["resp"]:
            nombres = " · ".join(f'<b>R{i}</b> {escape(n) if n else "<i>sin asignar</i>"}' for i, n in enumerate(rs, 1))
            lineas.append(f'<div class="resp"><a class="eti" href="{JIRA}{j}">{j}</a> {nombres}</div>')
        return "".join(lineas)

    def estados_diseno(us):
        """Estados del diseño QA de las US de una columna, para el filtro de esa tecnología."""
        if not us:
            return ["Sin US"]
        return list(dict.fromkeys("Otra versión" if u["fix"] else (u["diseno"] or {}).get("estado") or "Sin subtarea"
                                  for u in us))

    def datos_fila(tpm, r1, r2, por_col):
        """Atributos data-* de la fila para los filtros (valores separados por |)."""
        attrs = {"tpm": tpm, "r1": "|".join(r1) or "Sin responsable", "r2": "|".join(r2) or "Sin responsable"}
        attrs.update({f"d-{t.lower()}": "|".join(v) for t, v in por_col.items()})
        return " ".join(f'data-{k}="{escape(v, quote=True)}"' for k, v in attrs.items())

    trs, valores = [], {"r1": set(), "r2": set(), **{t: set() for t in COLUMNAS}}
    for r in filas:
        tpm = sub(r["tpm"], True) if r["tpm"] else badge(None)
        r1 = [rs[0] or "Sin asignar" for _, rs in r["resp"] if len(rs) > 0]
        r2 = [rs[1] or "Sin asignar" for _, rs in r["resp"] if len(rs) > 1]
        por_col = {t: estados_diseno([u for u in r["us"] if t in u["tecs"]]) for t in COLUMNAS}
        valores["r1"].update(r1 or ["Sin responsable"]); valores["r2"].update(r2 or ["Sin responsable"])
        for t, v in por_col.items():
            valores[t].update(v)
        trs.append(f'<tr {datos_fila(r["tpm"]["estado"] if r["tpm"] else "sin", r1, r2, por_col)}>'
                   f'<td class="fija"><span class="k">{enlace(r["key"])}</span>'
                   f'<div class="t">{escape(celda(r["summary"]))}</div><div class="cab">{tpm}</div>{resp(r)}</td>'
                   + "".join(celdas([u for u in r["us"] if t in u["tecs"]], t) for t in COLUMNAS) + "</tr>")
    if sueltas:
        trs.append(f'<tr class="grupo" data-grupo="suelta"><td class="fija">US de la {version} sin GOSPECS ({len(sueltas)})</td>'
                   f'<td colspan="{2 * len(COLUMNAS)}"></td></tr>')
        for u in sueltas:
            por_col = {t: estados_diseno([u] if t in u["tecs"] else []) for t in COLUMNAS}
            for t, v in por_col.items():
                valores[t].update(v)
            trs.append(f'<tr {datos_fila("suelta", [], [], por_col)}><td class="fija"><div class="cab">'
                       f'<span class="k">{enlace(u["key"])}</span>{badge(u["estado"])}</div>'
                       f'<div class="t">{escape(celda(u["summary"]))}</div></td>'
                       + "".join(celdas([u] if t in u["tecs"] else [], t) for t in COLUMNAS) + "</tr>")
    # Filtro por la [TPM] US Specification: todas, con [TPM], cada estado, sin [TPM] y US sin GOSPECS
    estados = Counter(r["tpm"]["estado"] for r in filas if r["tpm"])
    opciones = ([("todas", f"Todas ({len(filas) + len(sueltas)})"), ("con", f"Con [TPM] ({sum(estados.values())})")]
                + [(e, f"[TPM] {e} ({estados[e]})") for e in sorted(estados, key=orden_tpm)]
                + [("sin", f"Sin [TPM] ({sum(1 for r in filas if not r['tpm'])})")]
                + ([("suelta", f"US sin GOSPECS ({len(sueltas)})")] if sueltas else []))
    filtro = "".join(f'<button type="button" class="fb" data-f="{escape(v)}" aria-pressed="{str(v == "todas").lower()}">'
                     f'{escape(t)}</button>' for v, t in opciones)

    # Filtros por columna: responsable 1 y 2, y el estado del diseño QA en cada tecnología
    def orden_valor(v):
        return (v in ("Sin responsable", "Sin asignar", "Sin US", "Sin subtarea", "Otra versión"), orden_tpm(v), v)

    def desplegable(campo, rotulo, vals):
        ops = "".join(f'<option value="{escape(v, quote=True)}">{escape(v)}</option>' for v in sorted(vals, key=orden_valor))
        return (f'<label class="fc"><span>{escape(rotulo)}</span><select id="gs-f-{campo}" data-campo="{campo}">'
                f'<option value="">Todos</option>{ops}</select></label>')

    selects = (desplegable("r1", "Responsable 1", valores["r1"]) + desplegable("r2", "Responsable 2", valores["r2"])
               + "".join(desplegable(f"d-{t.lower()}", f"Diseño {t}", valores[t]) for t in COLUMNAS))
    cab1 = "".join(f'<th colspan="2">{t}</th>' for t in COLUMNAS)
    cab2 = "".join('<th class="ini">Diseño QA</th><th>[DEV] AT</th>' for _ in COLUMNAS)
    return f"""<div class="gs">
<div class="filtro" role="group" aria-label="Filtrar por [TPM] US Specification">{filtro}</div>
<div class="filtros" role="group" aria-label="Filtrar por columna">{selects}<button type="button" class="limpiar">Quitar filtros</button><span class="cuenta" aria-live="polite"></span></div>
<div class="wrap"><table><thead>
<tr><th class="fija" rowspan="2">GOSPECS · [TPM] · Responsables</th>{cab1}</tr>
<tr>{cab2}</tr></thead>
<tbody>{"".join(trs)}</tbody></table></div>
<p class="nota">{len(filas)} GOSPECS con fixVersion {version}. Diseño QA es la subtarea [QA] US Test Design, con quién la tiene; [DEV] AT es [DEV] Automation Test (antes [DEV] Acceptance tests). Cada estado enlaza a su subtarea y al pasar el ratón se ve la US. Las US de otras versiones salen con «Fix &lt;versión&gt;» y el estado de la US ({otras} en total); el aspa roja es que el GOSPECS no tiene ninguna US de esa tecnología. Orden por la [TPM]: Closed, Resolved, Reopened, Impeded, el resto, sin [TPM] y al final las US sin GOSPECS. Los filtros se combinan entre sí.</p>
<script>
(function(){{
  var gs=document.currentScript.parentNode, filas=gs.querySelectorAll('tbody tr:not([data-grupo])'),
      grupo=gs.querySelector('tr[data-grupo]'), bs=gs.querySelectorAll('.fb'), sels=gs.querySelectorAll('.filtros select'),
      cuenta=gs.querySelector('.cuenta'), tpm='todas';
  function aplicar(){{
    var n=0, sueltas=0;
    filas.forEach(function(tr){{
      var t=tr.dataset.tpm, ok=tpm==='todas' || t===tpm || (tpm==='con' && t!=='sin' && t!=='suelta');
      sels.forEach(function(s){{
        if(ok && s.value){{ ok=(tr.getAttribute('data-'+s.dataset.campo)||'').split('|').indexOf(s.value)>=0; }}
      }});
      tr.hidden=!ok; if(ok){{ n++; if(t==='suelta') sueltas++; }}
    }});
    if(grupo) grupo.hidden=!sueltas;
    cuenta.textContent='Se ven '+n+' de '+filas.length+' filas';
  }}
  bs.forEach(function(b){{ b.addEventListener('click', function(){{
    tpm=b.dataset.f;
    bs.forEach(function(x){{ x.setAttribute('aria-pressed', x===b ? 'true':'false'); }});
    aplicar();
  }}); }});
  sels.forEach(function(s){{ s.addEventListener('change', aplicar); }});
  gs.querySelector('.limpiar').addEventListener('click', function(){{
    sels.forEach(function(s){{ s.value=''; }}); bs[0].click();
  }});
  aplicar();
}})();
</script>
</div>
"""


def render_html(version, filas, sueltas, otras):
    todas = sum(len(r["us"]) for r in filas)
    return f"""<title>Seguimiento {version}</title>
<style>{CSS_BASE}{CSS_GS}</style>
<main>
<header><h1>Seguimiento de la {version} por GOSPECS</h1>
<p class="sub">{len(filas)} GOSPECS con fixVersion {version} · {todas} US enlazadas con Depends · {len(sueltas)} US de la versión sin GOSPECS · corte del {datetime.now():%d/%m/%Y %H:%M}</p></header>
{cuerpo_html(version, filas, sueltas, otras)}
</main>
"""


def fragmento_html(version, filas, sueltas, otras):
    """Pestaña para seguimiento_versiones_html.py --gospecs: los estilos de los componentes y el cuerpo."""
    return f"<style>{CSS_GS}</style>\n{cuerpo_html(version, filas, sueltas, otras)}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="27.03.100")
    ap.add_argument("--html", help="además, escribe la página HTML en esta ruta")
    ap.add_argument("--responsables", help="Excel de reparto de épicas JEFE (columna Jira y columnas Responsable…)")
    ap.add_argument("--fragmento", help="además, escribe la pestaña GOSPECS para seguimiento_versiones_html.py --gospecs")
    args = ap.parse_args()
    filas, sueltas, otras = datos(args.version, leer_responsables(args.responsables) if args.responsables else None)
    markdown(args.version, filas, sueltas, otras)
    if args.html:
        Path(args.html).write_text(render_html(args.version, filas, sueltas, otras), encoding="utf-8")
        print(f"\nHTML: {args.html}")
    if args.fragmento:
        Path(args.fragmento).write_text(fragmento_html(args.version, filas, sueltas, otras), encoding="utf-8")
        print(f"\nFragmento: {args.fragmento}")


if __name__ == "__main__":
    main()
