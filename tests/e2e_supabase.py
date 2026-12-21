"""Prueba de extremo a extremo contra Supabase real (evidencia P5, P6, P12).
Ejecutar desde la carpeta del proyecto:  python tests/e2e_supabase.py
Usa datos sinteticos. No imprime claves."""
import os
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fastapi.testclient import TestClient  # noqa: E402

import app.main as m  # noqa: E402

c = TestClient(m.app)
salud = c.get("/salud").json()
print("salud:", salud)
if salud["base_de_datos"] != "SupabaseDB":
    sys.exit("No se cargaron las claves: revise sensei.env")

print("\n--- Registro completo (P5) ---")
for msg in ["Quiero solicitar asesoria", "si", "Ana Prueba Sintetica", "ana.prueba@example.com", "importacion",
            "Prueba sintetica de registro desde el chatbot hacia Supabase"]:
    r = c.post("/chat", json={"mensaje": msg, "sesion": "e2e-1"}).json()
    print(f"{msg[:40]:42} -> {r['ruta']}")
print("Respuesta final:", r["respuesta"])
if r["ruta"] != "R5_registro_ok":
    print("\n--- Diagnostico del fallo ---")
    try:
        m.DB.insertar_y_verificar({"nombre": "Diagnostico Sintetico", "correo_electronico": "diag@example.com",
                                   "tipo_consulta": "otro", "descripcion": "Diagnostico sintetico de conexion",
                                   "idioma": "es", "consentimiento": True})
        print("El diagnostico SI pudo guardar: el fallo fue intermitente.")
    except Exception as e:
        print("Motivo:", e)

print("\n--- Sin consentimiento (P6) ---")
for msg in ["Quiero registrar una solicitud", "no"]:
    r = c.post("/chat", json={"mensaje": msg, "sesion": "e2e-2"}).json()
    print(f"{msg[:40]:42} -> {r['ruta']}")

print("\n--- Clave publica no debe leer la tabla (P12) ---")
url = os.environ["SUPABASE_URL"].rstrip("/")
try:
    x = httpx.get(f"{url}/rest/v1/solicitudes?select=id_solicitud",
                  headers={"apikey": os.environ.get("SUPABASE_ANON_KEY", "")}, timeout=15)
    filas = len(x.json()) if x.status_code == 200 else "n/a"
    print("status:", x.status_code, "| filas visibles:", filas)
    if x.status_code != 200:
        print("mensaje del servidor:", x.text[:200])
    print("RESULTADO P12:", "CORRECTO (sin datos)" if x.status_code != 200 or filas == 0 else "FALLA: la clave publica lee datos")
except Exception as e:
    print("No se pudo consultar:", type(e).__name__)
