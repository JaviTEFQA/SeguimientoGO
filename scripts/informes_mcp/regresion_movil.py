#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regresión (Android, iOS, tvOS y PC) de una versión: ejecuciones RFA y bugs.

Para cada plataforma consulta Jira y vuelca:
  - Las ejecuciones con label RFA_<versión>_<Android|iOS|tvOS> por estado. En PC, las
    subtareas de los TCs de regresión de PC Client no cerrados con label RFA_<versión>_Web,
    más las RFA_<versión>_Web_Aut que están en Passed.
  - Los Bugs y Sub-Bugs con fix version <versión> y el componente de la plataforma
    que no están en Resolved ni Closed.
  - Los que están en Resolved.

Saca el resumen en markdown por consola y, con --html, la página con una pestaña
por plataforma: rosco de las RFA (cada estado abre su búsqueda en Jira) y las dos tablas.

Uso:
    python scripts/informes_mcp/regresion_movil.py
    python scripts/informes_mcp/regresion_movil.py --version 26.11.100 --html <salida>.html
"""
import argparse
import html
import math
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from jira_tc_report import JIRA_BASE_URL  # noqa: E402
from seguimiento_diario import TIPOS_BUG, buscar, corto, tabla  # noqa: E402

# clave, título, componente de Jira, sufijo del label RFA
PLATAFORMAS = (("android", "Android", "Mobile Android", "Android"),
               ("ios", "iOS", "Mobile iOS", "iOS"),
               ("tvos", "tvOS", "tvOS", "tvOS"),
               ("pc", "PC", "PC Client", "Web"))
# PC: ejecuciones manuales RFA_<v>_Web más las automáticas RFA_<v>_Web_Aut ya en Passed,
# solo de TCs de regresión de PC Client que no están cerrados.
JQL_RFA_PC = ("issueFunction in subtasksOf('project = MULTISTC AND issuetype = \"Test Case\" AND status not in (closed) "
              "AND Regression in (regression) AND affectedVersion = \"PC Client\"') "
              "AND (labels = \"RFA_{v}_Web\" OR (labels = \"RFA_{v}_Web_Aut\" AND status = Passed))")
ESTADOS = ("Passed", "Failed", "Impeded", "Pending")
CAMPOS_BUG = ["summary", "issuetype", "status", "priority", "parent", "assignee", "reporter", "updated", "components"]
PRIORIDAD = {"Blocker": 0, "Critical": 1, "Major": 2, "Minor": 3, "Trivial": 4}
E = html.escape


def jql_url(jql):
    return f"{JIRA_BASE_URL}/issues/?jql={quote(jql)}"


def nombre(persona):
    return persona["displayName"] if persona else None


def datos_plataforma(version, comp, sufijo):
    label = f"RFA_{version}_{sufijo}"
    jql_rfa = f'labels = "{label}"'
    if comp == "PC Client":
        label += " + _Aut en Passed"
        jql_rfa = f"({JQL_RFA_PC.format(v=version)})"
    ejec = buscar(jql_rfa, ["status"])
    cnt = Counter(e["fields"]["status"]["name"] for e in ejec)
    base = f'issuetype in {TIPOS_BUG} AND fixVersion = "{version}" AND component = "{comp}"'
    jql_abiertos = f"{base} AND status not in (Resolved, Closed)"
    jql_resueltos = f"{base} AND status = Resolved"

    def filas(jql):
        out = []
        for b in buscar(jql, CAMPOS_BUG):
            f = b["fields"]
            out.append({"key": b["key"], "tipo": f["issuetype"]["name"], "estado": f["status"]["name"],
                        "prioridad": (f.get("priority") or {}).get("name") or "—",
                        "padre": (f.get("parent") or {}).get("key"),
                        "assignee": nombre(f.get("assignee")), "reporter": nombre(f.get("reporter")),
                        "actualizado": f["updated"][:10], "asunto": f["summary"]})
        return sorted(out, key=lambda x: (PRIORIDAD.get(x["prioridad"], 9), x["actualizado"]), reverse=False)

    abiertos = filas(jql_abiertos)
    resueltos = sorted(filas(jql_resueltos), key=lambda x: x["actualizado"], reverse=True)
    return {"label": label, "jql_rfa": jql_rfa, "cnt": cnt, "total": len(ejec),
            "jql_abiertos": jql_abiertos, "abiertos": abiertos,
            "jql_resueltos": jql_resueltos, "resueltos": resueltos}


def orden_estados(cnt):
    return list(ESTADOS) + sorted(k for k in cnt if k not in ESTADOS)


# ---------- consola ----------

def markdown(version, datos, corte):
    print(f"# Regresión {version}\n\nCorte: {corte}\n")
    for clave, titulo, comp, _ in PLATAFORMAS:
        d = datos[clave]
        print(f"## {titulo}\n")
        reparto = " · ".join(f"{k} {d['cnt'].get(k, 0)}" for k in orden_estados(d["cnt"]))
        print(f"- Ejecuciones {d['label']}: {d['total']} · {reparto}")
        print(f"- Bugs sin resolver (fix {version}, {comp}): {len(d['abiertos'])} · "
              f"{dict(Counter(b['estado'] for b in d['abiertos']))}")
        print(f"- Bugs en Resolved: {len(d['resueltos'])}\n")
        for tit, lista in (("Bugs y Sub-Bugs sin resolver", d["abiertos"]), ("Bugs y Sub-Bugs en Resolved", d["resueltos"])):
            print(f"### {tit} ({len(lista)})\n")
            tabla(["Bug", "Tipo", "Estado", "Prioridad", "US padre", "Assignee", "Actualizado", "Asunto"],
                        [[b["key"], b["tipo"], b["estado"], b["prioridad"], b["padre"] or "—",
                          b["assignee"] or "sin asignar", b["actualizado"], corto(b["asunto"])] for b in lista])
            print()


# ---------- HTML ----------

COLOR = {"Passed": "var(--sP)", "Failed": "var(--sF)", "Impeded": "var(--sI)", "Pending": "var(--sPe)"}


def rosco(d):
    """Rosco SVG por estado; cada segmento y cada fila de la leyenda abren su búsqueda en Jira."""
    cnt, tot = d["cnt"], d["total"]
    r, cx = 54, 80
    circ = 2 * math.pi * r
    ini, arcos, ley = 0.0, [], []
    for k in orden_estados(cnt):
        n = cnt.get(k, 0)
        jql = f'{d["jql_rfa"]} AND status = "{k}" ORDER BY key'
        col = COLOR.get(k, "var(--sX)")
        if n and tot:
            lon = circ * n / tot
            hueco = 2 if n < tot else 0
            arcos.append(
                f'<a href="{E(jql_url(jql))}" target="_blank" rel="noopener" aria-label="{k}: {n}">'
                f'<circle r="{r}" cx="{cx}" cy="{cx}" fill="none" stroke="{col}" stroke-width="20" '
                f'stroke-dasharray="{max(lon - hueco, 0.5):.2f} {circ:.2f}" stroke-dashoffset="{-ini:.2f}" '
                f'transform="rotate(-90 {cx} {cx})"><title>{k}: {n} de {tot} ({100 * n / tot:.1f} %)</title></circle></a>')
            ini += lon
        pct = f"{100 * n / tot:.1f} %".replace(".", ",") if tot else "—"
        cuerpo = f'<i style="background:{col}"></i><span>{E(k)}</span><b>{n}</b><em>{pct}</em>'
        ley.append(f'<li><a href="{E(jql_url(jql))}" target="_blank" rel="noopener">{cuerpo}</a></li>' if n
                   else f'<li class="vac">{cuerpo}</li>')
    if not tot:
        arcos.append(f'<circle r="{r}" cx="{cx}" cy="{cx}" fill="none" stroke="var(--line)" stroke-width="20"></circle>')
    hechas = tot - cnt.get("Pending", 0)
    pct_p = f"{100 * cnt.get('Passed', 0) / tot:.0f}%" if tot else "—"
    todas = jql_url(d["jql_rfa"] + " ORDER BY status, key")
    return (f'<figure class="rosco"><svg viewBox="0 0 160 160" role="img" aria-label="{E(d["label"])}: {pct_p} en Passed">'
            f'{"".join(arcos)}<text x="{cx}" y="{cx - 2}" class="pct">{pct_p}</text>'
            f'<text x="{cx}" y="{cx + 18}" class="lbl">Passed</text></svg>'
            f'<figcaption><a class="lab" href="{E(todas)}" target="_blank" rel="noopener">{E(d["label"])}</a>'
            f'<span class="meta">{tot} ejecuciones · {hechas} ejecutadas · {cnt.get("Pending", 0)} en Pending</span>'
            f'<ul class="ley">{"".join(ley)}</ul></figcaption></figure>')


def chip(estado):
    c = {"Resolved": "ok", "Impeded": "bad", "Reopened": "bad", "Open": "warn", "In Progress": "info",
         "Code Review": "info"}.get(estado, "na")
    return f'<span class="b {c}">{E(estado)}</span>'


def prio(p):
    c = {"Blocker": "bad", "Critical": "bad", "Major": "warn"}.get(p, "na")
    return f'<span class="p {c}">{E(p)}</span>'


def enlace(k):
    return f'<a href="{JIRA_BASE_URL}/browse/{k}" target="_blank" rel="noopener">{k}</a>' if k else '<span class="mut">—</span>'


def tabla_bugs(titulo, lista, jql, vacio):
    cab = (f'<h3>{titulo} <span class="cnt">{len(lista)}</span>'
           f'<a class="jira" href="{E(jql_url(jql + " ORDER BY priority DESC, updated DESC"))}" target="_blank" rel="noopener">Abrir en Jira ↗</a></h3>')
    if not lista:
        return f'<section>{cab}<p class="vacio">{vacio}</p></section>'
    filas = "".join(
        f'<tr><td class="k">{enlace(b["key"])}</td><td>{E(b["tipo"])}</td><td>{chip(b["estado"])}</td>'
        f'<td>{prio(b["prioridad"])}</td><td class="k">{enlace(b["padre"])}</td>'
        f'<td>{E(b["assignee"]) if b["assignee"] else "<span class=mut>sin asignar</span>"}</td>'
        f'<td class="n">{b["actualizado"]}</td><td class="as">{E(b["asunto"])}</td></tr>' for b in lista)
    return (f'<section>{cab}<div class="wrap"><table><thead><tr><th>Bug</th><th>Tipo</th><th>Estado</th>'
            f'<th>Prioridad</th><th>US padre</th><th>Assignee</th><th>Actualizado</th><th>Asunto</th></tr></thead>'
            f'<tbody>{filas}</tbody></table></div></section>')


CSS = """
/* Layout: una pestaña por plataforma; arriba el rosco de las RFA, debajo las dos tablas de bugs */
:root{--bg:#f3f5f7;--card:#fff;--fg:#18202c;--mut:#5d6776;--line:#dce1e8;--acc:#1f5fbf;--accbg:#e7effb;
--ok:#e1f3e7;--okf:#146c38;--warn:#fff1d2;--warnf:#7d5400;--bad:#fde4e1;--badf:#ad2318;--info:#e6eefb;--infof:#1f4f9c;--na:#eceff3;--naf:#4d5767;
--sP:#2f9e5b;--sF:#d6453b;--sI:#e08a1e;--sPe:#c3c9d3;--sX:#7b6fc4;
--sans:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;--mono:ui-monospace,"Cascadia Mono",Consolas,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#10141a;--card:#181d26;--fg:#e3e8ef;--mut:#97a0b0;--line:#29303c;--acc:#8fb2ff;--accbg:#1b2742;
--ok:#12331f;--okf:#7fdc9c;--warn:#36290d;--warnf:#f2c46b;--bad:#3a1917;--badf:#f59a96;--info:#1a2846;--infof:#9dbcff;--na:#232933;--naf:#b3bbca;
--sP:#4cc27e;--sF:#ef6b60;--sI:#f0a43f;--sPe:#4a5262;--sX:#a99cf0;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#10141a;--card:#181d26;--fg:#e3e8ef;--mut:#97a0b0;--line:#29303c;--acc:#8fb2ff;--accbg:#1b2742;
--ok:#12331f;--okf:#7fdc9c;--warn:#36290d;--warnf:#f2c46b;--bad:#3a1917;--badf:#f59a96;--info:#1a2846;--infof:#9dbcff;--na:#232933;--naf:#b3bbca;
--sP:#4cc27e;--sF:#ef6b60;--sI:#f0a43f;--sPe:#4a5262;--sX:#a99cf0;color-scheme:dark}
*{box-sizing:border-box}body{background:var(--bg);color:var(--fg);font:14px/1.45 var(--sans)}
main{max-width:1240px;margin:0 auto;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:24px 48px;display:grid;gap:18px}
h1{font-size:24px;margin:0;text-wrap:balance}h2{font-size:18px;margin:0}
h3{font-size:15px;margin:0 0 8px;display:flex;flex-wrap:wrap;gap:8px;align-items:baseline}
.sub{color:var(--mut);margin:4px 0 0}.cnt{color:var(--mut);font-weight:400;font-variant-numeric:tabular-nums}
a{color:var(--acc);text-decoration:none}a:hover,a:focus-visible{text-decoration:underline}
a:focus-visible,.tab:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.jira{margin-left:auto;font-size:12.5px;font-weight:600}
.tabs{display:flex;flex-wrap:wrap;gap:4px;border-bottom:1px solid var(--line)}
.tab{all:unset;cursor:pointer;padding:8px 14px;border-radius:8px 8px 0 0;color:var(--mut);font-weight:600;display:flex;gap:8px;align-items:baseline}
.tab:hover{color:var(--fg)}.tab[aria-selected="true"]{color:var(--acc);box-shadow:inset 0 -2px 0 var(--acc)}
.tab small{font-weight:500;font-size:12px;color:var(--mut);font-variant-numeric:tabular-nums}
.panel{display:grid;gap:18px}
.top{display:grid;grid-template-columns:minmax(0,auto) minmax(0,1fr);gap:14px;align-items:stretch}
@media (max-width:760px){.top{grid-template-columns:minmax(0,1fr)}}
.rosco{margin:0;display:flex;flex-wrap:wrap;align-items:center;gap:14px 24px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 18px}
.rosco svg{width:160px;height:160px;flex:none}.rosco text{text-anchor:middle;fill:var(--fg);font-family:var(--sans)}
.rosco circle{transition:stroke-width .15s}.rosco a:hover circle,.rosco a:focus-visible circle{stroke-width:24}
.rosco .pct{font-size:28px;font-weight:700;font-variant-numeric:tabular-nums}.rosco .lbl{font-size:11px;fill:var(--mut);text-transform:uppercase;letter-spacing:.06em}
.rosco figcaption{display:grid;gap:6px;min-width:0}.lab{font-family:var(--mono);font-weight:700;font-size:14px}
.meta{font-size:12.5px;color:var(--mut);font-variant-numeric:tabular-nums}
.ley{margin:2px 0 0;padding:0;list-style:none;display:grid;gap:2px;min-width:220px}
.ley a,.ley li.vac{display:grid;grid-template-columns:12px 1fr auto 64px;gap:8px;align-items:center;padding:3px 6px;border-radius:6px;color:var(--fg)}
.ley a:hover{background:var(--accbg);text-decoration:none}.ley li.vac{color:var(--mut)}
.ley i{width:12px;height:12px;border-radius:3px;display:block}.ley b,.ley em{font-variant-numeric:tabular-nums;text-align:right}.ley em{font-style:normal;color:var(--mut);font-size:12.5px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;align-content:start}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px;display:grid;gap:2px}
.kpi span{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--mut);font-weight:600}
.kpi b{font-size:24px;font-variant-numeric:tabular-nums}.kpi small{color:var(--mut);font-size:12.5px}
.wrap{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:10px}
table{border-collapse:collapse;width:100%;min-width:900px}th,td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
tbody tr:last-child td{border-bottom:0}tbody tr:hover td{background:var(--accbg)}
th{font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;color:var(--mut);white-space:nowrap}
td.k{font-family:var(--mono);font-size:12.5px;white-space:nowrap}td.n{font-variant-numeric:tabular-nums;white-space:nowrap}td.as{min-width:320px}
.mut{color:var(--mut)}
.b,.p{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap}
.p{border-radius:4px}
.ok{background:var(--ok);color:var(--okf)}.warn{background:var(--warn);color:var(--warnf)}.bad{background:var(--bad);color:var(--badf)}
.info{background:var(--info);color:var(--infof)}.na{background:var(--na);color:var(--naf)}
.vacio{color:var(--mut);margin:0;font-size:13px;background:var(--card);border:1px dashed var(--line);border-radius:10px;padding:12px 14px}
@media (prefers-reduced-motion:reduce){.rosco circle{transition:none}}
"""

JS = """
<script>
(function(){
  const tabs=[...document.querySelectorAll('.tab')];
  function abre(id,foco){
    if(!document.getElementById('panel-'+id)) id=tabs[0].dataset.tab;
    tabs.forEach(t=>{const on=t.dataset.tab===id;t.setAttribute('aria-selected',on);t.tabIndex=on?0:-1;
      document.getElementById('panel-'+t.dataset.tab).hidden=!on; if(on&&foco)t.focus();});
  }
  tabs.forEach((t,i)=>{
    t.addEventListener('click',()=>{abre(t.dataset.tab);history.replaceState(null,'','#'+t.dataset.tab);});
    t.addEventListener('keydown',e=>{const d=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;
      if(d){const n=tabs[(i+d+tabs.length)%tabs.length];abre(n.dataset.tab,true);history.replaceState(null,'','#'+n.dataset.tab);}});
  });
  window.addEventListener('hashchange',()=>abre(location.hash.slice(1)));
  abre(location.hash.slice(1));
})();
</script>
"""


def pagina(version, datos, corte):
    tabs, paneles = [], []
    for i, (clave, titulo, comp, _) in enumerate(PLATAFORMAS):
        d = datos[clave]
        tabs.append(f'<button type="button" role="tab" class="tab" id="tab-{clave}" data-tab="{clave}" '
                    f'aria-controls="panel-{clave}" aria-selected="{"true" if i == 0 else "false"}">{titulo}'
                    f'<small>{len(d["abiertos"])} bugs abiertos</small></button>')
        sin_asignar = sum(1 for b in d["abiertos"] if not b["assignee"])
        graves = sum(1 for b in d["abiertos"] if b["prioridad"] in ("Blocker", "Critical"))
        hechas = d["total"] - d["cnt"].get("Pending", 0)
        kpis = (f'<div class="kpis">'
                f'<div class="kpi"><span>RFA ejecutadas</span><b>{hechas}</b><small>de {d["total"]} ejecuciones</small></div>'
                f'<div class="kpi"><span>Failed + Impeded</span><b>{d["cnt"].get("Failed", 0) + d["cnt"].get("Impeded", 0)}</b>'
                f'<small>{d["cnt"].get("Failed", 0)} Failed · {d["cnt"].get("Impeded", 0)} Impeded</small></div>'
                f'<div class="kpi"><span>Bugs sin resolver</span><b>{len(d["abiertos"])}</b>'
                f'<small>{graves} Blocker o Critical · {sin_asignar} sin asignar</small></div>'
                f'<div class="kpi"><span>Bugs en Resolved</span><b>{len(d["resueltos"])}</b><small>pendientes de verificar</small></div>'
                f'</div>')
        paneles.append(
            f'<div class="panel" role="tabpanel" id="panel-{clave}" aria-labelledby="tab-{clave}"{"" if i == 0 else " hidden"}>'
            f'<h2>{version} · {titulo}</h2>'
            f'<div class="top">{rosco(d)}{kpis}</div>'
            + tabla_bugs("Bugs y Sub-Bugs sin resolver", d["abiertos"], d["jql_abiertos"],
                         f"No hay bugs de {comp} con fix {version} fuera de Resolved y Closed.")
            + tabla_bugs("Bugs y Sub-Bugs en Resolved", d["resueltos"], d["jql_resueltos"],
                         f"No hay bugs de {comp} con fix {version} en Resolved.")
            + "</div>")
    return (f'<title>Regresión {version}</title>\n'
            f'<meta name="claude:viewport-fit-sides" content="cover">\n<style>{CSS}</style>\n<main>'
            f'<header><h1>Regresión {version}</h1>'
            f'<p class="sub">Ejecuciones RFA y bugs con fix version {version} de Android, iOS, tvOS y PC · corte del {corte} · '
            f'pulsa un estado del rosco o de la leyenda para abrir esas ejecuciones en Jira</p></header>'
            f'<div class="tabs" role="tablist" aria-label="Plataforma">{"".join(tabs)}</div>'
            f'{"".join(paneles)}</main>{JS}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default="26.11.100")
    ap.add_argument("--html", help="ruta del HTML a generar")
    a = ap.parse_args()
    corte = datetime.now().strftime("%d/%m/%Y %H:%M")
    datos = {clave: datos_plataforma(a.version, comp, suf) for clave, _, comp, suf in PLATAFORMAS}
    markdown(a.version, datos, corte)
    if a.html:
        Path(a.html).write_text(pagina(a.version, datos, corte), encoding="utf-8")
        print(f"HTML: {a.html}")


if __name__ == "__main__":
    main()
