"""Propuesta de quién ejecuta las US de una versión: dueño de la subtarea [QA] US Test Execution.

Para cada US de la versión en el estado pedido (Resolved por defecto) dice quién tiene la
[QA] US Test Execution y, para las que no la tienen asignada, propone a alguien con este orden:

  1. Misma funcionalidad: quien ya tiene la US hermana (mismo título sin el prefijo de plataforma).
  2. Diseño: quien tiene la [QA] US Test Design de esa funcionalidad.
  3. Histórico: quien más ha ejecutado esa JEFE en otras versiones (US con [JEFE-xxx] en el título).
  4. R1 y R2 de la JEFE en el CSV de responsables.
  5. Misma épica JEFE en la versión: quien más ejecuciones lleva de esa JEFE en la versión.
  6. Por carga: la persona activa con menos carga que pueda esa plataforma.

Entre el diseño y el histórico entra quien solo hace esa plataforma (p. ej. solo Web), por su carga.
Cada funcionalidad (mismo título sin el prefijo de plataforma) va entera a una persona que pueda
todas sus plataformas sin pasar del tope; si nadie puede, se reparte por plataforma.

Salta a quien no puede la plataforma, está de baja o no ejecuta (datos/equipo_qa.json) y,
si pasa del tope de carga, prueba el siguiente candidato.

Solo lee Jira, salvo con --asignar, que asigna las subtareas de una propuesta ya revisada.

Uso:
  python proponer_ejecucion.py [--version 27.03.100] [--estado Resolved] [--tope 16]
                               [--md salida.md] [--json salida.json] [--html pagina.html]
  python proponer_ejecucion.py --asignar salida.json [--si]
"""
import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import requests

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path[:0] = [str(RAIZ), str(AQUI)]
from jira_tc_report import JIRA_BASE_URL, SSL_VERIFY, get_headers, jira_search  # noqa: E402
from refrescar_datos import TODO, nombre, subtareas_qa  # noqa: E402

DATOS = AQUI / "datos"
RE_JEFE = re.compile(r"JEFE[\s-]*(\d+)", re.I)
RE_PREFIJO = re.compile(r"^(\[[^\]]*\]\s*)?(Web|BFF|Android|iOS|tvOS|Chromecast|CC)[\.\s:-]+", re.I)
PLAT = {"Mobile Android": "Android", "Mobile iOS": "iOS", "tvOS": "tvOS", "PC Client": "Web",
        "GoBFF": "BFF", "Chromecast": "Chromecast"}
PROYECTOS = '("GO", "GOMOBILE")'


def persona(issue):
    a = issue["fields"].get("assignee")
    return nombre(a).title() if a else None


def plataformas(f):
    return [PLAT[c["name"]] for c in f.get("components") or [] if c["name"] in PLAT] or ["?"]


def jefes(texto):
    return sorted({f"JEFE-{n}" for n in RE_JEFE.findall(texto or "")})


def funcionalidad(titulo):
    t = re.sub(r"\s+", " ", titulo or "").strip()
    return re.sub(r"^[-\s]+", "", RE_PREFIJO.sub("", t))


class Equipo:
    def __init__(self, ruta):
        d = json.load(open(ruta, encoding="utf-8")) if Path(ruta).exists() else {}
        self.personas = {k.title(): v for k, v in d.get("personas", {}).items()}
        self.alias = {k: v.title() for k, v in d.get("alias", {}).items()}

    def puede(self, quien, plat):
        p = self.personas.get(quien, {})
        if p.get("no_ejecuta"):
            return False
        if p.get("baja"):  # ya se ha ido o se va pronto: no se le asigna nada nuevo
            return False
        return "plataformas" not in p or plat in p["plataformas"]

    def nombre(self, corto):
        return self.alias.get(corto.strip(), corto.strip().title())


def responsables(ruta, equipo):
    out = {}
    if not Path(ruta).exists():
        return out
    with open(ruta, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            out[r["Jira"].strip()] = [equipo.nombre(x) for x in (r.get("Responsable"), r.get("Responsable 2")) if x]
    return out


def historico(jefes_buscar, version):
    """{jefe: Counter(persona)} con los dueños de [QA] US Test Execution de esa JEFE en otras versiones."""
    hist = defaultdict(Counter)
    for j in jefes_buscar:
        try:
            prev = jira_search(f'project in {PROYECTOS} AND issuetype = "User Story" AND summary ~ "\\"{j}\\"" '
                               f'AND (fixVersion != "{version}" OR fixVersion is EMPTY)', ["summary"], TODO)
        except requests.RequestException as ex:
            print(f"aviso: histórico de {j} no disponible ({ex})", file=sys.stderr)
            continue
        prev = [p for p in prev if j in jefes(p["fields"]["summary"])]
        if not prev:
            continue
        subs = subtareas_qa([p["key"] for p in prev])
        for p in prev:
            for s in subs[p["key"]]["eje"]:
                if persona(s):
                    hist[j][persona(s)] += 1
    return hist


def proponer(args):
    equipo = Equipo(args.equipo)
    resp = responsables(args.responsables, equipo)
    campos = ["summary", "status", "components"]
    todas = jira_search(f'project in {PROYECTOS} AND issuetype = "User Story" AND fixVersion = "{args.version}"',
                        campos, TODO)
    subs = subtareas_qa([u["key"] for u in todas])

    carga, por_jefe, por_func, pool = Counter(), defaultdict(Counter), defaultdict(dict), set()
    for u in todas:
        f = u["fields"]
        for s in subs[u["key"]]["dis"]:
            if persona(s):
                pool.add(persona(s))
        for s in subs[u["key"]]["eje"]:
            p = persona(s)
            if not p:
                continue
            pool.add(p)
            if s["fields"]["status"]["name"] != "Closed":
                carga[p] += 1
            for j in jefes(f["summary"]):
                por_jefe[j][p] += 1
            for pl in plataformas(f):
                por_func[funcionalidad(f["summary"])][pl] = p
    pool |= {n for rs in resp.values() for n in rs}

    elegidas = [u for u in todas if u["fields"]["status"]["name"] == args.estado]
    sin = [u for u in elegidas if not any(persona(s) for s in subs[u["key"]]["eje"])]
    hist = historico(sorted({j for u in sin for j in jefes(u["fields"]["summary"])}), args.version)

    grupos = defaultdict(list)
    for u in elegidas:
        grupos[funcionalidad(u["fields"]["summary"])].append(u)

    filas = []
    def restringido(item):
        # primero las funcionalidades ya empezadas y las que menos gente puede hacer (p. ej. solo Web)
        func, us = item
        empezada = any(persona(s) for u in us for s in subs[u["key"]]["eje"])
        pls = {pl for u in us for pl in plataformas(u["fields"])}
        n = sum(1 for q in pool if all(equipo.puede(q, pl) for pl in pls))
        return (not empezada, n, -len(us))

    especialistas = [q for q, v in equipo.personas.items() if "plataformas" in v and equipo.puede(q, v["plataformas"][0])]

    def elegir(cands, pls, n):
        """(persona, motivo, alternativas) para n US de las plataformas pls."""
        validos, vistos = [], set()
        for q, m in cands:
            if q and q not in vistos and all(equipo.puede(q, pl) for pl in pls):
                validos.append((q, m))
                vistos.add(q)
        bajo = [(q, m) for q, m in validos if carga[q] + n <= args.tope]
        if bajo:
            q, m = bajo[0]
        elif validos:
            q, m = min(validos, key=lambda x: carga[x[0]])
            m += " (todos los candidatos pasan del tope)"
        else:
            libres = sorted((x for x in pool if all(equipo.puede(x, pl) for pl in pls)), key=lambda x: (carga[x], x))
            q, m = (libres[0], "Por carga") if libres else (None, "Sin candidato")
        return q, m, [f"{x} ({mm})" for x, mm in validos if x != q][:3]

    for func, us in sorted(grupos.items(), key=restringido):
        js = jefes(us[0]["fields"]["summary"])
        dis = Counter(persona(s) for u in us for s in subs[u["key"]]["dis"] if persona(s))
        pendientes = []
        for u in sorted(us, key=lambda u: u["key"]):
            f = u["fields"]
            eje = subs[u["key"]]["eje"]
            fila = {"us": u["key"], "plat": "/".join(plataformas(f)), "pls": plataformas(f), "func": func, "jefe": js,
                    "eje": eje[0]["key"] if eje else None,
                    "eje_estado": eje[0]["fields"]["status"]["name"] if eje else None,
                    "dis": sorted(dis), "ya": False}
            ya = next((persona(s) for s in eje if persona(s)), None)
            if ya:
                fila.update(propuesta=ya, motivo="Ya asignada", ya=True)
            elif not eje:
                fila.update(propuesta=None, motivo="La US no tiene la subtarea [QA] US Test Execution")
            else:
                pendientes.append(fila)
            filas.append(fila)
        if not pendientes:
            continue
        cands = [(q, f"Ya tiene la de {pl}") for pl, q in por_func.get(func, {}).items()]
        cands += [(q, "Diseño") for q, _ in dis.most_common()]
        cands += [(q, "Solo hace esa plataforma") for q in sorted(especialistas, key=lambda x: carga[x])]
        for j in js:
            cands += [(q, f"{n} ejecuciones previas de {j}") for q, n in hist[j].most_common()]
        for j in js:
            cands += [(q, f"R{i + 1} de {j}") for i, q in enumerate(resp.get(j, []))]
        for j in js:
            cands += [(q, f"Ya lleva {j} en la {args.version}") for q, _ in por_jefe[j].most_common()]
        # Toda la funcionalidad a la misma persona si puede todas sus plataformas; si no, por plataforma
        pls = sorted({pl for r in pendientes for pl in r["pls"]})
        q, m, alt = elegir(cands, pls, len(pendientes))
        lotes = [(pendientes, q, m, alt)] if q and "Por carga" not in m and "Sin candidato" not in m else []
        if not lotes:
            por_pl = defaultdict(list)
            for r in pendientes:
                por_pl[tuple(r["pls"])].append(r)
            for pl, rs in por_pl.items():
                lotes.append((rs, *elegir(cands, list(pl), len(rs))))
        for rs, q, m, alt in lotes:
            for i, r in enumerate(rs):
                r.update(propuesta=q, motivo=m if i == 0 else "Misma funcionalidad", alternativas=alt)
            if q:
                carga[q] += len(rs)
                for r in rs:
                    for pl in r["pls"]:
                        por_func[func].setdefault(pl, q)

    for r in filas:
        r.pop("pls", None)
    filas.sort(key=lambda r: (r["propuesta"] or "~", r["func"], r["us"]))
    total = Counter(r["propuesta"] for r in filas if r["propuesta"])
    return {"version": args.version, "estado": args.estado, "fecha": date.today().isoformat(),
            "tope": args.tope, "filas": filas, "carga_version": dict(carga), "total": dict(total)}


def markdown(d):
    n_ya = sum(r["ya"] for r in d["filas"])
    out = [f"# Ejecución de las US {d['estado']} de la {d['version']} · {d['fecha']}", "",
           f"- US: {len(d['filas'])} · ya asignadas: {n_ya} · propuestas: {len(d['filas']) - n_ya} · tope de carga: {d['tope']}",
           "- Por persona (estas US): " + ", ".join(f"{k} {v}" for k, v in sorted(d['total'].items(), key=lambda x: -x[1])),
           "- Carga en la versión con la propuesta (no cerradas): "
           + ", ".join(f"{k} {v}" for k, v in sorted(d['carga_version'].items(), key=lambda x: -x[1])), "",
           "| Propuesta | US | Plat. | Funcionalidad | [QA] US Test Execution | Estado | Motivo | Alternativas |",
           "|---|---|---|---|---|---|---|---|"]
    for r in d["filas"]:
        out.append(f"| {r['propuesta'] or '—'} | {r['us']} | {r['plat']} | {r['func'][:80]} | {r['eje'] or '—'} | "
                   f"{r['eje_estado'] or '—'} | {r['motivo']} | {'; '.join(r.get('alternativas', []))} |")
    return "\n".join(out)


HTML = r"""<title>Ejecución __VERSION__ __ESTADO__</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link href="https://fonts.googleapis.com/css2?family=Sofia+Sans+Condensed:wght@800&family=Instrument+Sans:wght@400;600&display=swap" rel="stylesheet">
<style>
/* VOICE work · IDEA cuadrante de reparto · PICTURE barras de carga por persona que filtran la tabla
   COLOUR blanco, tinta, bermellón para lo propuesto, gris para lo ya asignado · TYPE Sofia Sans Condensed + Instrument Sans
   LAYOUT título y cifras; carga a todo el ancho; tabla. Móvil apilado */
:root{color-scheme:light dark;--bg:light-dark(#fff,#120d0b);--ink:light-dark(#111,#f1ece9);--mut:light-dark(#5e5e5e,#a89f9a);--line:light-dark(#e4e4e4,#2e2724);--acc:light-dark(#e8401a,#ff6a45);--accsoft:light-dark(#ffe7df,#3a1c14);--old:light-dark(#9a9a9a,#6d6461)}
:root[data-theme=light]{color-scheme:light}
:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{background:var(--bg);color:var(--ink);font:16px/1.5 "Instrument Sans",system-ui,sans-serif;overflow-x:clip;margin:0}
.band{padding-block:clamp(24px,3.5vw,48px);padding-left:max(5vw,16px,env(safe-area-inset-left,0px));padding-right:max(5vw,16px,env(safe-area-inset-right,0px));max-width:1320px;margin:0 auto}
h1{font-family:"Sofia Sans Condensed",sans-serif;font-weight:800;letter-spacing:-.02em;line-height:1.05;margin:0;font-size:clamp(34px,5vw,50px)}
.lead{color:var(--mut);margin:10px 0 0;max-width:70ch}
.head{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:24px;align-items:end}
.nums{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.num b{display:block;font-family:"Sofia Sans Condensed",sans-serif;font-size:clamp(34px,4vw,46px);font-weight:800;line-height:1}
.num span{font-size:13.5px;color:var(--mut)}
.num.a b{color:var(--acc)}
.carga{margin-top:28px;display:grid;gap:6px}
.p{all:unset;cursor:pointer;display:grid;grid-template-columns:11em minmax(0,1fr) 3em;gap:12px;align-items:center;padding:4px 6px;border-radius:6px}
.p:hover,.p:focus-visible,.p[aria-pressed=true]{background:var(--accsoft)}
.p .n{font-weight:600;font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.p .bar{display:flex;height:18px}
.p .bar i{display:block;height:100%}
.p .y{background:var(--old)}
.p .x{background:var(--acc)}
.p .t{text-align:right;font-variant-numeric:tabular-nums;font-weight:600}
.ley{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:13.5px;color:var(--mut);margin-top:10px}
.ley i{width:12px;height:12px;display:inline-block;margin-right:6px;vertical-align:-1px}
.tools{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;margin:0 0 12px}
.tools input[type=search]{font:16px "Instrument Sans",sans-serif;padding:8px 10px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);width:min(100%,320px)}
.tools label{font-size:14px}
.tools .cnt{color:var(--mut);font-size:14px;margin-left:auto}
.tools button{font:14px "Instrument Sans",sans-serif;padding:7px 12px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);cursor:pointer}
.scroll{overflow-x:auto;border-top:2px solid var(--ink)}
table{border-collapse:collapse;width:100%;font-size:14.5px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:13px;color:var(--mut);font-weight:600;white-space:nowrap}
td.k,td.who{white-space:nowrap}
td.who{font-weight:600}
tr.ya td.who{color:var(--old)}
td small{display:block;color:var(--mut);font-size:12.5px}
a{color:var(--acc);text-decoration:none}
a:hover{text-decoration:underline}
@media(max-width:760px){.head{grid-template-columns:minmax(0,1fr)}.p{grid-template-columns:8.5em minmax(0,1fr) 2.5em}}
@media(max-width:600px){table{font-size:13px}.stack thead{display:none}.stack tr{display:grid;padding-block:10px;border-bottom:1px solid var(--line)}.stack td{display:flex;justify-content:space-between;gap:12px;border:0;padding:2px 0}.stack td::before{content:attr(data-l);color:var(--mut)}}
</style>
<section class="band"><div class="head"><div>
<h1>Quién ejecuta las US __ESTADO__ de la __VERSION__</h1>
<p class="lead">Dueño de la [QA] US Test Execution de cada US. Para las que no lo tienen se propone, por orden: quien tiene la misma funcionalidad en otra plataforma, quien hizo el diseño, quien ejecutó la épica JEFE en versiones anteriores, R1/R2 del CSV de responsables, quien la lleva en la versión y, si no, quien menos carga tiene. Se respeta quién solo hace una plataforma o sale del proyecto, con tope de __TOPE__ por persona. Corte del __FECHA__; propuesta sin aplicar en Jira.</p>
</div><div class="nums"><div class="num"><b id="nT"></b><span>US</span></div><div class="num"><b id="nY"></b><span>ya asignadas</span></div><div class="num a"><b id="nP"></b><span>propuestas</span></div></div></div>
<div class="carga" id="carga"></div>
<div class="ley"><span><i style="background:var(--old)"></i>Ya asignada</span><span><i style="background:var(--acc)"></i>Propuesta</span><span>Pulsa una persona para filtrar</span></div>
</section>
<section class="band" style="padding-top:0">
<div class="tools"><input id="q" type="search" placeholder="Buscar US, subtarea o funcionalidad" aria-label="Buscar"><label><input id="sp" type="checkbox"> Solo propuestas</label><button id="rs" type="button">Quitar filtros</button><span class="cnt" id="cnt"></span></div>
<div class="scroll"><table class="stack"><thead><tr><th>Ejecuta</th><th>US</th><th>Plat.</th><th>Funcionalidad</th><th>[QA] US Test Execution</th><th>Estado</th><th>Motivo</th></tr></thead><tbody id="tb"></tbody></table></div>
</section>
<script>
{
const D=__DATA__;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const lk=k=>k?`<a href="https://jira.tid.es/browse/${esc(k)}" target="_blank" rel="noopener">${esc(k)}</a>`:'—';
const R=D.filas;let quien=null;
const por={};R.forEach(r=>{const p=r.propuesta||'Sin candidato';por[p]=por[p]||{y:0,x:0};r.ya?por[p].y++:por[p].x++;});
const g=Object.entries(por).sort((a,b)=>(b[1].y+b[1].x)-(a[1].y+a[1].x));const mx=Math.max(...g.map(x=>x[1].y+x[1].x));
const ca=document.getElementById('carga');
ca.innerHTML=g.map(([n,v])=>`<button class="p" type="button" aria-pressed="false" data-p="${esc(n)}"><span class="n">${esc(n)}</span><span class="bar"><i class="y" style="width:${v.y/mx*100}%"></i><i class="x" style="width:${v.x/mx*100}%"></i></span><span class="t">${v.y+v.x}</span></button>`).join('');
document.getElementById('nT').textContent=R.length;const ny=R.filter(r=>r.ya).length;
document.getElementById('nY').textContent=ny;document.getElementById('nP').textContent=R.length-ny;
const tb=document.getElementById('tb'),q=document.getElementById('q'),sp=document.getElementById('sp');
function pinta(){const t=q.value.trim().toLowerCase();
const f=R.filter(r=>(!quien||(r.propuesta||'Sin candidato')===quien)&&(!sp.checked||!r.ya)&&(!t||(r.us+' '+r.eje+' '+r.func+' '+r.plat).toLowerCase().includes(t)));
tb.innerHTML=f.map(r=>`<tr class="${r.ya?'ya':''}"><td class="who" data-l="Ejecuta">${esc(r.propuesta||'—')}${r.ya?'<small>ya asignada</small>':''}</td><td class="k" data-l="US">${lk(r.us)}</td><td data-l="Plat.">${esc(r.plat)}</td><td data-l="Funcionalidad">${esc(r.func)}</td><td class="k" data-l="Subtarea">${lk(r.eje)}</td><td data-l="Estado">${esc(r.eje_estado||'—')}</td><td data-l="Motivo">${esc(r.motivo)}${(r.alternativas||[]).length?`<small>Otras: ${esc(r.alternativas.join('; '))}</small>`:''}</td></tr>`).join('');
document.getElementById('cnt').textContent=`${f.length} de ${R.length} US`;
ca.querySelectorAll('.p').forEach(b=>b.setAttribute('aria-pressed',b.dataset.p===quien));}
ca.addEventListener('click',e=>{const b=e.target.closest('.p');if(b){quien=quien===b.dataset.p?null:b.dataset.p;pinta();}});
q.addEventListener('input',pinta);sp.addEventListener('change',pinta);
document.getElementById('rs').addEventListener('click',()=>{quien=null;q.value='';sp.checked=false;pinta();});
pinta();
}
</script>
"""


def html(d):
    datos = json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
    return (HTML.replace("__DATA__", datos).replace("__VERSION__", d["version"]).replace("__ESTADO__", d["estado"])
            .replace("__TOPE__", str(d["tope"])).replace("__FECHA__", d["fecha"]))


def usuario(display):
    r = requests.get(f"{JIRA_BASE_URL}/rest/api/2/user/search", params={"username": display, "maxResults": 20},
                     headers=get_headers(), verify=SSL_VERIFY, timeout=60)
    r.raise_for_status()
    exactos = [u for u in r.json() if u.get("displayName", "").strip().lower() == display.lower()]
    return exactos[0]["name"] if len(exactos) == 1 else None


def asignar(ruta, si):
    d = json.load(open(ruta, encoding="utf-8"))
    filas = [r for r in d["filas"] if not r["ya"] and r.get("propuesta") and r.get("eje")]
    print(f"{len(filas)} subtareas con propuesta · {'asignando' if si else 'simulación (añade --si para asignar)'}")
    nombres, hechas, saltadas = {}, [], []
    for r in filas:
        quien = r["propuesta"]
        if quien not in nombres:
            nombres[quien] = usuario(quien)
        if not nombres[quien]:
            saltadas.append((r["eje"], f"no encuentro un usuario único de Jira para {quien}"))
            continue
        actual = jira_search(f"key = {r['eje']}", ["assignee", "status"])[0]["fields"]
        if actual.get("assignee"):
            saltadas.append((r["eje"], f"ya asignada a {actual['assignee'].get('displayName')}"))
            continue
        if not si:
            hechas.append((r["eje"], quien))
            continue
        p = requests.put(f"{JIRA_BASE_URL}/rest/api/2/issue/{r['eje']}/assignee", json={"name": nombres[quien]},
                         headers=get_headers(), verify=SSL_VERIFY, timeout=60)
        (hechas if p.status_code == 204 else saltadas).append(
            (r["eje"], quien if p.status_code == 204 else f"HTTP {p.status_code} {p.text[:150]}"))
    print(f"{'Asignadas' if si else 'Se asignarían'}: {len(hechas)} {dict(Counter(q for _, q in hechas))}")
    for k, m in saltadas:
        print(f"  Saltada {k}: {m}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default="27.03.100")
    ap.add_argument("--estado", default="Resolved", help="estado de la US (Resolved por defecto)")
    ap.add_argument("--tope", type=int, default=16, help="ejecuciones no cerradas por persona en la versión")
    ap.add_argument("--equipo", default=str(DATOS / "equipo_qa.json"))
    ap.add_argument("--responsables", default=str(DATOS / "responsables_jefe_27.02.csv"))
    ap.add_argument("--md")
    ap.add_argument("--json")
    ap.add_argument("--html")
    ap.add_argument("--asignar", metavar="PROPUESTA_JSON", help="asigna en Jira las subtareas de esa propuesta")
    ap.add_argument("--si", action="store_true", help="con --asignar, asigna de verdad (si no, simula)")
    args = ap.parse_args()
    if args.asignar:
        asignar(args.asignar, args.si)
        return
    d = proponer(args)
    md = markdown(d)
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.html:
        Path(args.html).write_text(html(d), encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
