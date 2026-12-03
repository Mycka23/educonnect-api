from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from .models import Evento, Inscricao, Participante, SituacaoInscricao
from .schemas import EventoOut, EventoResumo


def agora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def obter_participante(db: Session, participante_id: int) -> Participante:
    participante = db.get(Participante, participante_id)
    if participante is None:
        raise HTTPException(404, "Participante não encontrado")
    return participante


def obter_evento(db: Session, evento_id: int, lock: bool = False) -> Evento:
    """Busca o evento. Com lock=True usa SELECT ... FOR UPDATE: a linha do evento
    funciona como mutex, serializando inscrições/cancelamentos do mesmo evento."""
    stmt = select(Evento).where(Evento.id == evento_id)
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    evento = db.execute(stmt).scalar_one_or_none()
    if evento is None:
        raise HTTPException(404, "Evento não encontrado")
    return evento


def contar_confirmadas(db: Session, evento_id: int) -> int:
    return (
        db.scalar(
            select(func.count(Inscricao.id)).where(
                Inscricao.evento_id == evento_id,
                Inscricao.situacao == SituacaoInscricao.CONFIRMADA,
            )
        )
        or 0
    )


def total_confirmadas():
    return func.count(Inscricao.id)


def query_resumo(*where, having=None):
    """Eventos + quantidade de inscrições confirmadas (LEFT JOIN, então inclui
    eventos sem nenhuma inscrição com confirmados = 0)."""
    stmt = (
        select(Evento, total_confirmadas().label("confirmados"))
        .outerjoin(
            Inscricao,
            and_(
                Inscricao.evento_id == Evento.id,
                Inscricao.situacao == SituacaoInscricao.CONFIRMADA,
            ),
        )
        .group_by(Evento.id)
        .order_by(Evento.data_inicio, Evento.id)
    )
    for condicao in where:
        stmt = stmt.where(condicao)
    if having is not None:
        stmt = stmt.having(having)
    return stmt


def to_resumo(evento: Evento, confirmados: int) -> EventoResumo:
    return EventoResumo(
        **EventoOut.model_validate(evento).model_dump(),
        confirmados=confirmados,
        vagas_restantes=max(evento.capacidade - confirmados, 0),
    )


def listar_resumos(db: Session, *where, having=None) -> list[EventoResumo]:
    return [to_resumo(e, c) for e, c in db.execute(query_resumo(*where, having=having)).all()]
