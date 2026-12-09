#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Helpers comunes de los scripts de seguimiento.

El regenerador de los JSON de datos/ de la 26.10 que vivía aquí se retiró el 09/12/2026
(ya no lo usaba ninguna skill); el nombre del fichero se mantiene porque lo importan todos.
"""
import sys
from pathlib import Path

# Reutiliza credenciales y búsqueda paginada de jira_tc_report.py (raíz del repo)
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from jira_tc_report import jira_search  # noqa: E402

QA_TEST_DESIGN = "[QA] US Test Design"
QA_TEST_EXECUTION = "[QA] US Test Execution"
TODO = 100000  # sin tope de resultados (jira_search ya no tiene tope por defecto)
TC_CERRADO = {"closed", "deprecated", "obsolete", "discarded", "cancelled"}


def trozos(claves, n=100):
    claves = sorted(claves)
    for i in range(0, len(claves), n):
        yield claves[i:i + n]


def nombre(persona):
    return (persona or {}).get("displayName") or ""


def tc_cerrado(issue):
    """True si el TC (enlace de una US o parent de una ejecución) está cerrado."""
    return issue["fields"]["status"]["name"].lower() in TC_CERRADO


def test_cases(f, sin_cerrados=False):
    """Test Cases de una US. El enlace Tests puede estar guardado en cualquiera
    de los dos sentidos, así que se miran ambos. Con sin_cerrados se quitan los
    TCs cerrados, que no cuentan en el seguimiento (pedido del usuario el 05/11/2026)."""
    tcs = []
    for l in f.get("issuelinks") or []:
        i = l.get("outwardIssue") or l.get("inwardIssue")
        if (i and l["type"]["name"] == "Tests"
                and i["fields"]["issuetype"]["name"] == "Test Case" and i["key"] not in tcs
                and not (sin_cerrados and tc_cerrado(i))):
            tcs.append(i["key"])
    return tcs


def subtareas_qa(us_keys):
    """{us_key: {"dis": [issue], "eje": [issue]}} con las subtareas QA de cada US."""
    out = {k: {"dis": [], "eje": []} for k in us_keys}
    for bloque in trozos(us_keys):
        for s in jira_search(f"parent in ({','.join(bloque)})",
                             ["summary", "status", "assignee", "parent"]):
            p, suma = s["fields"]["parent"]["key"], s["fields"]["summary"]
            if QA_TEST_DESIGN in suma:
                out[p]["dis"].append(s)
            elif QA_TEST_EXECUTION in suma:
                out[p]["eje"].append(s)
    return out
