#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Seguimiento de los viernes: cifras por dispositivo de una versión (27.03.100 por defecto).

Por dispositivo saca:
  - US de la versión (GO + GOMOBILE): total y cuántas están en Resolved o Closed. El dispositivo
    sale del componente de la US; una US con varios componentes cuenta en cada uno.
  - Ejecuciones con el label de campaña CC_<versión>_<Dispositivo> (jira_tc_labels_by_version.json):
    total, Passed y ejecutadas (Passed + Impeded + Failed). Las de TCs cerrados no cuentan.

Solo lee Jira. Imprime una tabla en markdown con enlaces a las búsquedas.

Uso:
    python scripts/informes_mcp/seguimiento_viernes.py [--version 27.03.100]
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from refrescar_datos import tc_cerrado  # noqa: E402
from seguimiento_diario import buscar  # noqa: E402

VERSION = "27.03.100"
JQL_URL = "https://jira.tid.es/issues/?jql="
# (componente de la US, nombre del dispositivo, clave en jira_tc_labels_by_version.json)
DISPOSITIVOS = [("Mobile Android", "Android", "android"), ("Mobile iOS", "iOS", "ios"), ("tvOS", "tvOS", "tvos"),
                ("PC Client", "Web", "pc"), ("GoBFF", "BFF", "gobff"), ("Chromecast", "Chromecast", None)]
HECHAS = {"resolved", "closed"}
EJECUTADAS = {"passed", "impeded", "failed"}


def enlace(n, jql):
    return f"[{n}]({JQL_URL}{quote(jql)})" if jql else str(n)


def jql_us(version, comp, hechas=False):
    jql = (f'(project = "GO" OR project = "GOMOBILE") AND issuetype = "User Story" AND fixVersion = "{version}"'
           f' AND component = "{comp}"')
    return jql + (" AND status in (Resolved, Closed)" if hechas else "") + " ORDER BY status"


def jql_eje(lab, estados=None):
    # La búsqueda de Jira incluye las ejecuciones de TCs cerrados, que el recuento excluye
    return f'labels = "{lab}"' + (f" AND status in ({', '.join(estados)})" if estados else "") + " ORDER BY status"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default=VERSION)
    args = ap.parse_args()
    version = args.version
    labels = json.loads((RAIZ / "jira_tc_labels_by_version.json").read_text(encoding="utf-8")).get(version, {})

    print(f"# Seguimiento del viernes · {version}\n")
    print(f"Corte: {datetime.now():%d/%m/%Y %H:%M}\n")

    # ── US por dispositivo ────────────────────────────────────────────────────
    us = buscar(f'(project = "GO" OR project = "GOMOBILE") AND issuetype = "User Story"'
                f' AND fixVersion = "{version}"', ["status", "components"])
    us_tot, us_hechas = defaultdict(set), defaultdict(set)
    sin_disp = 0
    for u in us:
        comps = {c["name"] for c in u["fields"].get("components") or []}
        hecha = u["fields"]["status"]["name"].lower() in HECHAS
        encontrado = False
        for comp, disp, _ in DISPOSITIVOS:
            if comp in comps:
                encontrado = True
                us_tot[disp].add(u["key"])
                if hecha:
                    us_hechas[disp].add(u["key"])
        sin_disp += not encontrado

    # ── Ejecuciones por label de campaña ──────────────────────────────────────
    ejes = defaultdict(list)
    lab_de = {lab: disp for _, disp, k in DISPOSITIVOS if k and (lab := labels.get(k))}
    if lab_de:
        for e in buscar(f"labels in ({', '.join(lab_de)})", ["status", "labels", "parent"]):
            if tc_cerrado(e["fields"]["parent"]):  # TCs cerrados no cuentan (05/11/2026)
                continue
            for lab in e["fields"]["labels"]:
                if lab in lab_de:
                    ejes[lab_de[lab]].append(e)

    filas, tot = [], Counter()
    for comp, disp, k in DISPOSITIVOS:
        lab = labels.get(k) if k else None
        ut, uh = us_tot[disp], us_hechas[disp]
        ee = ejes[disp]
        est = Counter(e["fields"]["status"]["name"].lower() for e in ee)
        passed = [e["key"] for e in ee if e["fields"]["status"]["name"].lower() == "passed"]
        ejec = [e["key"] for e in ee if e["fields"]["status"]["name"].lower() in EJECUTADAS]
        tcs = len({e["fields"]["parent"]["key"] for e in ee})
        pct = lambda n: f" ({n / len(ee):.0%})" if ee else ""  # noqa: E731
        filas.append([disp, enlace(len(ut), jql_us(version, comp)), enlace(len(uh), jql_us(version, comp, True)),
                      lab or "—",
                      enlace(len(ee), jql_eje(lab)) if lab else "—",
                      (enlace(len(passed), jql_eje(lab, ["Passed"])) + pct(len(passed))) if lab else "—",
                      (enlace(len(ejec), jql_eje(lab, ["Passed", "Impeded", "Failed"])) + pct(len(ejec)))
                      if lab else "—"])
        tot.update({"ut": len(ut), "uh": len(uh), "e": len(ee), "p": len(passed), "x": len(ejec)})
        if lab and tcs != len(ee):
            print(f"> Aviso: {disp} tiene {len(ee)} ejecuciones de {tcs} TCs distintos (hay TCs con más de una).\n")
        if lab and set(est) - EJECUTADAS - {"pending"}:
            otros = ", ".join(f"{k} {v}" for k, v in est.items() if k not in EJECUTADAS | {"pending"})
            print(f"> Aviso: {disp} tiene ejecuciones en estados no esperados: {otros}.\n")

    cab = ["Dispositivo", "US total", "US Resolved + Closed", "Label", "TCs total", "Passed",
           "Passed + Impeded + Failed"]
    print("| " + " | ".join(cab) + " |")
    print("|" + "|".join(["---"] + ["---:"] * 2 + ["---"] + ["---:"] * 3) + "|")
    for f in filas:
        print("| " + " | ".join(f) + " |")
    print(f"| **Total** | **{tot['ut']}** | **{tot['uh']}** | | **{tot['e']}** | **{tot['p']}** | **{tot['x']}** |\n")
    print(f"US distintas de la versión: {len(us)} (una US con varios dispositivos cuenta en cada uno; "
          f"{sin_disp} sin componente de dispositivo).")
    print("Ejecuciones de TCs cerrados excluidas del recuento (los enlaces de Jira sí las incluyen). "
          "Chromecast no tiene label de campaña.")


if __name__ == "__main__":
    main()
