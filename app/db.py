"""Acceso a Supabase por REST (PostgREST). La clave de servicio viene del entorno, nunca del codigo.
Principio: el guardado se da por hecho solo si un SELECT independiente lo encuentra."""
import os

import httpx


class DBError(Exception):
    pass


class SupabaseDB:
    def __init__(self, url=None, key=None):
        self.url = (url or os.environ.get("SUPABASE_URL", "")).rstrip("/")
        self.key = key or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
        if not self.url or not self.key:
            raise DBError("Faltan SUPABASE_URL o SUPABASE_SERVICE_ROLE_KEY en el entorno")
        self.h = {"apikey": self.key, "Content-Type": "application/json"}
        # Las claves nuevas (sb_secret_...) no son JWT: solo van en 'apikey'. Las antiguas (JWT) tambien en Authorization.
        if not self.key.startswith("sb_"):
            self.h["Authorization"] = f"Bearer {self.key}"

    def insertar_y_verificar(self, datos: dict) -> str:
        base = f"{self.url}/rest/v1/solicitudes"
        try:
            r = httpx.post(base, headers={**self.h, "Prefer": "return=representation"}, json=datos, timeout=15)
        except httpx.HTTPError as e:
            raise DBError(f"Sin conexion con Supabase: {type(e).__name__}")
        if r.status_code not in (200, 201):
            raise DBError(f"INSERT fallo: {r.status_code} {r.text[:250]}")
        id_ = r.json()[0]["id_solicitud"]
        # Verificacion independiente: consulta aparte, no la respuesta del INSERT.
        v = httpx.get(base, headers=self.h, params={"id_solicitud": f"eq.{id_}", "select": "id_solicitud"}, timeout=15)
        if v.status_code != 200 or len(v.json()) != 1:
            raise DBError(f"SELECT de verificacion fallo: {v.status_code} {v.text[:250]}")
        return id_

    def parametros(self) -> dict:
        """Lee las tasas vigentes desde la tabla parametros_tributarios (el motor nunca las 'recuerda')."""
        from decimal import Decimal
        try:
            r = httpx.get(f"{self.url}/rest/v1/parametros_tributarios", headers=self.h,
                          params={"select": "*", "order": "vigente_desde.desc"}, timeout=15)
        except httpx.HTTPError as e:
            raise DBError(f"Sin conexion con Supabase: {type(e).__name__}")
        if r.status_code != 200:
            raise DBError(f"Lectura de parametros fallo: {r.status_code} {r.text[:250]}")
        out = {}
        for f in r.json():
            if f.get("vigente_hasta") or f["codigo"] in out:
                continue  # solo la fila vigente y mas reciente de cada codigo
            d = {"tasa_pct": Decimal(str(f["tasa_pct"])), "fuente": f["fuente"], "vigente_desde": f["vigente_desde"],
                 "fecha_consulta": f["fecha_consulta"]}
            if f.get("minimo_usd") is not None:
                d["minimo_usd"] = Decimal(str(f["minimo_usd"]))
            if f.get("maximo_usd") is not None:
                d["maximo_usd"] = Decimal(str(f["maximo_usd"]))
            out[f["codigo"]] = d
        return out


class MemoriaDB:
    """Doble para pruebas locales. No sustituye a Supabase en la evidencia."""

    def __init__(self, falla=False):
        self.filas, self.falla = [], falla

    def parametros(self):
        from calc_engine import DEMO_PARAMS
        if self.falla:
            raise DBError("falla simulada")
        return DEMO_PARAMS

    def insertar_y_verificar(self, datos):
        if self.falla:
            raise DBError("falla simulada")
        self.filas.append(datos)
        return f"mem-{len(self.filas)}"
