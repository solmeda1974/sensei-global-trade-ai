"""
Sensei Global Trade AI v1.0 - Motor de calculo determinista.

El modelo de lenguaje NUNCA calcula tributos: este modulo lo hace y devuelve
el desglose paso a paso. Las tasas llegan en un diccionario `params` que en
produccion se carga desde la tabla `parametros_tributarios` (Supabase).

Todo es Decimal con redondeo comercial (ROUND_HALF_UP) a 2 decimales.
Ejemplo academico: las tasas por defecto de DEMO_PARAMS son para pruebas;
verificar contra fuentes oficiales antes de la entrega.
"""
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")

# Espejo de la semilla de schema.sql (solo para pruebas locales).
DEMO_PARAMS = {
    "IVA": {"tasa_pct": Decimal("15"), "vigente_desde": "2024-04-01"},
    "FODINFA": {"tasa_pct": Decimal("0.5")},
    "ARANCEL_DEMO_10": {"tasa_pct": Decimal("10")},
    "MPF": {"tasa_pct": Decimal("0.3464"),
            "minimo_usd": Decimal("34.58"), "maximo_usd": Decimal("670.86")},
    "HMF": {"tasa_pct": Decimal("0.125")},
}


def _d(x) -> Decimal:
    """Convierte a Decimal sin pasar por float."""
    return x if isinstance(x, Decimal) else Decimal(str(x))


def _r(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def _pct(base: Decimal, tasa_pct: Decimal) -> Decimal:
    return _r(base * tasa_pct / Decimal(100))


def _validar_no_negativos(**kw):
    for nombre, valor in kw.items():
        if _d(valor) < 0:
            raise ValueError(f"{nombre} no puede ser negativo")


def importacion_ecuador(fob, flete, seguro, arancel_pct, unidades, params,
                        otros_gastos=0):
    """EE. UU. -> Ecuador. Devuelve dict con pasos, tributos y costo.

    Base de IVA = CIF + arancel + FODINFA (+ ICE, fuera del MVP).
    """
    fob, flete, seguro = _d(fob), _d(flete), _d(seguro)
    arancel_pct, otros = _d(arancel_pct), _d(otros_gastos)
    unidades = _d(unidades)
    _validar_no_negativos(fob=fob, flete=flete, seguro=seguro,
                          arancel_pct=arancel_pct, otros_gastos=otros)
    if unidades <= 0:
        raise ValueError("unidades debe ser mayor que cero")

    cif = _r(fob + flete + seguro)
    ad_valorem = _pct(cif, arancel_pct)
    fodinfa = _pct(cif, params["FODINFA"]["tasa_pct"])
    base_iva = _r(cif + ad_valorem + fodinfa)
    iva = _pct(base_iva, params["IVA"]["tasa_pct"])
    tributos = _r(ad_valorem + fodinfa + iva)
    costo_destino = _r(cif + tributos + otros)
    unitario = _r(costo_destino / unidades)

    pasos = [
        ("CIF", f"FOB {fob} + flete {flete} + seguro {seguro}", cif),
        ("Ad valorem", f"CIF {cif} x {arancel_pct} %", ad_valorem),
        ("FODINFA", f"CIF {cif} x {params['FODINFA']['tasa_pct']} %", fodinfa),
        ("Base IVA", f"CIF + ad valorem + FODINFA", base_iva),
        ("IVA", f"Base {base_iva} x {params['IVA']['tasa_pct']} %", iva),
        ("Tributos", "ad valorem + FODINFA + IVA", tributos),
        ("Costo en destino", f"CIF + tributos + otros gastos {otros}", costo_destino),
        ("Costo unitario", f"{costo_destino} / {unidades} unidades", unitario),
    ]
    return {
        "direccion": "US->EC",
        "cif": cif, "ad_valorem": ad_valorem, "fodinfa": fodinfa,
        "base_iva": base_iva, "iva": iva, "tributos": tributos,
        "costo_destino": costo_destino, "costo_unitario": unitario,
        "pasos": pasos,
        "parametros_usados": {k: params[k] for k in ("IVA", "FODINFA")},
    }


def exportacion_eeuu(valor_aduana, arancel_pct, via_maritima, params,
                     unidades=1):
    """Ecuador -> EE. UU. Arancel de la partida HTS + MPF (con minimo y
    maximo) + HMF (solo carga por buque)."""
    valor, arancel_pct = _d(valor_aduana), _d(arancel_pct)
    unidades = _d(unidades)
    _validar_no_negativos(valor_aduana=valor, arancel_pct=arancel_pct)
    if unidades <= 0:
        raise ValueError("unidades debe ser mayor que cero")

    mpf_p = params["MPF"]
    duty = _pct(valor, arancel_pct)
    mpf_bruto = _pct(valor, mpf_p["tasa_pct"])
    mpf = min(max(mpf_bruto, mpf_p["minimo_usd"]), mpf_p["maximo_usd"])
    hmf = _pct(valor, params["HMF"]["tasa_pct"]) if via_maritima else Decimal("0.00")
    total_cargos = _r(duty + mpf + hmf)
    costo_total = _r(valor + total_cargos)

    pasos = [
        ("Arancel HTS", f"Valor {valor} x {arancel_pct} %", duty),
        ("MPF", f"{mpf_bruto} acotado a [{mpf_p['minimo_usd']}, {mpf_p['maximo_usd']}]", mpf),
        ("HMF", "0.125 % solo si via maritima" if via_maritima else "No aplica (no maritima)", hmf),
        ("Cargos de importacion", "arancel + MPF + HMF", total_cargos),
        ("Costo total en EE. UU.", "valor + cargos", costo_total),
    ]
    return {
        "direccion": "EC->US",
        "arancel": duty, "mpf": mpf, "hmf": hmf,
        "total_cargos": total_cargos, "costo_total": costo_total,
        "costo_unitario": _r(costo_total / unidades),
        "pasos": pasos,
        "parametros_usados": {k: params[k] for k in ("MPF", "HMF")},
    }
