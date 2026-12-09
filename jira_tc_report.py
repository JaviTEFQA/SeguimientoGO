#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Conexión a Jira (jira.tid.es) que importan todos los scripts.

El token se lee de .env (JIRA_TOKEN); las variables de entorno ya definidas mandan.
El informe HTML de TCs por US que vivía aquí se retiró el 09/12/2026 (no lo usaba ninguna skill).
"""
import os
import re
import time
from pathlib import Path

import requests

# ── Carga de .env ─────────────────────────────────────────────────────────────
_env = Path(__file__).parent / ".env"
if _env.exists():
    for _line in _env.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            if not os.environ.get(_k.strip()):
                os.environ[_k.strip()] = _v.strip()

JIRA_BASE_URL = "https://jira.tid.es"
JIRA_TOKEN = os.environ.get("JIRA_TOKEN", "")
SSL_VERIFY = True
SPRINT_FIELD = "customfield_11000"  # Sprint (string legado)

# Una sola sesión por proceso: reutiliza la conexión TLS entre peticiones.
_sesion = requests.Session()
REINTENTOS = 4


def get_headers() -> dict:
    return {
        "Authorization": f"Bearer {JIRA_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def _get(url, params):
    """GET con reintentos ante los cortes habituales de jira.tid.es (TLS, timeout, 5xx)."""
    for intento in range(REINTENTOS):
        try:
            r = _sesion.get(url, headers=get_headers(), params=params, verify=SSL_VERIFY, timeout=60)
            if r.status_code < 500:
                r.raise_for_status()
                return r.json()
            error = requests.HTTPError(f"{r.status_code} en {url}", response=r)
        except (requests.ConnectionError, requests.Timeout) as e:
            error = e
        if intento == REINTENTOS - 1:
            raise error
        time.sleep(5 * (intento + 1))


def jira_search(jql: str, fields: list, max_results: int | None = None, expand: str | None = None) -> list:
    """Búsqueda JQL paginada; devuelve todos los issues (o hasta max_results)."""
    issues = []
    while True:
        params = {"jql": jql, "fields": ",".join(fields), "maxResults": 100, "startAt": len(issues)}
        if expand:
            params["expand"] = expand
        d = _get(f"{JIRA_BASE_URL}/rest/api/2/search", params)
        issues += d["issues"]
        if not d["issues"] or len(issues) >= d["total"] or (max_results and len(issues) >= max_results):
            return issues[:max_results] if max_results else issues


def extract_sprint_name(fields: dict) -> str:
    """Nombre del sprint del campo legado customfield_11000."""
    value = fields.get(SPRINT_FIELD)
    if not value:
        return "—"
    if isinstance(value, dict):
        return value.get("name", "—")
    raw = str(value[-1]) if isinstance(value, list) else str(value)
    m = re.search(r"name=([^,\]]+)", raw)
    return m.group(1).strip() if m else raw[:60]
