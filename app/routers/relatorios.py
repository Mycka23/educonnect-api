from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Evento, Inscricao, Participante, SituacaoInscricao
from ..schemas import (
    ConfirmadosPorEvento,
    EventoOut,
    EventoResumo,
    ParticipanteMultiplosEventos,
    ParticipanteOut,
    VagasPorEvento,
)
from ..services import listar_resumos, query_resumo, total_confirmadas

router = APIRouter(prefix="/relatorios", tags=["Relatórios"])


@router.get(
    "/confirmados-por-evento",
    response_model=list[ConfirmadosPorEvento],
    summary="Quantidade de participantes confirmados por evento",
)
def confirmados_por_evento(db: Session = Depends(get_db)):
    return [
        ConfirmadosPorEvento(evento_id=r.id, titulo=r.titulo, situacao=r.situacao, confirmados=r.confirmados)
        for r in listar_resumos(db)
    ]


@router.get(
    "/vagas-restantes",
    response_model=list[VagasPorEvento],
    summary="Quantidade de vagas restantes por evento",
)
def vagas_restantes(db: Session = Depends(get_db)):
    return [
        VagasPorEvento(
            evento_id=r.id,
            titulo=r.titulo,
            situacao=r.situacao,
            capacidade=r.capacidade,
            confirmados=r.confirmados,
            vagas_restantes=r.vagas_restantes,
        )
        for r in listar_resumos(db)
    ]


@router.get(
    "/eventos-sem-inscricoes",
    response_model=list[EventoOut],
    summary="Eventos sem nenhuma inscrição confirmada",
)
def eventos_sem_inscricoes(db: Session = Depends(get_db)):
    return [e for e, _ in db.execute(query_resumo(having=total_confirmadas() == 0)).all()]


@router.get(
    "/participantes-multiplos-eventos",
    response_model=list[ParticipanteMultiplosEventos],
    summary="Participantes com inscrição confirmada em mais de um evento",
)
def participantes_multiplos_eventos(db: Session = Depends(get_db)):
    linhas = db.execute(
        select(Participante, total_confirmadas().label("total"))
        .join(Inscricao, Inscricao.participante_id == Participante.id)
        .where(Inscricao.situacao == SituacaoInscricao.CONFIRMADA)
        .group_by(Participante.id)
        .having(total_confirmadas() > 1)
        .order_by(Participante.id)
    ).all()

    resposta = []
    for participante, total in linhas:
        eventos = db.scalars(
            select(Evento)
            .join(Inscricao, Inscricao.evento_id == Evento.id)
            .where(
                Inscricao.participante_id == participante.id,
                Inscricao.situacao == SituacaoInscricao.CONFIRMADA,
            )
            .order_by(Evento.data_inicio)
        ).all()
        resposta.append(
            ParticipanteMultiplosEventos(
                participante=ParticipanteOut.model_validate(participante),
                total_eventos=total,
                eventos=[EventoOut.model_validate(e) for e in eventos],
            )
        )
    return resposta


@router.get(
    "/eventos-lotados",
    response_model=list[EventoResumo],
    summary="Eventos que atingiram a capacidade máxima",
)
def eventos_lotados(db: Session = Depends(get_db)):
    return listar_resumos(db, having=total_confirmadas() >= Evento.capacidade)
