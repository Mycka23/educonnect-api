from fastapi import FastAPI
from sqlalchemy import text

from .database import engine
from .routers import eventos, inscricoes, participantes, relatorios

app = FastAPI(
    title="EduConnect - API de Inscrições",
    description="Gerenciamento de participantes, eventos e inscrições com controle de capacidade.",
    version="1.0.0",
)

app.include_router(participantes.router)
app.include_router(eventos.router)
app.include_router(inscricoes.router)
app.include_router(relatorios.router)


@app.get("/health", tags=["Saúde"], summary="Verifica API e conexão com o banco")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}
