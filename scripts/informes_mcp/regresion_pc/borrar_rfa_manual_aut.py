"""Ejecuciones manuales RFA_26.10.100_Web que sobran porque su TC ya tiene la automática RFA_26.10.100_Web_Aut hecha.

Una manual sobra si su TC tiene una ejecución RFA_26.10.100_Web_Aut que no está en Pending ni Impeded. Solo se borran las
manuales en Pending, sin asignar y con ese único label; las ya ejecutadas a mano se dejan (pedido del usuario el 29/10/2026).
Antes de borrar cada una se vuelve a leer de Jira la manual y la automática. Sin --borrar solo lista.

Uso: python borrar_rfa_manual_aut.py [--borrar]
"""
import sys
from collections import Counter
from pathlib import Path

import requests

S = Path(__file__).parent
sys.path[:0] = [str(S.parent.parent.parent), str(S.parent)]
from jira_tc_report import JIRA_BASE_URL, SSL_VERIFY, get_headers
from seguimiento_diario import buscar

LABEL, AUT = "RFA_26.10.100_Web", "RFA_26.10.100_Web_Aut"
borrar = "--borrar" in sys.argv


def lee(k, campos):
    r = requests.get(f"{JIRA_BASE_URL}/rest/api/2/issue/{k}", params={"fields": campos},
                     headers=get_headers(), verify=SSL_VERIFY, timeout=60)
    r.raise_for_status()
    return r.json()["fields"]


hecha = {}
for e in buscar(f'labels = "{AUT}"', ["status", "parent"]):
    if e["fields"]["status"]["name"] not in ("Pending", "Impeded"):
        hecha[e["fields"]["parent"]["key"]] = e["key"]
sobran, se_dejan = [], Counter()
for e in buscar(f'labels = "{LABEL}"', ["status", "parent", "assignee", "labels"]):
    f = e["fields"]
    if f["parent"]["key"] not in hecha:
        continue
    if f["status"]["name"] == "Pending" and not f["assignee"] and f["labels"] == [LABEL]:
        sobran.append((e["key"], f["parent"]["key"], hecha[f["parent"]["key"]]))
    else:
        se_dejan[f["status"]["name"]] += 1
print(f"{len(hecha)} TCs con {AUT} hecha · sobran {len(sobran)} manuales en Pending sin asignar"
      f" · se dejan {sum(se_dejan.values())} {dict(se_dejan)}")

borradas = []
for k, tc, aut in sobran:
    if not borrar:
        print(f"- {k} (TC {tc}, automática {aut})")
        continue
    f, fa = lee(k, "status,assignee,labels,parent"), lee(aut, "status,labels,parent")
    if not (f["status"]["name"] == "Pending" and not f["assignee"] and f["labels"] == [LABEL]
            and f["parent"]["key"] == fa["parent"]["key"] == tc and AUT in fa["labels"]
            and fa["status"]["name"] not in ("Pending", "Impeded")):
        print(f"- {k}: ha cambiado, no se borra")
        continue
    d = requests.delete(f"{JIRA_BASE_URL}/rest/api/2/issue/{k}", headers=get_headers(), verify=SSL_VERIFY, timeout=60)
    if d.status_code != 204:
        sys.exit(f"Error de Jira al borrar {k}: {d.status_code} {d.text[:300]}")
    borradas.append(k)
    print(f"- {k} borrada (TC {tc}, automática {aut} en {fa['status']['name']})")
if borrar:
    print(len(borradas), "borradas")
