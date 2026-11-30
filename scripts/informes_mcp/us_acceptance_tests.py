#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Estado de las User Stories de una versión y de sus subtareas [DEV] Automation Test y [QA] US Test Design.

Por defecto saca dos subtareas, [DEV] Automation Test (antes [DEV] Acceptance tests) y [QA] US Test Design
(pedido del usuario el 26/11/2026); con --subtarea (repetible) se eligen otras. Consulta Jira por la REST API
(token de .env) e imprime en markdown, por subtarea, un resumen, el reparto por tecnología y una tabla por US
con su plataforma, su estado y el estado y assignee de la subtarea. Con --html escribe además una página HTML
sin esqueleto <html>/<body>, lista para publicarla como artifact de claude.ai: por subtarea, una barra
apilada por tecnología con un tramo por estado; cada tramo, cifra y aviso abre en Jira la búsqueda
(key in (...)) de esas subtareas.

Uso:
    python scripts/informes_mcp/us_acceptance_tests.py [--version 27.03.100]
        [--subtarea "<summary>" ...] [--html ruta.html]
"""
import argparse
import sys
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.parse import quote

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from jira_tc_report import jira_search  # noqa: E402

JIRA = "https://jira.tid.es/browse/"
JQL_URL = "https://jira.tid.es/issues/?jql="
# Renombrada el 04/11/2026 desde «[DEV] Acceptance tests» en la 26.11.100 y la 27.03.100;
# en versiones anteriores sigue el nombre viejo, que se busca como alias
DEV_ACCEPTANCE = "[DEV] Automation Test"
QA_TEST_DESIGN = "[QA] US Test Design"
ALIAS = {DEV_ACCEPTANCE: "[DEV] Acceptance tests"}
# Nombre corto para títulos y cabeceras; si la subtarea no está aquí se usa su summary sin el prefijo [XX]
ROTULOS = {DEV_ACCEPTANCE: "Automation Test", QA_TEST_DESIGN: "Diseño QA",
           "[QA] US Test Execution": "Ejecución QA"}
PLATAFORMAS = [("Mobile Android", "Android"), ("Mobile iOS", "iOS"), ("tvOS", "tvOS"),
               ("PC Client", "Web"), ("GoBFF", "BFF"), ("Chromecast", "Chromecast")]
TECNOLOGIAS = [col for _, col in PLATAFORMAS] + ["Sin componente"]
# Orden de presentación de la tabla: primero lo que bloquea, al final lo cerrado
ORDEN_ESTADO = {"impeded": 0, "open": 1, "in progress": 2, "code review": 3, "resolved": 4, "closed": 5}
# Orden de los tramos de cada barra: de lo hecho a lo bloqueado; «Sin subtarea» al final
ORDEN_TRAMOS = ["Closed", "Resolved", "Code Review", "In Progress", "Open", "Impeded"]
CLASE_ESTADO = {"closed": "closed", "resolved": "resolved", "code review": "review", "in progress": "progress",
                "open": "open", "impeded": "impeded"}
SIN_SUB = "Sin subtarea"
CERRADO = {"resolved", "closed"}


def rotulo(nombre):
    return ROTULOS.get(nombre) or nombre.split("]", 1)[-1].strip() or nombre


def buscar_subtarea(issue, nombre):
    """Subtarea de la US cuyo summary contiene `nombre`; si hay clones se prefiere la original."""
    nombres = [nombre] + ([ALIAS[nombre]] if nombre in ALIAS else [])
    subs = [s for s in issue["fields"].get("subtasks", []) if any(n in s["fields"]["summary"] for n in nombres)]
    subs.sort(key=lambda s: s["fields"]["summary"].strip() not in nombres)
    return subs[0] if subs else None


def assignees(claves):
    """{clave: displayName} de las subtareas (el campo subtasks no trae el assignee)."""
    res = {}
    claves = list(claves)
    for i in range(0, len(claves), 100):
        for s in jira_search(f'key in ({",".join(claves[i:i + 100])})', ["assignee"]):
            a = s["fields"].get("assignee")
            res[s["key"]] = a["displayName"] if a else None
    return res


def celda(texto):
    return " ".join(str(texto).split()).replace("|", "\\|")


def tecnologias(fila):
    """Tecnologías de la US (una US con varios componentes cuenta en cada una)."""
    return [p.strip() for p in fila["plat"].split(",")] if fila["plat"] != "—" else ["Sin componente"]


def clase(estado):
    return "none" if not estado or estado == SIN_SUB else CLASE_ESTADO.get(estado.lower(), "other")


def jql_url(claves):
    return JQL_URL + quote(f"key in ({','.join(sorted(set(claves)))}) ORDER BY key")


def texto_estado(e):
    return "US sin la subtarea" if e == SIN_SUB else e


CSS = """
/* Layout: cabecera; por subtarea una tarjeta con barras apiladas por tecnología, avisos y tabla de cifras; detalle plegado */
:root{--bg:#f4f6f9;--card:#fff;--fg:#18202e;--mut:#5d6779;--line:#dfe3ea;--grid:#e6eaf0;--link:#1b5fc7;
--s-closed:#1f7a45;--s-resolved:#6cc08b;--s-review:#7a5af0;--s-progress:#e0a526;--s-open:#e8702a;--s-impeded:#c8312b;--s-other:#8a94a6;--s-none:#d0d6e0;
--on-closed:#fff;--on-resolved:#0d2c18;--on-review:#fff;--on-progress:#2b1d00;--on-open:#2a1200;--on-impeded:#fff;--on-other:#fff;--on-none:#3b4453;
--sans:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;--mono:ui-monospace,"Cascadia Mono",Consolas,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#11151c;--card:#19202a;--fg:#e6e9ef;--mut:#9aa3b3;--line:#2a323f;--grid:#232a35;--link:#8fb4ff;
--s-closed:#3fae6c;--s-resolved:#8fd9a8;--s-review:#9d86ff;--s-progress:#f0bd4f;--s-open:#f48c4d;--s-impeded:#f06a62;--s-other:#7d879a;--s-none:#3a4352;
--on-closed:#06210f;--on-resolved:#06210f;--on-review:#140a3a;--on-progress:#2b1d00;--on-open:#2a1200;--on-impeded:#2a0504;--on-other:#0b0f16;--on-none:#d3d9e3;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#11151c;--card:#19202a;--fg:#e6e9ef;--mut:#9aa3b3;--line:#2a323f;--grid:#232a35;--link:#8fb4ff;
--s-closed:#3fae6c;--s-resolved:#8fd9a8;--s-review:#9d86ff;--s-progress:#f0bd4f;--s-open:#f48c4d;--s-impeded:#f06a62;--s-other:#7d879a;--s-none:#3a4352;
--on-closed:#06210f;--on-resolved:#06210f;--on-review:#140a3a;--on-progress:#2b1d00;--on-open:#2a1200;--on-impeded:#2a0504;--on-other:#0b0f16;--on-none:#d3d9e3;color-scheme:dark}
*{box-sizing:border-box}body{background:var(--bg);color:var(--fg);font:14px/1.45 var(--sans)}
main{max-width:1100px;margin:0 auto;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:24px 40px;display:grid;gap:22px}
h1{font-size:22px;margin:0;text-wrap:balance}h2{font-size:17px;margin:0;text-wrap:balance}
.sub{color:var(--mut);margin:4px 0 0}a{color:var(--link);text-decoration:none}a:hover,a:focus-visible{text-decoration:underline}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px;display:grid;gap:16px;min-width:0}
.cab{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 16px;align-items:baseline}.cab .sub{margin:0}
.leyenda{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:13px;color:var(--mut)}.leyenda span{display:inline-flex;align-items:center;gap:6px}
.sw{width:12px;height:12px;border-radius:3px;display:inline-block}
.barras{display:grid;gap:10px}
.fila{display:grid;grid-template-columns:96px minmax(0,1fr);gap:10px;align-items:center}
.fila>.tec{font-weight:600;font-size:13px;text-align:right}
.pista{display:flex;align-items:center;gap:8px;min-width:0;padding-block:2px;background:linear-gradient(90deg,var(--grid) 1px,transparent 1px) 0 0/25% 100%}
.barra{display:flex;gap:2px;height:28px;min-width:0}
.seg{display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:600;font-variant-numeric:tabular-nums;overflow:hidden;white-space:nowrap;text-decoration:none!important;min-width:3px}
.seg:first-child{border-radius:4px 0 0 4px}.seg:last-child{border-radius:0 4px 4px 0}.seg:only-child{border-radius:4px}
.seg:hover,.seg:focus-visible{box-shadow:inset 0 0 0 2px var(--fg);outline:none}
.total{font-size:12px;color:var(--mut);font-variant-numeric:tabular-nums;white-space:nowrap}
.closed{background:var(--s-closed);color:var(--on-closed)}.resolved{background:var(--s-resolved);color:var(--on-resolved)}.review{background:var(--s-review);color:var(--on-review)}
.progress{background:var(--s-progress);color:var(--on-progress)}.open{background:var(--s-open);color:var(--on-open)}.impeded{background:var(--s-impeded);color:var(--on-impeded)}
.other{background:var(--s-other);color:var(--on-other)}.none{background:var(--s-none);color:var(--on-none)}
.avisos{display:flex;flex-wrap:wrap;gap:8px}.aviso{border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:13px}.aviso b{font-variant-numeric:tabular-nums}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{padding:6px 10px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}th:first-child,td:first-child{text-align:left}
th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--mut);font-weight:600}td.cero{color:var(--mut)}
details{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 18px;min-width:0}summary{cursor:pointer;font-weight:600}
details table{min-width:900px;margin-top:10px}details td{text-align:left;white-space:normal;vertical-align:top}details td.k{font-family:var(--mono);font-size:13px;white-space:nowrap}
#tip{position:fixed;z-index:20;pointer-events:none;background:var(--fg);color:var(--bg);font-size:12px;padding:6px 9px;border-radius:6px;max-width:280px}
.nota{color:var(--mut);font-size:13px;margin:0}
@media (max-width:520px){.fila{grid-template-columns:1fr;gap:4px}.fila>.tec{text-align:left}}
"""

TIP_JS = """<script>
(function(){var tip=document.getElementById('tip');
function show(e,el){tip.textContent=el.dataset.tip;tip.hidden=false;var r=el.getBoundingClientRect();
var x=e?e.clientX:r.left+r.width/2,y=e?e.clientY:r.top;
tip.style.left=Math.max(8,Math.min(window.innerWidth-tip.offsetWidth-8,x-tip.offsetWidth/2))+'px';
tip.style.top=Math.max(8,y-tip.offsetHeight-12)+'px';}
function hide(){tip.hidden=true;}
document.querySelectorAll('.seg').forEach(function(el){
el.addEventListener('mousemove',function(e){show(e,el);});el.addEventListener('focus',function(){show(null,el);});
el.addEventListener('mouseleave',hide);el.addEventListener('blur',hide);});
})();</script>"""


def seccion(nombre, filas, qa):
    """Tarjeta de una subtarea: barras apiladas por tecnología (cada tramo abre su búsqueda), avisos y tabla."""
    corto = rotulo(nombre)
    ident = "s-" + "".join(c for c in corto.lower() if c.isalnum())
    datos = {}  # {tecnología: {estado: [claves]}}; la US sin subtarea aporta su propia clave
    for r in filas:
        for tec in tecnologias(r):
            datos.setdefault(tec, {}).setdefault(r["sub_estado"] or SIN_SUB, []).append(r["sub"] or r["key"])
    techs = [t for t in TECNOLOGIAS if t in datos]
    estados = [e for e in ORDEN_TRAMOS if any(e in datos[t] for t in techs)]
    estados += sorted({e for t in techs for e in datos[t]} - set(ORDEN_TRAMOS) - {SIN_SUB})
    if any(SIN_SUB in datos[t] for t in techs):
        estados.append(SIN_SUB)
    maximo = max(sum(len(v) for v in datos[t].values()) for t in techs)

    barras = []
    for t in techs:
        total = sum(len(v) for v in datos[t].values())
        segs = []
        for e in estados:
            claves = datos[t].get(e)
            if not claves:
                continue
            ancho = 100 * len(claves) / total
            tip = f"{t} · {texto_estado(e)}: {len(claves)} de {total} ({round(ancho)} %). Pincha para abrirlas en Jira."
            etiqueta = str(len(claves)) if len(claves) / maximo >= 0.035 else ""
            segs.append(f'<a class="seg {clase(e)}" style="flex:{len(claves)} 1 0" href="{escape(jql_url(claves))}" '
                        f'target="_blank" rel="noopener" data-tip="{escape(tip)}" aria-label="{escape(tip)}">{etiqueta}</a>')
        barras.append(f'<div class="fila"><span class="tec">{escape(t)}</span><div class="pista">'
                      f'<div class="barra" style="width:calc({100 * total / maximo:.2f}% - 40px)">{"".join(segs)}</div>'
                      f'<span class="total">{total}</span></div></div>')
    leyenda = "".join(f'<span><i class="sw {clase(e)}"></i>{escape(texto_estado(e))}</span>' for e in estados)

    cab = "".join(f"<th>{escape(texto_estado(e))}</th>" for e in estados)
    trs = []
    for t in techs:
        celdas = []
        for e in estados:
            claves = datos[t].get(e, [])
            celdas.append(f'<td><a href="{escape(jql_url(claves))}" target="_blank" rel="noopener">{len(claves)}</a></td>'
                          if claves else '<td class="cero">0</td>')
        tot = [c for v in datos[t].values() for c in v]
        trs.append(f"<tr><td>{escape(t)}</td>{''.join(celdas)}"
                   f'<td><a href="{escape(jql_url(tot))}" target="_blank" rel="noopener"><b>{len(tot)}</b></a></td></tr>')

    con = [r for r in filas if r["sub"]]
    entregadas = [r["sub"] for r in con
                  if r["estado"].lower() in CERRADO and (r["sub_estado"] or "").lower() in ("impeded", "open")]
    sin_asignar = [r["sub"] for r in con if not qa.get(r["sub"]) and (r["sub_estado"] or "").lower() not in CERRADO]
    sin_sub = [r["key"] for r in filas if not r["sub"]]

    def aviso(texto, claves):
        n = f"<b>{len(claves)}</b>"
        if not claves:
            return f'<span class="aviso">{texto} {n}</span>'
        return f'<a class="aviso" href="{escape(jql_url(claves))}" target="_blank" rel="noopener">{texto} {n}</a>'

    avisos = (aviso(f"US entregadas con {escape(corto)} en Open o Impeded", entregadas)
              + aviso("Sin cerrar y sin asignar", sin_asignar) + aviso("US sin la subtarea", sin_sub))
    return f"""<section class="card" aria-labelledby="{ident}">
<div class="cab"><h2 id="{ident}">{escape(nombre)} por tecnología</h2><p class="sub">{len(con)} subtareas · {len(sin_sub)} US sin ella</p></div>
<div class="leyenda">{leyenda}</div>
<div class="barras">{"".join(barras)}</div>
<div class="avisos">{avisos}</div>
<div class="wrap"><table><thead><tr><th>Tecnología</th>{cab}<th>Total</th></tr></thead><tbody>{"".join(trs)}</tbody></table></div>
</section>"""


def detalle(nombre, filas, qa):
    trs = []
    for r in filas:
        a = qa.get(r["sub"])
        asignada = escape(a) if a else ("<i>sin asignar</i>" if r["sub"] else "—")
        sub = f'<a href="{JIRA}{r["sub"]}" target="_blank" rel="noopener">{r["sub"]}</a>' if r["sub"] else "—"
        trs.append(f'<tr><td class="k"><a href="{JIRA}{r["key"]}" target="_blank" rel="noopener">{r["key"]}</a></td>'
                   f'<td>{escape(r["plat"])}</td><td>{escape(r["estado"])}</td><td>{escape(celda(r["summary"]))}</td>'
                   f'<td class="k">{sub}</td><td>{escape(r["sub_estado"] or SIN_SUB)}</td><td>{asignada}</td></tr>')
    return (f'<details><summary>Detalle por US · {escape(nombre)} ({len(filas)})</summary><div class="wrap"><table>'
            '<thead><tr><th>US</th><th>Tecnología</th><th>Estado US</th><th>Asunto</th><th>Subtarea</th><th>Estado</th>'
            f'<th>Asignada a</th></tr></thead><tbody>{"".join(trs)}</tbody></table></div></details>')


def render_html(version, por_subtarea, qa):
    """Página con una tarjeta de gráficos por subtarea; por_subtarea = [(nombre, filas)]."""
    n_us = len(por_subtarea[0][1])
    titulo = " y ".join(rotulo(n) for n, _ in por_subtarea)
    return f"""<title>Subtareas US {version}</title>
<meta name="claude:viewport-fit-sides" content="cover">
<style>{CSS}</style>
<main>
<header><h1>{escape(titulo)} de la {version} por tecnología</h1>
<p class="sub">{n_us} User Stories de GO y GOMOBILE · corte del {datetime.now():%d/%m/%Y %H:%M} · pincha en un tramo, una cifra o un aviso para abrir esas subtareas en Jira</p></header>
{"".join(seccion(n, f, qa) for n, f in por_subtarea)}
{"".join(detalle(n, f, qa) for n, f in por_subtarea)}
<p class="nota">Una US con varios componentes cuenta en cada tecnología. «US sin la subtarea» abre las propias US. Fuente: User Stories de GO y GOMOBILE con fixVersion {version}.</p>
</main>
<div id="tip" role="tooltip" hidden></div>
{TIP_JS}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="27.03.100")
    ap.add_argument("--subtarea", action="append",
                    help=f'summary de la subtarea; se puede repetir. Por defecto "{DEV_ACCEPTANCE}" y "{QA_TEST_DESIGN}"')
    ap.add_argument("--html", help="además, escribe la página HTML (gráficos por tecnología) en esta ruta")
    args = ap.parse_args()
    version = args.version
    nombres = args.subtarea or [DEV_ACCEPTANCE, QA_TEST_DESIGN]

    jql = (f'(project = "GO" OR project = "GOMOBILE") AND fixVersion = "{version}" '
           'AND resolution in (EMPTY, Fixed, Done) AND issuetype = "User Story"')
    us = jira_search(jql, ["summary", "status", "components", "subtasks"])

    por_subtarea = []
    for nombre in nombres:
        filas = []
        for u in us:
            f = u["fields"]
            comps = {c["name"] for c in f["components"]}
            plat = ", ".join(col for comp, col in PLATAFORMAS if comp in comps) or "—"
            st = buscar_subtarea(u, nombre)
            filas.append({"key": u["key"], "plat": plat, "estado": f["status"]["name"], "summary": f["summary"],
                          "sub": st["key"] if st else None, "sub_estado": st["fields"]["status"]["name"] if st else None})
        filas.sort(key=lambda r: (r["sub"] is None, ORDEN_ESTADO.get((r["sub_estado"] or "").lower(), 9),
                                  r["plat"], r["key"]))
        por_subtarea.append((nombre, filas))
    qa = assignees({r["sub"] for _, filas in por_subtarea for r in filas if r["sub"]})

    for nombre, filas in por_subtarea:
        con = [r for r in filas if r["sub"]]
        print(f"# US de la {version} y su subtarea {nombre}\n")
        print(f"- US: **{len(filas)}** · con la subtarea: **{len(con)}** · sin ella: **{len(filas) - len(con)}**")
        print("- Estado de las US: " + ", ".join(f"{e} {n}" for e, n in Counter(r["estado"] for r in filas).most_common()))
        print("- Estado de la subtarea: " + ", ".join(f"{e} {n}" for e, n in Counter(r["sub_estado"] for r in con).most_common()))
        print("- Por tecnología (una US con varios componentes cuenta en cada una):")
        for tec in TECNOLOGIAS:
            c = Counter(r["sub_estado"] or SIN_SUB for r in filas if tec in tecnologias(r))
            if c:
                print(f"  - {tec} ({sum(c.values())}): " + ", ".join(f"{e} {n}" for e, n in c.most_common()))
        print(f"\n| US | Plataforma | Estado US | Asunto | {rotulo(nombre)} | Estado subtarea | Asignada a |")
        print("|---|---|---|---|---|---|---|")
        for r in filas:
            sub = f"[{r['sub']}]({JIRA}{r['sub']})" if r["sub"] else "—"
            print(f"| [{r['key']}]({JIRA}{r['key']}) | {r['plat']} | {r['estado']} | {celda(r['summary'])[:80]} | {sub} | "
                  f"{r['sub_estado'] or SIN_SUB} | {celda(qa.get(r['sub']) or ('sin asignar' if r['sub'] else '—'))} |")
        print()
    if args.html:
        Path(args.html).write_text(render_html(version, por_subtarea, qa), encoding="utf-8")
        print(f"HTML: {args.html}")


if __name__ == "__main__":
    main()
