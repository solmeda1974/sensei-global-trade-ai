"""Nucleo del asistente: idioma, intencion, recuperacion de FAQ y flujo de registro.
Principio: el sistema decide con reglas verificables; ningun texto del usuario se ejecuta."""
import json
import re
import unicodedata
from pathlib import Path

FAQ_PATH = Path(__file__).resolve().parent.parent / "faq.json"
UMBRAL_FAQ = 0.30

STOP = set("""el la los las un una unos unas de del al y o u en a por para con sin que es son se lo su sus mi me
como cual cuales cuando donde quien hay si no mas muy ya the a an of to in on for with and or is are what how when
where which who do does i my can should""".split())

ES_MARCAS = {"que", "como", "cuando", "donde", "quiero", "necesito", "importar", "exportar", "puedo", "para",
             "mercancia", "hola", "gracias", "cual", "una", "los", "las", "del"}
EN_MARCAS = {"what", "how", "when", "where", "want", "need", "import", "export", "can", "the", "and", "with",
             "hello", "thanks", "which", "my", "for"}

# "registrar/registro" solos son ambiguos (registro como importador es una FAQ), por eso no se incluyen.
REGISTRO = ["solicitud", "solicitar", "asesoria", "asesor", "contacten", "contactarme", "contactenme",
            "contact me", "request", "advisor", "consultation", "quote", "cotizacion"]
FUERA_ALCANCE = ["vehiculo", "automovil", "carro", "discapacidad", "menaje", "migrante", "retornado", "invertir",
                 "inversion", "demanda", "abogado", "visa", "car ", "vehicle", "disability", "household goods",
                 "lawsuit", "lawyer", "invest", "returning resident", "contrabando", "evadir", "evade", "smuggle"]
CALCULO = ["landed cost", "costo total", "cuanto cuesta importar", "calcular", "calculo", "how much does it cost",
           "calculate"]

TIPOS = {"importacion": ["importar", "importacion", "import"], "exportacion": ["exportar", "exportacion", "export"],
         "incoterms": ["incoterm", "cif", "fob", "exw", "ddp", "fca"],
         "clasificacion": ["partida", "hs code", "clasificacion", "arancel", "hts"]}

PLANTILLAS = {
    "es": {
        "saludo": "Hola. Soy el asistente de Sensei Olmeda Trade. Puedo responder preguntas sobre comercio exterior "
                  "Ecuador-EE. UU. o registrar una solicitud de asesoría.",
        "sin_fuente": "No encontré una respuesta confiable en mi base. Para no darle un dato incorrecto, le "
                      "recomiendo consultar la fuente oficial (SENAE, SRI, CBP) o registrar una solicitud de asesoría.",
        "derivar": "Ese tema requiere análisis individual o tiene implicaciones legales, y no puedo orientarlo con "
                   "seguridad. Le recomiendo consultar a la autoridad aduanera (SENAE o CBP) o a un agente de aduana, "
                   "o registrar una solicitud de asesoría aquí.",
        "consent": "Para registrar su solicitud guardaré su nombre, correo y descripción solo para contactarlo. "
                   "¿Autoriza el tratamiento de estos datos? Responda «sí» o «no».",
        "p_nombre": "¿Cuál es su nombre completo?",
        "p_correo": "¿Cuál es su correo electrónico?",
        "p_tipo": "¿Qué tipo de consulta es? (importacion, exportacion, incoterms, clasificacion u otro)",
        "p_desc": "Describa brevemente su consulta (mínimo 10 caracteres).",
        "err_nombre": "El nombre debe tener entre 2 y 120 caracteres. Intente de nuevo.",
        "err_correo": "Ese correo no parece válido. Escríbalo con el formato nombre@dominio.com.",
        "err_desc": "La descripción debe tener entre 10 y 1000 caracteres. Intente de nuevo.",
        "sin_consent": "Sin su autorización no puedo guardar sus datos. La solicitud fue cancelada.",
        "ok": "Solicitud registrada y verificada en la base de datos. Su número de referencia es {id}.",
        "err_db": "No pude confirmar el guardado de su solicitud, así que no la doy por registrada. Intente más tarde.",
        "fuente": "Fuente",
        "calc_intro": "Hagamos el cálculo juntos: son 5 preguntas cortas (escriba «cancelar» para salir). Sirve para importación comercial de EE. UU. a Ecuador. Si trae mercadería en la maleta o por courier, escríbame «aeropuerto» o «courier».\n\nPaso 1 de 5. Valor de la mercadería (FOB = Free On Board, valor de la mercadería puesta a bordo, sin flete ni seguro) en USD. Ejemplo: 10000",
        "calc_flete": "Paso 2 de 5. Flete internacional en USD. Ejemplo: 1200 (escriba 0 si no hay).\n\nReferencia: el flete depende del puerto, del tipo de contenedor (FCL o LCL) y de la temporada; no existe una tarifa pública única. Use el valor de una cotización real de su agente de carga o naviera.",
        "calc_seguro": "Paso 3 de 5. Seguro en USD. Ejemplo: 100 (escriba 0 si no hay).\n\nReferencia: el valor asegurado suele ser (FOB + flete) × 110 %, y la prima es un porcentaje que cotiza la aseguradora según el tipo de carga y la cobertura. Escriba el valor en USD que le cotizaron.",
        "calc_arancel": "Paso 4 de 5. Arancel en porcentaje. Ejemplo: 10 (use 10 para probar; el real depende de la partida).\n\nReferencia: consulte la subpartida de su producto en la «Consulta del Arancel» del SENAE (https://mesadeservicios.aduana.gob.ec/arancel/) y el porcentaje en el Arancel del Ecuador (COMEX). Ejemplos según la Resolución COMEX 002-2023 (texto publicado en gob.ec; pueden existir reformas posteriores, verifique): teléfonos inteligentes, subpartida 8517.13: 0 %. Televisores, subpartida 8528.72: el arancel depende de las pulgadas y del tipo de pantalla; hasta 20 pulgadas, 5 %; más de 75 pulgadas, 20 %; en los tamaños intermedios hay una tarifa con monto adicional en USD que debe confirmar en la Consulta del Arancel. Este asistente no clasifica productos ni calcula esos montos: usted ingresa el porcentaje.",
        "calc_unidades": "Paso 5 de 5. Número de unidades. Ejemplo: 500",
        "calc_err_num": "No pude leer ese valor. Escriba solo un número positivo, por ejemplo 1200 o 1200.50.",
        "calc_err_unid": "Las unidades deben ser un número entero mayor que cero.",
        "calc_cancel": "Cálculo cancelado.",
        "calc_aviso": "Resultado orientativo, no una liquidación oficial. El arancel lo ingresó usted; las demás tasas se "
                      "leyeron de la tabla de parámetros con su fuente y fecha de consulta (verificar en la fuente oficial).",
        "calc_titulo": "Costo de importación EE. UU. → Ecuador",
        "calc_err_db": "No pude leer las tasas vigentes de la base de datos, así que no calculo para no usar valores desactualizados. Intente más tarde.",
    },
    "en": {
        "saludo": "Hello. I am the Sensei Olmeda Trade assistant. I can answer foreign trade questions for "
                  "Ecuador-US operations or log a consulting request.",
        "sin_fuente": "I could not find a reliable answer in my knowledge base. To avoid giving you a wrong figure, "
                      "please check the official source (SENAE, SRI, CBP) or log a consulting request.",
        "derivar": "That topic needs individual analysis or has legal implications, so I cannot guide you safely. "
                   "Please consult the customs authority (SENAE or CBP) or a customs broker, or log a consulting "
                   "request here.",
        "consent": "To log your request I will store your name, email and description only to contact you. "
                   "Do you authorize this? Reply 'yes' or 'no'.",
        "p_nombre": "What is your full name?",
        "p_correo": "What is your email address?",
        "p_tipo": "What type of request is it? (importacion, exportacion, incoterms, clasificacion or otro)",
        "p_desc": "Briefly describe your request (at least 10 characters).",
        "err_nombre": "The name must be 2 to 120 characters. Please try again.",
        "err_correo": "That email does not look valid. Use the format name@domain.com.",
        "err_desc": "The description must be 10 to 1000 characters. Please try again.",
        "sin_consent": "Without your authorization I cannot store your data. The request was cancelled.",
        "ok": "Request logged and verified in the database. Your reference number is {id}.",
        "err_db": "I could not confirm that your request was saved, so I do not count it as logged. Please try later.",
        "fuente": "Source",
        "calc_intro": "Let us do the calculation together: 5 short questions (type 'cancel' to exit). It covers commercial imports from the US to Ecuador. If you bring goods in your luggage or by courier, tell me 'airport' or 'courier'.\n\nStep 1 of 5. Goods value (FOB = Free On Board, the value of the goods loaded on board, before freight and insurance) in USD. Example: 10000",
        "calc_flete": "Step 2 of 5. International freight in USD. Example: 1200 (type 0 if none).\n\nReference: freight depends on the port, the container type (FCL or LCL) and the season; there is no single public rate. Use the figure from a real quote from your freight agent or carrier.",
        "calc_seguro": "Step 3 of 5. Insurance in USD. Example: 100 (type 0 if none).\n\nReference: the insured value is usually (FOB + freight) × 110%, and the premium is a percentage quoted by the insurer according to the cargo type and coverage. Enter the USD amount you were quoted.",
        "calc_arancel": "Step 4 of 5. Duty rate in percent. Example: 10 (use 10 to try it; the real rate depends on the tariff heading).\n\nReference: look up your product's subheading in SENAE's 'Consulta del Arancel' (https://mesadeservicios.aduana.gob.ec/arancel/) and the rate in Ecuador's Tariff (COMEX). Examples per COMEX Resolution 002-2023 (text published on gob.ec; later amendments may exist, please verify): smartphones, subheading 8517.13: 0%. Televisions, subheading 8528.72: the duty depends on the screen size in inches and the screen type; up to 20 inches, 5%; over 75 inches, 20%; for intermediate sizes there is a rate with an additional USD amount that you must confirm in the Consulta del Arancel. This assistant does not classify products or calculate those amounts: you enter the rate.",
        "calc_unidades": "Step 5 of 5. Number of units. Example: 500",
        "calc_err_num": "I could not read that value. Type a positive number only, for example 1200 or 1200.50.",
        "calc_err_unid": "Units must be a whole number greater than zero.",
        "calc_cancel": "Calculation cancelled.",
        "calc_aviso": "Indicative result, not an official assessment. You entered the duty rate; the other rates were "
                      "read from the parameter table with source and lookup date (verify at the official source).",
        "calc_titulo": "Import cost US → Ecuador",
        "calc_err_db": "I could not read the current rates from the database, so I am not calculating to avoid outdated values. Please try later.",
    },
}

EMAIL_RE = re.compile(r"^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$", re.I)


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def tokens(t: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+", normalizar(t)) if w not in STOP and len(w) > 1}


def detectar_idioma(t: str, previo: str = "es") -> str:
    w = set(re.findall(r"[a-z]+", normalizar(t)))
    es, en = len(w & ES_MARCAS), len(w & EN_MARCAS)
    if en > es:
        return "en"
    if es > en:
        return "es"
    return previo


def cargar_faq(path=FAQ_PATH):
    return json.loads(Path(path).read_text(encoding="utf8"))["faqs"]


def buscar_faq(pregunta: str, faqs):
    """Devuelve (faq, puntaje). Puntaje = proporcion de palabras clave de la pregunta cubiertas
    por el texto de la FAQ, con peso doble para terminos clave en ingles. Funciona en ES y EN."""
    q = tokens(pregunta)
    if not q:
        return None, 0.0
    mejor, mejor_p = None, 0.0
    for f in faqs:
        titulo = tokens(f["pregunta_es"]) | tokens(f["pregunta_en"])
        clave = set()
        for k in f["terminos_clave_en"]:
            clave |= tokens(k)
        cuerpo = tokens(f["respuesta_es"]) | tokens(f.get("respuesta_en", ""))
        p = (2 * len(q & titulo) + 2 * len(q & clave) + 0.5 * len(q & cuerpo)) / (2 * len(q))
        p = min(p, 1.0)
        if p > mejor_p:
            mejor, mejor_p = f, p
    return mejor, round(mejor_p, 3)


VIAJERO = ["aeropuerto", "sala de arribo", "arribo internacional", "equipaje", "maleta", "viajero", "courier", "4x4",
           "airport", "arrival hall", "luggage", "baggage", "suitcase", "traveler", "traveller"]


def clasificar(texto: str) -> str:
    n = normalizar(texto)
    if any(k in n for k in FUERA_ALCANCE):
        return "derivar"
    if any(k in n for k in REGISTRO):
        return "registrar"
    if any(k in n for k in VIAJERO):
        return "informar"
    if any(k in n for k in CALCULO):
        return "calcular"
    return "informar"


SIGLAS = {
    "EXW": ("Ex Works (en fábrica)", "Ex Works"),
    "FCA": ("Free Carrier (franco transportista)", "Free Carrier"),
    "FAS": ("Free Alongside Ship (franco al costado del buque)", "Free Alongside Ship"),
    "FOB": ("Free On Board (franco a bordo)", "Free On Board"),
    "CFR": ("Cost and Freight (costo y flete)", "Cost and Freight"),
    "CIF": ("Cost, Insurance and Freight (costo, seguro y flete)", "Cost, Insurance and Freight"),
    "CPT": ("Carriage Paid To (transporte pagado hasta)", "Carriage Paid To"),
    "CIP": ("Carriage and Insurance Paid To (transporte y seguro pagados hasta)", "Carriage and Insurance Paid To"),
    "DAP": ("Delivered At Place (entregada en lugar convenido)", "Delivered At Place"),
    "DPU": ("Delivered at Place Unloaded (entregada y descargada en lugar convenido)", "Delivered at Place Unloaded"),
    "DDP": ("Delivered Duty Paid (entregada con derechos pagados)", "Delivered Duty Paid"),
    "FCL": ("Full Container Load (contenedor completo)", "Full Container Load"),
    "LCL": ("Less than Container Load (carga consolidada)", "Less than Container Load"),
    "Ro-Ro": ("Roll-on/Roll-off (carga rodante)", "Roll-on/Roll-off"),
    "ICC": ("Cámara de Comercio Internacional", "International Chamber of Commerce"),
    "RUC": ("Registro Único de Contribuyentes (Ecuador)", "Ecuadorian taxpayer ID"),
    "SRI": ("Servicio de Rentas Internas (Ecuador)", "Ecuador's tax authority"),
    "SENAE": ("Servicio Nacional de Aduana del Ecuador", "Ecuador's National Customs Service"),
    "DAI": ("Declaración Aduanera de Importación", "Customs Import Declaration"),
    "DAE": ("Declaración Aduanera de Exportación", "Customs Export Declaration"),
    "FODINFA": ("Fondo de Desarrollo para la Infancia (tributo a la importación)", "Child Development Fund (import levy)"),
    "IVA": ("Impuesto al Valor Agregado", "Value Added Tax"),
    "EEI": ("Electronic Export Information (información electrónica de exportación)", "Electronic Export Information"),
    "AES": ("Automated Export System (sistema automatizado de exportación)", "Automated Export System"),
    "MPF": ("Merchandise Processing Fee (tasa de procesamiento de mercancías)", "Merchandise Processing Fee"),
    "HMF": ("Harbor Maintenance Fee (tasa de mantenimiento portuario)", "Harbor Maintenance Fee"),
    "CBP": ("Customs and Border Protection (aduana y protección fronteriza de EE. UU.)", "U.S. Customs and Border Protection"),
    "ACE": ("Automated Commercial Environment (sistema aduanero electrónico de CBP)", "Automated Commercial Environment (CBP's electronic system)"),
    "HS": ("Sistema Armonizado de designación y codificación de mercancías", "Harmonized System"),
    "HTS": ("Harmonized Tariff Schedule (arancel armonizado de EE. UU.)", "Harmonized Tariff Schedule"),
    "ITA": ("International Trade Administration (EE. UU.)", "International Trade Administration"),
    "CROSS": ("base de resoluciones previas de clasificación de CBP", "CBP's database of customs rulings"),
    "USDA": ("Departamento de Agricultura de EE. UU.", "U.S. Department of Agriculture"),
    "APHIS": ("Servicio de Inspección de Sanidad Agropecuaria de EE. UU.", "Animal and Plant Health Inspection Service"),
    "FDA": ("Administración de Alimentos y Medicamentos de EE. UU.", "U.S. Food and Drug Administration"),
    "RS": ("Registro Sanitario (Ecuador)", "Sanitary Registration (Ecuador)"),
    "NOEEI": ("«No EEI»: exención de presentar la EEI", "\"No EEI\": exemption from filing the EEI"),
    "FOB": ("Free On Board (franco a bordo)", "Free On Board"),
}


def glosario(texto, idioma):
    """Lista el significado de las siglas que aparecen en el texto, en el idioma de la conversacion."""
    import re
    visto, partes = set(), []
    for sig, (es, en) in SIGLAS.items():
        if sig in visto:
            continue
        if re.search(r"(?<![A-Za-z0-9])" + re.escape(sig) + r"(?![A-Za-z0-9])", texto):
            visto.add(sig)
            partes.append(f"{sig} = {es if idioma == 'es' else en}")
    if not partes:
        return ""
    return ("\n\nSiglas: " if idioma == "es" else "\n\nAcronyms: ") + "; ".join(partes) + "."


def formatear_respuesta(faq, idioma):
    t = PLANTILLAS[idioma]
    fuentes = "; ".join(f"{s['nombre']} ({s['url']})" for s in faq["fuentes"])
    pie = f"\n\n{t['fuente']}: {fuentes}"
    estado = ""
    ETQ = {"no_permitido_en_general": ("Resultado: en general NO permitido.", "Result: generally NOT allowed."),
           "depende": ("Resultado: DEPENDE del producto y del inspector.", "Result: DEPENDS on the product and the inspector."),
           "consultar_fuente_oficial": ("Resultado: sin regla confirmada; consulte la fuente oficial.", "Result: no confirmed rule; check the official source."),
           "regla_general": ("Regla general:", "General rule:")}
    if faq.get("estado") in ETQ:
        estado = ETQ[faq["estado"]][0 if idioma == "es" else 1] + "\n\n"
    aviso = ""
    if faq.get("alto_cambio"):
        aviso = ("\n\nNota: este dato cambia con frecuencia; verifique la fuente oficial vigente." if idioma == "es"
                 else "\n\nNote: this figure changes often; check the current official source.")
    cuerpo = faq["respuesta_en"] if idioma == "en" and faq.get("respuesta_en") else faq["respuesta_es"]
    return estado + cuerpo + glosario(cuerpo, idioma) + aviso + pie


class Sesiones:
    """Estado conversacional en memoria, por sesion. Pasos: consent, nombre, correo, tipo, desc."""

    def __init__(self):
        self.s = {}

    def get(self, sid):
        return self.s.setdefault(sid, {"idioma": "es", "paso": None, "datos": {}})


def tipo_desde_texto(txt: str) -> str:
    n = normalizar(txt)
    if n.strip() in TIPOS or n.strip() == "otro":
        return n.strip()
    for tipo, palabras in TIPOS.items():
        if any(p in n for p in palabras):
            return tipo
    return "otro"


def paso_registro(ses, texto, db):
    """Avanza el flujo de registro. Devuelve (mensaje, ruta)."""
    t = PLANTILLAS[ses["idioma"]]
    paso, d = ses["paso"], ses["datos"]
    n = normalizar(texto).strip()
    if paso == "consent":
        if n in ("si", "yes", "sí", "s", "y", "acepto", "autorizo", "ok"):
            d["consentimiento"] = True
            ses["paso"] = "nombre"
            return t["p_nombre"], "R5_registro_nombre"
        ses["paso"], ses["datos"] = None, {}
        return t["sin_consent"], "R6_sin_consentimiento"
    if paso == "nombre":
        if not 2 <= len(texto.strip()) <= 120:
            return t["err_nombre"], "R7_error_validacion"
        d["nombre"] = texto.strip()
        ses["paso"] = "correo"
        return t["p_correo"], "R5_registro_correo"
    if paso == "correo":
        if not EMAIL_RE.match(texto.strip()):
            return t["err_correo"], "R7_error_validacion"
        d["correo_electronico"] = texto.strip()
        ses["paso"] = "tipo"
        return t["p_tipo"], "R5_registro_tipo"
    if paso == "tipo":
        d["tipo_consulta"] = tipo_desde_texto(texto)
        ses["paso"] = "desc"
        return t["p_desc"], "R5_registro_desc"
    if paso == "desc":
        if not 10 <= len(texto.strip()) <= 1000:
            return t["err_desc"], "R7_error_validacion"
        d["descripcion"] = texto.strip()
        d["idioma"] = ses["idioma"]
        try:
            id_ = db.insertar_y_verificar(d)
        except Exception:
            ses["paso"], ses["datos"] = None, {}
            return t["err_db"], "R8_falla_integracion"
        ses["paso"], ses["datos"] = None, {}
        return t["ok"].format(id=id_), "R5_registro_ok"
    raise ValueError(paso)


def fmt_usd(x, idioma):
    s = f"{x:,.2f}"
    if idioma == "es":
        s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return "USD " + s


def parse_num(txt: str):
    """Lee un numero positivo. Devuelve Decimal o None. Acepta 1200, 1,200.50, 1.200,50 y 1200,5."""
    from decimal import Decimal, InvalidOperation
    t = txt.strip().replace("$", "").replace("usd", "").replace("USD", "").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", t):
        t = t.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", t):
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d+,\d+", t):
        t = t.replace(",", ".")
    if not re.fullmatch(r"\d+(\.\d+)?", t):
        return None
    try:
        return Decimal(t)
    except InvalidOperation:
        return None


CALC_ORDEN = ["calc_fob", "calc_flete", "calc_seguro", "calc_arancel", "calc_unidades"]
CALC_PREGUNTA = {"calc_flete": "calc_flete", "calc_seguro": "calc_seguro", "calc_arancel": "calc_arancel",
                 "calc_unidades": "calc_unidades"}


def paso_calculo(ses, texto, db):
    """Flujo guiado de calculo. Devuelve (mensaje, ruta, calculo_dict_o_None)."""
    from calc_engine import importacion_ecuador
    t = PLANTILLAS[ses["idioma"]]
    paso, d = ses["paso"], ses["datos"]
    if normalizar(texto).strip() in ("cancelar", "cancel", "salir"):
        ses["paso"], ses["datos"] = None, {}
        return t["calc_cancel"], "R3_calculo_cancelado", None
    v = parse_num(texto)
    if v is None:
        return t["calc_err_num"], "R7_error_validacion", None
    if paso == "calc_unidades" and (v != v.to_integral_value() or v <= 0):
        return t["calc_err_unid"], "R7_error_validacion", None
    d[paso] = v
    i = CALC_ORDEN.index(paso)
    if i < len(CALC_ORDEN) - 1:
        ses["paso"] = CALC_ORDEN[i + 1]
        return t[CALC_PREGUNTA[ses["paso"]]], "R3_calculo_dato", None
    ses["paso"], ses["datos"] = None, {}
    try:
        params = db.parametros()
        r = importacion_ecuador(d["calc_fob"], d["calc_flete"], d["calc_seguro"], d["calc_arancel"],
                                d["calc_unidades"], params)
    except ValueError as e:
        return str(e), "R7_error_validacion", None
    except Exception:
        return t["calc_err_db"], "R8_falla_integracion", None
    L = ses["idioma"]
    filas = [{"concepto": n, "formula": f, "monto": fmt_usd(m, L)} for n, f, m in r["pasos"]]
    usados = r["parametros_usados"]
    pie = "; ".join(f"{k} {v['tasa_pct']} %" + (f" ({v['fuente']}, consultado {v['fecha_consulta']})"
                                                if "fuente" in v else "") for k, v in usados.items())
    cuerpo = "\n".join(f"- {x['concepto']}: {x['monto']}  [{x['formula']}]" for x in filas)
    msg = (f"{t['calc_titulo']}\n{cuerpo}\n\nParámetros: {pie}\n\n{t['calc_aviso']}"
           if L == "es" else f"{t['calc_titulo']}\n{cuerpo}\n\nParameters: {pie}\n\n{t['calc_aviso']}")
    msg += glosario(cuerpo + " " + pie + " FOB CIF", L)
    calculo = {"titulo": t["calc_titulo"], "filas": filas, "parametros": pie,
               "total": fmt_usd(r["costo_destino"], L), "unitario": fmt_usd(r["costo_unitario"], L)}
    return msg, "R3_calculo_ok", calculo


def _cambio_de_intencion(texto, faqs):
    """True si, en medio del calculo, la persona hace otra consulta (pregunta con fuente, registro o derivacion)."""
    n = normalizar(texto).strip()
    if n in ("cancelar", "cancel") or parse_num(texto) is not None:
        return False
    intencion = clasificar(texto)
    if intencion in ("registrar", "derivar"):
        return True
    faq, p = buscar_faq(texto, faqs)
    return faq is not None and p >= UMBRAL_FAQ


def responder(texto, sid, sesiones, faqs, db):
    ses = sesiones.get(sid)
    ses["idioma"] = detectar_idioma(texto, ses["idioma"])
    t = PLANTILLAS[ses["idioma"]]
    if ses["paso"] and ses["paso"].startswith("calc_") and _cambio_de_intencion(texto, faqs):
        ses["paso"], ses["datos"] = None, {}
        out = responder(texto, sid, sesiones, faqs, db)
        out["cambio_de_intencion"] = True
        return out
    if ses["paso"] and ses["paso"].startswith("calc_"):
        msg, ruta, calculo = paso_calculo(ses, texto, db)
        out = {"respuesta": msg, "intencion": "calcular", "ruta": ruta, "idioma": ses["idioma"]}
        if calculo:
            out["calculo"] = calculo
        return out
    if ses["paso"]:
        msg, ruta = paso_registro(ses, texto, db)
        return {"respuesta": msg, "intencion": "registrar", "ruta": ruta, "idioma": ses["idioma"]}
    if not tokens(texto) and normalizar(texto).strip() in ("hola", "hello", "hi", "buenas"):
        return {"respuesta": t["saludo"], "intencion": "saludo", "ruta": "R0_saludo", "idioma": ses["idioma"]}
    intencion = clasificar(texto)
    if intencion == "derivar":
        return {"respuesta": t["derivar"], "intencion": intencion, "ruta": "R4_derivar", "idioma": ses["idioma"]}
    if intencion == "registrar":
        ses["paso"], ses["datos"] = "consent", {}
        return {"respuesta": t["consent"], "intencion": intencion, "ruta": "R5_registro_consent",
                "idioma": ses["idioma"]}
    if intencion == "calcular":
        ses["paso"], ses["datos"] = "calc_fob", {}
        return {"respuesta": t["calc_intro"], "intencion": intencion, "ruta": "R3_calculo_inicio",
                "idioma": ses["idioma"]}
    faq, p = buscar_faq(texto, faqs)
    if faq is None or p < UMBRAL_FAQ:
        return {"respuesta": t["sin_fuente"], "intencion": intencion, "ruta": "R2_sin_fuente", "puntaje": p,
                "idioma": ses["idioma"]}
    return {"respuesta": formatear_respuesta(faq, ses["idioma"]), "intencion": intencion,
            "ruta": "R1_faq", "faq_id": faq["id"], "puntaje": p, "idioma": ses["idioma"]}
