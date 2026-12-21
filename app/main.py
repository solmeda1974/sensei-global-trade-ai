"""Servidor FastAPI. Ejecutar: uvicorn app.main:app --reload  (desde la carpeta sensei)."""
import os
import uuid

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.env import cargar_env
cargar_env()
from app.core import Sesiones, cargar_faq, responder
from app.db import DBError, MemoriaDB, SupabaseDB

app = FastAPI(title="Sensei Olmeda Trade AI")
FAQS = cargar_faq()
SESIONES = Sesiones()


def _db():
    try:
        return SupabaseDB()
    except DBError:
        # Sin credenciales el servidor arranca en modo demostracion, y lo declara en /salud.
        return MemoriaDB()


DB = _db()


class Mensaje(BaseModel):
    mensaje: str = Field(min_length=1, max_length=1000)
    sesion: str | None = None


@app.post("/chat")
def chat(m: Mensaje):
    sid = m.sesion or str(uuid.uuid4())
    out = responder(m.mensaje, sid, SESIONES, FAQS, DB)
    out["sesion"] = sid
    return out


@app.get("/salud")
def salud():
    return {"estado": "ok", "faqs": len(FAQS), "base_de_datos": type(DB).__name__}


@app.get("/")
def inicio():
    return FileResponse(Path(__file__).resolve().parent.parent / "static" / "index.html")


@app.get("/avatar.jpg")
def avatar():
    return FileResponse(Path(__file__).resolve().parent.parent / "static" / "avatar.jpg")
