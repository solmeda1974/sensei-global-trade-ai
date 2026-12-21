"""Carga variables desde .env / SENSEI.env / sensei.env sin dependencias. No imprime ni registra valores."""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def cargar_env():
    for nombre in (".env", "SENSEI.env", "sensei.env"):
        f = RAIZ / nombre
        if not f.is_file():
            continue
        for linea in f.read_text(encoding="utf8").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            k, v = linea.split("=", 1)
            v = v.strip().strip('"').strip("'")
            if v:
                os.environ.setdefault(k.strip(), v)
        return nombre
    return None
