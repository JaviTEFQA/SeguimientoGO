"""Revisión del check AutoUSTest Done frente al comentario de la [DEV] Automation Test.

Para las US de una versión con la subtarea [DEV] Automation Test en Resolved o Closed,
compara lo que el desarrollador dice en los comentarios de esa subtarea (qué TCs quedan
cubiertos al 100 %, cuáles solo en parte) con el AutoUSTest Done (customfield_33700) de
los TCs en la tecnología de la US. Pedido del usuario el 27/11/2026.

Dos pasos, con la lectura de los comentarios en medio (la hace Claude, ver el skill
revisar-autoustest):

    # 1. Vuelca de Jira las US, los comentarios y los TCs; deja entrada_<tec>.json
    python scripts/informes_mcp/revisar_autoustest.py volcar --dir <carpeta>

    # 2. Con salida_<tec>.json ya escritos, cruza con el check y saca el listado y la página
    python scripts/informes_mcp/revisar_autoustest.py cruzar --dir <carpeta> --html <ruta>.html

Solo lee Jira; no cambia ningún check.
"""
import argparse
import html
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from jira_tc_report import jira_search  # noqa: E402
from refrescar_datos import test_cases, trozos  # noqa: E402

TODO = 100000
DEV_AT = "[DEV] Automation Test"
CERRADA = ("Resolved", "Closed")
# grupo de fichero -> (componente de la US, opción de AutoUSTest Done, label de automatizado, rótulo)
TECNOLOGIAS = {
    "android": ("Mobile Android", "Mobile Android", "AUTO_ACCEPTANCE_Android", "Android"),
    "ios": ("Mobile iOS", "Mobile iOS", "AUTO_ACCEPTANCE_iOS", "iOS"),
    "tvos": ("tvOS", "tvOS", "AUTO_ACCEPTANCE_tvOS", "tvOS"),
    "pc": ("PC Client", "PC Client", None, "PC"),
}
POR_COMP = {v[0]: k for k, v in TECNOLOGIAS.items()}
JIRA = "https://jira.tid.es/browse/"
JQL = "https://jira.tid.es/issues/?jql="


# ---------------------------------------------------------------- volcar

def volcar(version, carpeta):
    us = jira_search('(project = "GO" OR project = "GOMOBILE") AND issuetype = "User Story"'
                     f' AND fixVersion = "{version}"',
                     ["summary", "status", "components", "subtasks", "assignee", "issuelinks"], TODO)
    subs = {}
    for u in us:
        for s in u["fields"].get("subtasks", []):
            if DEV_AT in s["fields"]["summary"] and s["fields"]["status"]["name"] in CERRADA:
                subs[s["key"]] = u["key"]
    det = {}
    for b in trozos(subs):
        for s in jira_search(f"key in ({','.join(b)})", ["status", "assignee", "comment", "description"], TODO):
            det[s["key"]] = s
    filas, todos = [], set()
    for u in us:
        f = u["fields"]
        comps = [c["name"] for c in f["components"]]
        grupo = next((POR_COMP[c] for c in comps if c in POR_COMP), None)
        for s in f.get("subtasks", []):
            if s["key"] not in det or not grupo:
                continue
            d = det[s["key"]]["fields"]
            tcs = test_cases(f)
            todos.update(tcs)
            filas.append({"us": u["key"], "summary": f["summary"], "estado": f["status"]["name"], "grupo": grupo,
                          "us_assignee": (f.get("assignee") or {}).get("displayName"),
                          "at": s["key"], "at_estado": d["status"]["name"],
                          "at_assignee": (d.get("assignee") or {}).get("displayName"),
                          "descripcion": d.get("description"),
                          "comentarios": [{"autor": c["author"]["displayName"], "fecha": c["created"], "texto": c["body"]}
                                          for c in d["comment"]["comments"]],
                          "tcs": tcs})
    tc = {}
    for b in trozos(todos):
        for t in jira_search(f"key in ({','.join(b)})", ["summary", "status", "labels", "customfield_33700"], TODO):
            tf = t["fields"]
            tc[t["key"]] = {"summary": tf["summary"], "status": tf["status"]["name"], "labels": tf["labels"],
                            "auto": [o["value"] for o in tf.get("customfield_33700") or []]}
    carpeta.mkdir(parents=True, exist_ok=True)
    corte = datetime.now().strftime("%d/%m/%Y %H:%M")
    json.dump({"version": version, "corte": corte, "us": filas, "tc": tc},
              open(carpeta / "datos.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"# AutoUSTest Done frente al comentario · {version} · corte {corte}\n")
    print(f"- US con {DEV_AT} en Resolved/Closed: {len(filas)} · TCs enlazados: {len(tc)}")
    for g in TECNOLOGIAS:
        ent = [{k: r[k] for k in ("us", "summary", "at", "at_estado", "descripcion", "comentarios")}
               | {"tcs": {t: tc[t]["summary"] for t in r["tcs"] if t in tc}} for r in filas if r["grupo"] == g]
        json.dump(ent, open(carpeta / f"entrada_{g}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        chars = sum(len(c["texto"]) for e in ent for c in e["comentarios"])
        sin = sum(1 for e in ent if not e["comentarios"] and not e["descripcion"])
        print(f"- {TECNOLOGIAS[g][3]}: {len(ent)} US ({sin} sin comentario) · {chars} caracteres de comentarios"
              f" → entrada_{g}.json")


# ---------------------------------------------------------------- cruzar

def persona(r):
    """Quien tiene la subtarea; si está sin asignar, el assignee de la US."""
    if r["at_assignee"]:
        return r["at_assignee"].title(), False
    return (r["us_assignee"] or "sin asignar").title(), True


def cruzar(carpeta):
    datos = json.load(open(carpeta / "datos.json", encoding="utf-8"))
    tc = datos["tc"]
    por_at = {r["at"]: r for r in datos["us"]}
    res = {g: {"mal": [], "parciales": [], "sin_comentario": [], "ok": []} for g in TECNOLOGIAS}
    for g, (_, opcion, label, _) in TECNOLOGIAS.items():
        fichero = carpeta / f"salida_{g}.json"
        salida = json.load(open(fichero, encoding="utf-8")) if fichero.exists() else []
        if not fichero.exists() and any(r["grupo"] == g for r in datos["us"]):
            print(f"AVISO: falta {fichero.name}; {TECNOLOGIAS[g][3]} sale sin revisar", file=sys.stderr)
        for s in salida:
            r = por_at.get(s["at"])
            if not r:
                continue
            marcado = lambda t: t in tc and opcion in tc[t]["auto"]  # noqa: E731
            fila = {"r": r, "nota": s.get("nota") or "", "resumen": s.get("resumen") or "",
                    "falta": [t for t in s["completos"] if t in tc and not marcado(t)],
                    "con_label": [t for t in s["completos"] if t in tc and not marcado(t) and label
                                  and label in tc[t]["labels"]],
                    "sobra": [], "parciales": [],
                    "no_enlazados": sorted({t for t in s["completos"] if t not in tc}
                                           | {p["tc"] for p in s["parciales"] if p["tc"] not in tc})}
            for p in s["parciales"]:
                if p["tc"] in tc:
                    fila["parciales"].append({"tc": p["tc"], "falta": p.get("falta", ""), "check": marcado(p["tc"])})
                    if marcado(p["tc"]):
                        fila["sobra"].append(p["tc"])
            for n in s["no_cubiertos"]:
                if marcado(n["tc"]) and n["tc"] not in fila["sobra"]:
                    fila["sobra"].append(n["tc"])
            if not r["comentarios"] and not r["descripcion"]:
                res[g]["sin_comentario"].append(fila)
            elif fila["falta"] or fila["sobra"]:
                res[g]["mal"].append(fila)
            elif fila["parciales"]:
                res[g]["parciales"].append(fila)
            else:
                res[g]["ok"].append(fila)
    return datos, res


def corto(t):
    return t.replace("MULTISTC-", "")


def markdown(datos, res):
    print(f"# AutoUSTest Done frente al comentario de la {DEV_AT} · {datos['version']} · corte {datos['corte']}\n")
    for g, (_, _, label, rot) in TECNOLOGIAS.items():
        b = res[g]
        print(f"## {rot}: {len(b['mal'])} con el check mal · {len(b['sin_comentario'])} sin comentario · "
              f"{len(b['parciales'])} con parciales bien marcados · {len(b['ok'])} bien\n")
        if b["mal"]:
            print("| US | Subtarea | Persona | Falta check | Sobra check | Parciales |")
            print("|---|---|---|---|---|---|")
            for f in b["mal"]:
                r = f["r"]
                quien, de_us = persona(r)
                lab = f" (con {label}: {', '.join(map(corto, f['con_label']))})" if f["con_label"] else ""
                print(f"| {r['us']} | {r['at']} | {quien}{' (US)' if de_us else ''} | "
                      f"{', '.join(map(corto, f['falta'])) or '—'}{lab} | {', '.join(map(corto, f['sobra'])) or '—'} | "
                      f"{', '.join(corto(p['tc']) for p in f['parciales']) or '—'} |")
            print()
        if b["sin_comentario"]:
            print("Sin comentario en la subtarea: " + ", ".join(
                f"{f['r']['us']} ({persona(f['r'])[0]})" for f in b["sin_comentario"]) + "\n")
        if b["parciales"]:
            print("Parciales bien marcados: " + ", ".join(
                f"{f['r']['us']} ({len(f['parciales'])})" for f in b["parciales"]) + "\n")
        notas = [f for f in b["mal"] + b["parciales"] if f["nota"]]
        if notas:
            print("Notas de la lectura:")
            for f in notas:
                print(f"- {f['r']['us']}: {f['nota']}")
            print()


# ---------------------------------------------------------------- HTML

def e(s):
    return html.escape(str(s or ""), quote=True)


def a_jira(clave, texto=None):
    return f'<a href="{JIRA}{clave}" target="_blank" rel="noopener">{e(texto or clave)}</a>'


def a_jql(claves, texto):
    jql = quote(f"key in ({','.join(claves)}) ORDER BY key")
    return f'<a class="todos" href="{JQL}{jql}" target="_blank" rel="noopener">{e(texto)}</a>'


def lista_tcs(claves, clase, titulos=None, abrir=True):
    if not claves:
        return '<span class="mut">—</span>'
    chips = "".join(f'<a class="tc {clase}" href="{JIRA}{t}" target="_blank" rel="noopener"'
                    f' title="{e((titulos or {}).get(t, t))}">{corto(t)}</a>' for t in claves)
    extra = a_jql(claves, "abrir todos ↗") if abrir and len(claves) > 1 else ""
    return f'<div class="tcs">{chips}</div>{extra}'


def celda_persona(r):
    quien, de_us = persona(r)
    return f'{e(quien)}' + ('<small>subtarea sin asignar; assignee de la US</small>' if de_us else "")


def tabla_mal(filas, tc, label):
    if not filas:
        return '<p class="vacio">Ninguna US con el check mal.</p>'
    cuerpo = []
    for f in filas:
        r = f["r"]
        tit = {t: tc[t]["summary"] for t in tc}
        parc = {p["tc"]: f"{tc[p['tc']]['summary']} — falta: {p['falta']}" for p in f["parciales"]}
        aviso = (f'<small>Tienen el label {e(label)} pero no el check: {", ".join(map(corto, f["con_label"]))}</small>'
                 if f["con_label"] else "")
        nota = f'<details><summary>Nota</summary><p>{e(f["nota"])}</p></details>' if f["nota"] else ""
        cuerpo.append(
            f'<tr><td class="k">{a_jira(r["us"])}<small>{e(r["summary"][:70])}</small></td>'
            f'<td class="k">{a_jira(r["at"])}<small>{e(r["at_estado"])}</small></td>'
            f'<td>{celda_persona(r)}</td>'
            f'<td>{lista_tcs(f["falta"], "falta", tit)}{aviso}</td>'
            f'<td>{lista_tcs(f["sobra"], "sobra", parc)}</td>'
            f'<td>{lista_tcs([p["tc"] for p in f["parciales"]], "parcial", parc, abrir=False)}{nota}</td></tr>')
    return ('<div class="wrap"><table><thead><tr><th>User Story</th><th>Automation Test</th><th>Persona</th>'
            '<th title="El comentario lo da por cubierto al 100 % y no tiene el check">Falta el check</th>'
            '<th title="El comentario lo da por parcial o no cubierto y tiene el check">Sobra el check</th>'
            '<th title="Cobertura incompleta según el comentario; pasa el ratón para ver qué falta">Parciales</th>'
            '</tr></thead><tbody>' + "".join(cuerpo) + '</tbody></table></div>')


def tabla_sin_comentario(filas):
    if not filas:
        return '<p class="vacio">Todas las subtareas tienen comentario.</p>'
    cuerpo = "".join(
        f'<tr><td class="k">{a_jira(f["r"]["us"])}<small>{e(f["r"]["summary"][:70])}</small></td>'
        f'<td class="k">{a_jira(f["r"]["at"])}<small>{e(f["r"]["at_estado"])}</small></td>'
        f'<td>{celda_persona(f["r"])}</td><td class="n">{len(f["r"]["tcs"])}</td></tr>' for f in filas)
    return ('<div class="wrap"><table class="estrecha"><thead><tr><th>User Story</th><th>Automation Test</th>'
            '<th>Persona</th><th>TCs</th></tr></thead><tbody>' + cuerpo + '</tbody></table></div>')


CSS = """
/* Layout: cabecera con el criterio, una pestaña por tecnología; en cada una, cifras, US con el check mal y sin comentario */
:root{--bg:#f3f5f8;--card:#fff;--fg:#17202d;--mut:#5c6678;--line:#dde2ea;--acc:#2350b8;--accbg:#e8eefb;
--falta:#b0300f;--faltabg:#fde7df;--sobra:#7a4a00;--sobrabg:#fff0cc;--parc:#3a4a63;--parcbg:#e8ecf3;--ok:#16703c;
--sans:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;--mono:ui-monospace,"Cascadia Mono",Consolas,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#10141b;--card:#181e28;--fg:#e4e8ef;--mut:#98a2b3;--line:#2a313e;--acc:#8fb0ff;--accbg:#1b2743;
--falta:#ff9f85;--faltabg:#3d1d14;--sobra:#f3c46a;--sobrabg:#38290c;--parc:#c3cde0;--parcbg:#252d3a;--ok:#7fdc9c;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#10141b;--card:#181e28;--fg:#e4e8ef;--mut:#98a2b3;--line:#2a313e;--acc:#8fb0ff;--accbg:#1b2743;
--falta:#ff9f85;--faltabg:#3d1d14;--sobra:#f3c46a;--sobrabg:#38290c;--parc:#c3cde0;--parcbg:#252d3a;--ok:#7fdc9c;color-scheme:dark}
*{box-sizing:border-box}body{background:var(--bg);color:var(--fg);font:14px/1.45 var(--sans)}
main{max-width:1240px;margin:0 auto;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:24px 48px;display:grid;gap:18px}
h1{font-size:23px;margin:0;text-wrap:balance}h2{font-size:17px;margin:0}h3{font-size:15px;margin:0 0 8px;display:flex;gap:8px;align-items:baseline}
.sub{color:var(--mut);margin:4px 0 0;max-width:80ch}.cnt{color:var(--mut);font-weight:400;font-variant-numeric:tabular-nums}
a{color:var(--acc);text-decoration:none}a:hover,a:focus-visible{text-decoration:underline}a:focus-visible,.tab:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.criterio{background:var(--accbg);border-radius:10px;padding:12px 16px;display:grid;gap:6px}.criterio p{margin:0}
.ley{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px;color:var(--mut)}.ley span{display:inline-flex;gap:6px;align-items:center}
.tabs{display:flex;flex-wrap:wrap;gap:4px;border-bottom:1px solid var(--line)}
.tab{all:unset;cursor:pointer;padding:8px 14px;border-radius:8px 8px 0 0;color:var(--mut);font-weight:600;display:flex;gap:8px;align-items:baseline}
.tab:hover{color:var(--fg)}.tab[aria-selected="true"]{color:var(--acc);box-shadow:inset 0 -2px 0 var(--acc)}
.tab small{font-weight:500;font-size:12px;font-variant-numeric:tabular-nums}
.panel{display:grid;gap:18px}
.cifras{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.cifra{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px;display:grid;gap:2px}
.cifra span{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--mut);font-weight:600}
.cifra b{font-size:24px;font-variant-numeric:tabular-nums}.cifra small{color:var(--mut);font-size:12.5px}
.cifra.alerta b{color:var(--falta)}
.wrap{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:10px}
table{border-collapse:collapse;width:100%;min-width:980px}table.estrecha{min-width:640px}
th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}tbody tr:last-child td{border-bottom:0}
th{font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;color:var(--mut);white-space:nowrap}th[title]{cursor:help;text-decoration:underline dotted;text-underline-offset:3px}
td small{display:block;color:var(--mut);font-size:12px;font-family:var(--sans);white-space:normal;max-width:34ch}
td.k{font-family:var(--mono);font-size:12.5px;white-space:nowrap}td.n{font-variant-numeric:tabular-nums}
.tcs{display:flex;flex-wrap:wrap;gap:4px;max-width:340px}
.tc{font-family:var(--mono);font-size:12px;padding:1px 7px;border-radius:5px;font-variant-numeric:tabular-nums}
.tc:hover{text-decoration:none;box-shadow:inset 0 0 0 1px currentColor}
.tc.falta{background:var(--faltabg);color:var(--falta);font-weight:700}.tc.sobra{background:var(--sobrabg);color:var(--sobra);font-weight:700}
.tc.parcial{background:var(--parcbg);color:var(--parc)}
.todos{display:inline-block;margin-top:4px;font-size:12px}
.mut{color:var(--mut)}.vacio{color:var(--mut);margin:0;font-size:13px;background:var(--card);border:1px dashed var(--line);border-radius:10px;padding:12px 14px}
details{margin-top:6px;font-size:12.5px}summary{cursor:pointer;color:var(--acc)}details p{margin:4px 0 0;color:var(--mut);max-width:60ch}
"""

JS = """
(function(){
  const tabs=[...document.querySelectorAll('.tab')];
  function abre(id,foco){
    if(!document.getElementById('panel-'+id)) id=tabs[0].dataset.tab;
    tabs.forEach(t=>{const on=t.dataset.tab===id;t.setAttribute('aria-selected',on);t.tabIndex=on?0:-1;
      document.getElementById('panel-'+t.dataset.tab).hidden=!on; if(on&&foco)t.focus();});
  }
  tabs.forEach((t,i)=>{
    t.addEventListener('click',()=>{abre(t.dataset.tab);history.replaceState(null,'','#'+t.dataset.tab);});
    t.addEventListener('keydown',ev=>{const d=ev.key==='ArrowRight'?1:ev.key==='ArrowLeft'?-1:0;
      if(d){const n=tabs[(i+d+tabs.length)%tabs.length];abre(n.dataset.tab,true);history.replaceState(null,'','#'+n.dataset.tab);}});
  });
  window.addEventListener('hashchange',()=>abre(location.hash.slice(1)));
  abre(location.hash.slice(1));
})();
"""


def render_html(datos, res):
    tc = datos["tc"]
    total = Counter()
    for b in res.values():
        for k in b:
            total[k] += len(b[k])
    tabs, paneles = [], []
    for g, (_, opcion, label, rot) in TECNOLOGIAS.items():
        b = res[g]
        n = sum(len(v) for v in b.values())
        if not n:
            continue
        falta = sum(len(f["falta"]) for f in b["mal"])
        sobra = sum(len(f["sobra"]) for f in b["mal"])
        tabs.append(f'<button type="button" role="tab" class="tab" id="tab-{g}" data-tab="{g}" aria-controls="panel-{g}">'
                    f'{rot}<small>{len(b["mal"])} mal · {len(b["sin_comentario"])} sin com.</small></button>')
        paneles.append(
            f'<div class="panel" role="tabpanel" id="panel-{g}" aria-labelledby="tab-{g}" hidden>'
            f'<h2>{rot} · opción «{e(opcion)}» de AutoUSTest Done</h2>'
            f'<div class="cifras">'
            f'<div class="cifra alerta"><span>US con el check mal</span><b>{len(b["mal"])}</b><small>de {n} revisadas</small></div>'
            f'<div class="cifra"><span>TCs sin el check</span><b>{falta}</b><small>cubiertos al 100 % según el comentario</small></div>'
            f'<div class="cifra"><span>TCs con check de más</span><b>{sobra}</b><small>parciales o no cubiertos</small></div>'
            f'<div class="cifra"><span>Sin comentario</span><b>{len(b["sin_comentario"])}</b><small>no se puede contrastar</small></div>'
            f'</div>'
            f'<section><h3>US con el check mal <span class="cnt">{len(b["mal"])}</span></h3>{tabla_mal(b["mal"], tc, label)}</section>'
            f'<section><h3>Subtarea sin comentario <span class="cnt">{len(b["sin_comentario"])}</span></h3>'
            f'{tabla_sin_comentario(b["sin_comentario"])}</section>'
            # Las US con parciales y el check bien puesto no salen en la página: no hay nada que corregir
            # (pedido del usuario el 29/11/2026). Solo se cuentan.
            f'<p class="sub">Las otras {len(b["parciales"]) + len(b["ok"])} US tienen el check coherente con el comentario.</p></div>')
    revisadas = sum(total.values())
    return (f'<title>AutoUSTest Done {e(datos["version"])}</title>\n'
            '<meta name="claude:viewport-fit-sides" content="cover">\n'
            f'<style>{CSS}</style>\n<main>'
            f'<header><h1>AutoUSTest Done frente al comentario de la Automation Test · {e(datos["version"])}</h1>'
            f'<p class="sub">{revisadas} User Stories con la subtarea {e(DEV_AT)} en Resolved o Closed · corte del {e(datos["corte"])} · '
            f'{total["mal"]} con el check mal, {total["sin_comentario"]} sin comentario</p></header>'
            '<section class="criterio"><p>El check de AutoUSTest Done va solo en los TCs que el comentario de la subtarea da por '
            'cubiertos al 100 % en la tecnología de la US. Un TC con cobertura parcial (algún Test Data, paso o parte E2E sin '
            'automatizar) no lleva el check.</p>'
            '<div class="ley"><span><span class="tc falta">falta</span> cubierto al 100 % sin el check</span>'
            '<span><span class="tc sobra">sobra</span> parcial o no cubierto con el check</span>'
            '<span><span class="tc parcial">parcial</span> cobertura incompleta; pasa el ratón para ver qué falta</span></div></section>'
            f'<div class="tabs" role="tablist" aria-label="Tecnología">{"".join(tabs)}</div>{"".join(paneles)}'
            f'</main>\n<script>{JS}</script>\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="paso", required=True)
    v = sub.add_parser("volcar")
    v.add_argument("--version", default="27.03.100")
    v.add_argument("--dir", required=True, type=Path)
    c = sub.add_parser("cruzar")
    c.add_argument("--dir", required=True, type=Path)
    c.add_argument("--html", type=Path)
    args = ap.parse_args()
    if args.paso == "volcar":
        volcar(args.version, args.dir)
        return
    datos, res = cruzar(args.dir)
    markdown(datos, res)
    json.dump({g: {k: [{"us": f["r"]["us"], "at": f["r"]["at"], "persona": persona(f["r"])[0], "falta": f["falta"],
                        "sobra": f["sobra"], "parciales": f["parciales"], "nota": f["nota"]} for f in v]
                   for k, v in b.items()} for g, b in res.items()},
              open(args.dir / "resultado.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if args.html:
        args.html.write_text(render_html(datos, res), encoding="utf-8")
        print(f"HTML: {args.html}")


if __name__ == "__main__":
    main()
