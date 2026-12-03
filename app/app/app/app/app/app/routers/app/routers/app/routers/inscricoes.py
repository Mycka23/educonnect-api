from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Inscricao, SituacaoEvento, SituacaoInscricao
from ..schemas import InscricaoCreate, InscricaoOut
from ..services import agora, contar_confirmadas, obter_evento, obter_participante

router = APIRouter(prefix="/inscricoes", tags=["Inscrições"])


@router.post(
    "",
    response_model=InscricaoOut,
    status_code=201,
    summary="Realizar inscrição (idempotente e segura contra concorrência)",
    responses={
        200: {"description": "Participante já estava inscrito: devolve a inscrição existente"},
        409: {"description": "Evento não está aberto ou não há vagas"},
    },
)
def inscrever(dados: InscricaoCreate, response: Response, db: Session = Depends(get_db)):
    obter_participante(db, dados.participante_id)

    # 1) Lock da linha do evento: inscrições/cancelamentos do mesmo evento passam
    #    um de cada vez daqui em diante, até o commit.
    evento = obter_evento(db, dados.evento_id, lock=True)

    existente = db.execute(
        select(Inscricao)
        .where(
            Inscricao.participante_id == dados.participante_id,
            Inscricao.evento_id == dados.evento_id,
        )
        .execution_options(populate_existing=True)
    ).scalar_one_or_none()

    # 2) Idempotência: repetir a operação não cria outra inscrição.
    if existente is not None and existente.situacao == SituacaoInscricao.CONFIRMADA:
        db.commit()  # libera o lock
        response.status_code = 200
        return existente

    # 3) Regras de negócio, já com o lock (contagem confiável).
    if evento.situacao != SituacaoEvento.ABERTO:
        raise HTTPException(409, f"Evento {evento.situacao.value}: não recebe inscrições")
    if contar_confirmadas(db, evento.id) >= evento.capacidade:
        raise HTTPException(409, "Evento lotado: não há vagas disponíveis")

    # 4) Confirma (reativa inscrição cancelada anterior ou cria nova).
    if existente is not None:
        existente.situacao = SituacaoInscricao.CONFIRMADA
        existente.criada_em = agora()
        existente.cancelada_em = None
        inscricao = existente
    else:
        inscricao = Inscricao(
            participante_id=dados.participante_id,
            evento_id=dados.evento_id,
            situacao=SituacaoInscricao.CONFIRMADA,
            criada_em=agora(),
        )
        db.add(inscricao)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Participante já possui inscrição neste evento")
    db.refresh(inscricao)
    return inscricao


@router.get("/{inscricao_id}", response_model=InscricaoOut, summary="Consultar inscrição")
def consultar(inscricao_id: int, db: Session = Depends(get_db)):
    inscricao = db.get(Inscricao, inscricao_id)
    if inscricao is None:
        raise HTTPException(404, "Inscrição não encontrada")
    return inscricao


@router.post(
    "/{inscricao_id}/cancelar",
    response_model=InscricaoOut,
    summary="Cancelar inscrição (a vaga volta a ficar disponível)",
)
def cancelar(inscricao_id: int, db: Session = Depends(get_db)):
    inscricao = db.get(Inscricao, inscricao_id)
    if inscricao is None:
        raise HTTPException(404, "Inscrição não encontrada")

    obter_evento(db, inscricao.evento_id, lock=True)
    db.refresh(inscricao)

    if inscricao.situacao == SituacaoInscricao.CANCELADA:  
        db.commit()
        return inscricao

    inscricao.situacao = SituacaoInscricao.CANCELADA
    inscricao.cancelada_em = agora()
    db.commit()
    return inscricao
