"""Lanza de una vez todas las skills de la 27.03.100 y deja las páginas listas para publicar.

Pensado para gastar pocos tokens (pedido del usuario el 08/12/2026): Claude no lee los cortes ni
redacta titulares; solo publica los HTML que deja este script y da el resumen que imprime.

    # todo: seguimiento-2703, seguimiento-viernes, us-acceptance-tests, proponer-ejecucion y revisar-autoustest
    python scripts/informes_mcp/lanzar_2703.py

    # solo el seguimiento-2703 (lo que se programa cada hora)
    python scripts/informes_mcp/lanzar_2703.py --solo seguimiento

    # si quedaron subtareas [DEV] Automation Test con comentarios nuevos sin leer: tras escribir
    # salidas/2703/autocheck/nueva_<tec>.json, las añade a las lecturas guardadas y cruza
    python scripts/informes_mcp/lanzar_2703.py --cerrar

    # carga en la caché de lecturas una revisión de AutoUSTest hecha a mano (datos.json + salida_<tec>.json)
    python scripts/informes_mcp/lanzar_2703.py --sembrar <carpeta>

Todo queda en salidas/2703/ (gitignored). Las lecturas de los comentarios de AutoUSTest se guardan en
salidas/2703/lecturas/ con una firma de los comentarios de cada subtarea: si no han cambiado, se reutiliza
la lectura anterior y no hace falta volver a leer nada. Solo lee Jira.
"""
import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
INF = RAIZ / "scripts" / "informes_mcp"
OUT = RAIZ / "salidas" / "2703"
AUTO = OUT / "autocheck"
LECT = OUT / "lecturas"
VERSION = "27.03.100"
TECS = ("android", "ios", "tvos", "pc")
LABELS = [f"CC_{VERSION}_{p}" for p in ("Android", "iOS", "tvOS", "Web", "BFF")]
PY = sys.executable
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")

PAGINAS = {  # fichero -> (slug, read de la página)
    "seguimiento_27.03.100.html": ("31de00ea-1807-4de4-a784-f4cdf5fd4ebb", "users"),
    "us_at_2703.html": ("6c28fcfa-d0d0-4f37-b88c-9f61c43f09e0", "users"),
    "propuesta.html": ("8241d298-dd75-4274-8519-19eaddf77bb9", "owner"),
    "autocheck/autoustest_27.03.100.html": ("5755a83a-30a0-4f06-ad86-74a145406ada", "owner"),
}


def correr(nombre, args, salida=None, intentos=3):
    """Lanza un script del repo; reintenta los cortes habituales contra jira.tid.es."""
    for _ in range(intentos):
        r = subprocess.run([PY, *args], cwd=RAIZ, env=ENV, capture_output=True, text=True, encoding="utf-8")
        if r.returncode == 0:
            if salida:
                Path(salida).write_text(r.stdout, encoding="utf-8")
            return r.stdout
    print(f"ERROR en {nombre}:\n{r.stderr[-1500:]}", file=sys.stderr)
    return None


# ---------------------------------------------------------------- titulares automáticos

def num(n):
    return f"{n:,}".replace(",", ".")


def pct(a, b):
    return f"{a / b * 100:.1f} %".replace(".", ",") if b else "—"


def cifras_plataformas(corte):
    """Bloque «D. Cifras» de cada plataforma del corte de seguimiento_versiones.py."""
    claves = {"Android": "android", "iOS": "ios", "PC Client + GoBFF": "pc", "tvOS": "tvos", "Chromecast": "chromecast"}
    res = {}
    for trozo in re.split(r"^# ", corte, flags=re.M)[1:]:
        nombre = trozo.split("\n", 1)[0].split("·", 1)[-1].strip()
        clave = claves.get(nombre)
        d = trozo.split("## D. Cifras", 1)
        if not clave or len(d) < 2:
            continue
        d = d[1]
        c = {}
        m = re.search(r"- US: (\d+) total · (\[.*\])", d)
        c["us"], c["us_estados"] = (int(m.group(1)), dict(ast.literal_eval(m.group(2)))) if m else (0, {})
        m = re.search(r"TCs con ejecución .*?; (\d+)\): Passed (\d+).*?Failed (\d+).*?Impeded (\d+).*?Pending (\d+)", d)
        c["ej"], c["p"], c["f"], c["i"], c["pe"] = map(int, m.groups()) if m else (0,) * 5
        m = re.search(r"Todos los TCs.*?\((\d+)\): Passed (\d+) \(([\d.]+)%.*?Sin ejecución ni automatizar (\d+)", d)
        c["todos"], c["p_auto"], c["pct_auto"], c["manual"] = (int(m.group(1)), int(m.group(2)), m.group(3),
                                                               int(m.group(4))) if m else (0, 0, "0", 0)
        m = re.search(r"Bugs en Resolved: (\d+) · US abiertas con bugs sin cerrar: (\d+) \((\d+) bugs\)", d)
        c["bugs_res"], c["us_bugs"], c["bugs_abiertos"] = map(int, m.groups()) if m else (0, 0, 0)
        m = re.search(r"Diseño pendiente: (\d+) · sin asignar: (\d+)", d)
        c["diseno"], c["diseno_sin"] = map(int, m.groups()) if m else (0, 0)
        m = re.search(r"Ejecuciones por assignee: (\[.*\])", d)
        c["sin_asignar"] = dict(ast.literal_eval(m.group(1))).get("Sin asignar", 0) if m else 0
        res[clave] = c
    return res


def fila_tabla(texto, seccion, primera):
    """Celdas de la fila que empieza por `primera` dentro de la sección `## <seccion>` del diario."""
    bloque = texto.split(f"## {seccion}", 1)[-1].split("\n## ", 1)[0]
    for linea in bloque.splitlines():
        celdas = [x.strip() for x in linea.strip().strip("|").split("|")]
        if celdas and celdas[0] == primera:
            return celdas
    return None


def titulares(corte, diario, gospecs):
    cp = cifras_plataformas(corte)
    t = {"global": [], "plataformas": {}, "notas": {}}
    rot = {"android": "Android", "ios": "iOS", "pc": "PC + BFF", "tvos": "tvOS", "chromecast": "Chromecast"}
    for k, c in cp.items():
        e = c["us_estados"]
        res, cer = e.get("Resolved", 0), e.get("Closed", 0)
        lin = []
        if c["ej"]:
            lin.append(f"<b>{num(c['ej'])} TCs con ejecución, {num(c['p'])} Passed ({pct(c['p'], c['ej'])})</b>: "
                       f"{num(c['pe'])} en Pending, {c['f']} Failed y {c['i']} Impeded.")
        else:
            lin.append(f"<b>{c['us']} US, 0 TCs ejecutados</b>: sin ejecuciones con label de campaña.")
        lin.append(f"<b>{res} US Resolved, {cer} Closed</b> de {c['us']}: lo entregado sin cerrar espera ejecución.")
        if c["sin_asignar"]:
            lin.append(f"<b>{num(c['sin_asignar'])} ejecuciones sin asignar de {num(c['ej'])}</b>: la cola sin dueño.")
        if c["manual"]:
            lin.append(f"<b>{num(c['todos'])} TCs en total, {num(c['manual'])} sin ejecución ni automatizar</b>: "
                       f"el % P + auto se queda en {c['pct_auto'].replace('.', ',')} %.")
        if c["bugs_res"] or c["bugs_abiertos"]:
            lin.append(f"<b>{c['bugs_res']} {'bug' if c['bugs_res'] == 1 else 'bugs'} en Resolved, {c['bugs_abiertos']} sin cerrar en {c['us_bugs']} US "
                       f"abiertas</b>.")
        if c["diseno"]:
            lin.append(f"<b>{c['diseno']} diseños pendientes, {c['diseno_sin']} sin asignar</b>.")
        t["plataformas"][k] = lin
    con_ej = [(rot[k], c) for k, c in cp.items() if c["ej"]]
    if con_ej:
        t["global"].append("<b>" + ", ".join(f"{r} {pct(c['p'], c['ej'])} Passed" for r, c in con_ej)
                           + "</b>: % sobre los TCs con ejecución.")
    # diario
    d = []
    hoy = fila_tabla(diario, "1.", "**Total**")
    camp = fila_tabla(diario, "2.", "**Total**")
    sin = fila_tabla(diario, "2.", "Sin asignar")
    m = re.search(r"Corte: \w+ (\S+) (\S+) \| día anterior: \w+ (\S+)", diario)
    if hoy and m:
        d.append(f"<b>{hoy[4]} ejecuciones hoy a las {m.group(2)}, {hoy[6].split(' ')[0]} el {m.group(3)[:5]} a la "
                 f"misma hora</b>: {hoy[1]} Passed, {hoy[2]} Failed y {hoy[3]} Impeded.")
    bloque1 = diario.split("## 1.", 1)[-1].split("\n## ", 1)[0]
    activos = [ln for ln in bloque1.splitlines() if ln.startswith("| ") and not ln.startswith(("| Persona", "| **"))
               and ln.split("|")[5].strip() not in ("0", "")]
    m2 = re.search(r"Sin ejecutar hoy \(última ejecución\): (.*)", diario)
    parados = len(m2.group(1).split("), ")) if m2 and m2.group(1).strip() not in ("", "—") else 0
    d.append(f"<b>{len(activos)} {'persona ha' if len(activos) == 1 else 'personas han'} ejecutado hoy, {parados} no</b>: la última ejecución de cada una "
             "está en la tabla.")
    if camp:
        d.append(f"<b>{num(int(camp[5]))} ejecuciones de campaña, {num(int(camp[4]))} en Pending</b>: "
                 f"{camp[1]} Passed, {camp[2]} Failed y {camp[3]} Impeded ({camp[10]} desde el cierre anterior).")
    if sin:
        d.append(f"<b>{num(int(sin[5]))} ejecuciones sin asignar, {num(int(sin[4]))} en Pending</b>: la cola sin dueño.")
    t["plataformas"]["diario"] = d
    # gospecs: las cifras del principio del corte
    t["plataformas"]["gospecs"] = [re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", ln[2:])
                                   for ln in gospecs.splitlines()[:8] if ln.startswith("- ")]
    return t


# ---------------------------------------------------------------- AutoUSTest con caché de lecturas

def firma(e):
    return hashlib.sha1(json.dumps([e.get("descripcion"), e.get("comentarios")], ensure_ascii=False,
                                   sort_keys=True).encode("utf-8")).hexdigest()


def cache(g):
    f = LECT / f"lecturas_{g}.json"
    return json.load(open(f, encoding="utf-8")) if f.exists() else {}


def guardar_cache(g, c):
    LECT.mkdir(parents=True, exist_ok=True)
    json.dump(c, open(LECT / f"lecturas_{g}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def preparar_autocheck():
    """Reutiliza las lecturas cuya firma no ha cambiado; deja pendiente_<tec>.json con el resto."""
    pend = {}
    for g in TECS:
        ent = json.load(open(AUTO / f"entrada_{g}.json", encoding="utf-8"))
        c = cache(g)
        salida, falta = [], []
        for e in ent:
            h = c.get(e["at"])
            if h and h["firma"] == firma(e):
                salida.append(h["lectura"])
            else:
                falta.append(e)
        json.dump(salida, open(AUTO / f"salida_{g}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        p = AUTO / f"pendiente_{g}.json"
        if falta:
            json.dump(falta, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            pend[g] = (len(falta), sum(len(x["texto"]) for e in falta for x in e["comentarios"]))
        elif p.exists():
            p.unlink()
    return pend


def sembrar(carpeta):
    for g in TECS:
        ent = {e["at"]: e for e in json.load(open(carpeta / f"entrada_{g}.json", encoding="utf-8"))}
        sal = carpeta / f"salida_{g}.json"
        if not sal.exists():
            continue
        c = cache(g)
        for s in json.load(open(sal, encoding="utf-8")):
            if s["at"] in ent:
                c[s["at"]] = {"firma": firma(ent[s["at"]]), "lectura": s}
        guardar_cache(g, c)
        print(f"{g}: {len(c)} lecturas guardadas")


def cerrar_autocheck():
    """Añade nueva_<tec>.json (lectura de las pendientes) a la caché y al salida_<tec>.json."""
    for g in TECS:
        nueva = AUTO / f"nueva_{g}.json"
        pend = AUTO / f"pendiente_{g}.json"
        if not nueva.exists() or not pend.exists():
            continue
        ent = {e["at"]: e for e in json.load(open(pend, encoding="utf-8"))}
        c = cache(g)
        sal = json.load(open(AUTO / f"salida_{g}.json", encoding="utf-8"))
        for s in json.load(open(nueva, encoding="utf-8")):
            if s["at"] in ent:
                c[s["at"]] = {"firma": firma(ent[s["at"]]), "lectura": s}
                sal = [x for x in sal if x["at"] != s["at"]] + [s]
        guardar_cache(g, c)
        json.dump(sal, open(AUTO / f"salida_{g}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        nueva.unlink()
        pend.unlink()


def cruzar():
    out = correr("cruzar", [INF / "revisar_autoustest.py", "cruzar", "--dir", AUTO,
                            "--html", AUTO / "autoustest_27.03.100.html"], AUTO / "cruce.md")
    return [ln[3:] for ln in (out or "").splitlines() if ln.startswith("## ")]


# ---------------------------------------------------------------- resumen

def sin_enlaces(texto):
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texto)


def resumen_autocheck(lineas, pend):
    print("\n## AutoUSTest Done")
    for ln in lineas:
        print(f"- {ln}")
    if pend:
        print("\nPENDIENTE DE LEER (comentarios nuevos o subtareas nuevas): " + ", ".join(
            f"{g} {n} subtareas ({ch} caracteres) en autocheck/pendiente_{g}.json" for g, (n, ch) in pend.items()))
        print("Hasta leerlas, la página de AutoUSTest sale sin esas subtareas.")


def paginas():
    print("\n## Páginas para publicar (publish_files con la ruta; shared_live = read si no es owner)")
    for f, (slug, read) in PAGINAS.items():
        print(f"- {OUT / f} -> {slug} (read: {read})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cerrar", action="store_true", help="añade nueva_<tec>.json a las lecturas y cruza")
    ap.add_argument("--sembrar", type=Path, help="carpeta con datos/entrada/salida de una revisión anterior")
    ap.add_argument("--solo", choices=["seguimiento"], help="solo el seguimiento-2703 (corte, diario, GOSPECS y página)")
    args = ap.parse_args()
    if args.sembrar:
        sembrar(args.sembrar)
        return
    if args.cerrar:
        cerrar_autocheck()
        pend = {g: (len(json.load(open(AUTO / f"pendiente_{g}.json", encoding="utf-8"))), 0)
                for g in TECS if (AUTO / f"pendiente_{g}.json").exists()}
        resumen_autocheck(cruzar(), pend)
        paginas()
        return

    AUTO.mkdir(parents=True, exist_ok=True)
    tareas = {
        "corte": ([INF / "seguimiento_versiones.py", "android2703", "ios2703", "pcbff2703", "tvos2703",
                   "chromecast2703"], OUT / "corte_2703.md"),
        "diario": ([INF / "seguimiento_diario.py", "--version", VERSION, "--labels", *LABELS, "--solo-ejecuciones"],
                   OUT / "diario_2703.md"),
        "gospecs": ([INF / "seguimiento_gospecs.py", "--version", VERSION, "--responsables",
                     INF / "datos" / "responsables_jefe_27.02.csv", "--fragmento", OUT / "gospecs_2703.html"],
                    OUT / "gospecs_2703.md"),
        "viernes": ([INF / "seguimiento_viernes.py", "--version", VERSION], OUT / "viernes_2703.md"),
        "us_at": ([INF / "us_acceptance_tests.py", "--version", VERSION, "--html", OUT / "us_at_2703.html"],
                  OUT / "us_at_2703.md"),
        "propuesta": ([INF / "proponer_ejecucion.py", "--version", VERSION, "--estado", "Resolved",
                       "--md", OUT / "propuesta.md", "--json", OUT / "propuesta.json", "--html", OUT / "propuesta.html"],
                      OUT / "propuesta_log.txt"),
        "volcar": ([INF / "revisar_autoustest.py", "volcar", "--version", VERSION, "--dir", AUTO], AUTO / "volcar.txt"),
    }
    if args.solo == "seguimiento":
        tareas = {k: v for k, v in tareas.items() if k in ("corte", "diario", "gospecs")}
    with ThreadPoolExecutor(len(tareas)) as ex:
        fut = {k: ex.submit(correr, k, a, s) for k, (a, s) in tareas.items()}
        out = {k: f.result() for k, f in fut.items()}
    out = {k: out.get(k) for k in ("corte", "diario", "gospecs", "viernes", "us_at", "propuesta", "volcar")}

    # seguimiento-2703: titulares automáticos y página
    if out["corte"] and out["diario"] and out["gospecs"]:
        tit = titulares(out["corte"], out["diario"], out["gospecs"])
        json.dump(tit, open(OUT / "titulares_2703.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        correr("html", [INF / "seguimiento_versiones_html.py", OUT / "corte_2703.md", OUT / "seguimiento_27.03.100.html",
                        OUT / "titulares_2703.json", "--diario", OUT / "diario_2703.md", "--version", VERSION,
                        "--gospecs", OUT / "gospecs_2703.html"])
        print("# Seguimiento 27.03.100\n")
        for ln in tit["plataformas"]["diario"] + tit["global"]:
            print("- " + re.sub(r"</?b>", "", ln))
        for k, c in cifras_plataformas(out["corte"]).items():
            e = c["us_estados"]
            print(f"- {k}: US {c['us']} (Resolved {e.get('Resolved', 0)}, Closed {e.get('Closed', 0)}) · "
                  f"ejec. {c['ej']} P {c['p']} F {c['f']} I {c['i']} Pe {c['pe']} · bugs Resolved {c['bugs_res']} · "
                  f"diseño pendiente {c['diseno']} ({c['diseno_sin']} sin asignar)")
        for ln in out["gospecs"].splitlines()[2:7]:
            if ln.startswith("- "):
                print(ln.replace("**", ""))

    if out["viernes"]:
        print("\n## Viernes")
        tabla = [ln for ln in out["viernes"].splitlines() if ln.startswith("|")]
        print(sin_enlaces("\n".join(tabla)))
        for ln in out["viernes"].splitlines():
            if ln.startswith(("AVISO", "Aviso", "⚠")):
                print(ln)

    if out["us_at"]:
        print("\n## US y subtareas (Automation Test / Test Design)")
        for ln in out["us_at"].splitlines():
            if ln.startswith(("- US:", "- Estado de la subtarea", "# US")):
                print(ln)

    if out["propuesta"] is not None and (OUT / "propuesta.md").exists():
        print("\n## Propuesta de ejecución (no asigna nada)")
        for ln in (OUT / "propuesta.md").read_text(encoding="utf-8").splitlines()[2:5]:
            print(ln)

    if out["volcar"]:
        pend = preparar_autocheck()
        resumen_autocheck(cruzar(), pend)
    if args.solo == "seguimiento":
        f = "seguimiento_27.03.100.html"
        print(f"\n## Página para publicar\n- {OUT / f} -> {PAGINAS[f][0]} (read: {PAGINAS[f][1]})")
        return
    paginas()


if __name__ == "__main__":
    main()
