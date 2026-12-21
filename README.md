# Sensei Global Trade AI

Agente conversacional de comercio exterior Ecuador - EE. UU. (español e inglés).
Proyecto académico UEES MINCD 500 (Inteligencia Artificial). **Use solo datos ficticios.**

## Qué hace
- **Informar:** responde 26 preguntas frecuentes con fuentes oficiales (Incoterms, importación a Ecuador, exportación a EE. UU., alimentos que un viajero lleva a EE. UU.). Si no hay una fuente confiable, lo dice y deriva.
- **Calcular:** costo de importación EE. UU. → Ecuador con un motor determinístico (`calc_engine.py`). El modelo de lenguaje no calcula. Las tasas se leen de la tabla `parametros_tributarios` de Supabase, con su fuente y fecha de consulta.
- **Registrar:** solicitud de asesoría con consentimiento, validación y verificación independiente (INSERT y luego SELECT por id).
- **Derivar:** temas fuera de alcance (legal, aduanero vinculante) se remiten a la autoridad.

## Arquitectura
Chat web (`static/index.html`) → FastAPI `/chat` → clasificador de intención → rutas R0 a R8 → Supabase (PostgreSQL, REST).

| Ruta | Significado |
|---|---|
| R0 | saludo |
| R1 | respuesta de preguntas frecuentes con fuente |
| R2 | sin fuente confiable |
| R3 | cálculo guiado (5 pasos) |
| R4 | derivar |
| R5 | registro de solicitud (consentimiento, nombre, correo, tipo, descripción, verificación) |
| R6 | sin consentimiento |
| R7 | error de validación |
| R8 | falla de integración (no se confirma lo no verificado) |

## Ejecutar en local
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # complete SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY
uvicorn app.main:app --port 8000
```
Sin credenciales la app usa una base en memoria (solo para pruebas). `GET /salud` indica cuál usa.

## Base de datos
Ejecute `schema.sql` en el SQL Editor de Supabase. Activa RLS sin políticas para los roles públicos; el servidor usa la clave secreta y necesita los `grant` al final del archivo.

## Pruebas
```bash
python tests/test_core.py          # 30 pruebas, sin red
python test_calc_engine.py         # motor de cálculo
python tests/e2e_supabase.py       # requiere credenciales reales (registro, sin consentimiento, acceso anónimo denegado)
```

## Seguridad
- Ninguna clave está en el repositorio. Las claves viven en variables de entorno (`.env` local, panel del hosting).
- El texto del usuario nunca se ejecuta. Tablas protegidas por RLS.
- Datos sintéticos únicamente; consentimiento explícito antes de guardar.

## Limitaciones de los planes gratuitos
- **Supabase (gratis):** pausa el proyecto tras ~7 días con poca actividad. Se reactiva desde el panel con *Resume project*.
- **Hosting gratuito:** el servicio se duerme tras unos minutos sin uso; la primera visita puede tardar cerca de un minuto.
- Las respuestas son orientativas y no reemplazan a SENAE, SRI, CBP ni a un agente de aduana. Los datos que cambian con frecuencia llevan aviso.
