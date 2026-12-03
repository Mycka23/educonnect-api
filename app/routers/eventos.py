from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import Evento, Inscricao, SituacaoEvento, SituacaoInscricao
from ..schemas import EventoCreate, EventoResumo, EventoUpdate, InscritoOut, ParticipanteOut
from ..services import (
    contar_confirmadas,
    listar_resumos,
    obter_evento,
    to_resumo,
    total_confirmadas,
)

router = APIRouter(prefix="/eventos", tags=["Eventos"])


@router.post("", response_model=EventoResumo, status_code=201, summary="Cadastrar evento")
def cadastrar(dados: EventoCreate, db: Session = Depends(get_db)):
    evento = Evento(**dados.model_dump(), situacao=SituacaoEvento.PLANEJADO)
    db.add(evento)
    db.commit()
    db.refresh(evento)
    return to_resumo(evento, 0)


@router.get("", response_model=list[EventoResumo], summary="Listar eventos")
def listar(situacao: Optional[SituacaoEvento] = None, db: Session = Depends(get_db)):
    filtros = [Evento.situacao == situacao] if situacao else []
    return listar_resumos(db, *filtros)


# Precisa vir antes de "/{evento_id}"
@router.get(
    "/disponiveis",
    response_model=list[EventoResumo],
    summary="Consultar eventos disponíveis (ABERTOS e com vagas)",
)
def disponiveis(db: Session = Depends(get_db)):
    return listar_resumos(
        db,
        Evento.situacao == SituacaoEvento.ABERTO,
        having=total_confirmadas() < Evento.capacidade,
    )


@router.get("/{evento_id}", response_model=EventoResumo, summary="Consultar evento")
def consultar(evento_id: int, db: Session = Depends(get_db)):
    evento = obter_evento(db, evento_id)
    return to_resumo(evento, contar_confirmadas(db, evento_id))


@router.put("/{evento_id}", response_model=EventoResumo, summary="Atualizar evento")
def atualizar(evento_id: int, dados: EventoUpdate, db: Session = Depends(get_db)):
    evento = obter_evento(db, evento_id, lock=True)
    if evento.situacao in (SituacaoEvento.ENCERRADO, SituacaoEvento.CANCELADO):
        raise HTTPException(409, f"Evento {evento.situacao.value} não pode ser alterado")

    campos = {
        k: v
        for k, v in dados.model_dump(exclude_unset=True).items()
        if v is not None or k == "descricao"
    }
    confirmados = contar_confirmadas(db, evento_id)
    if "capacidade" in campos and campos["capacidade"] < confirmados:
        raise HTTPException(
            409,
            f"Capacidade não pode ser menor que as inscrições confirmadas ({confirmados})",
        )
    for campo, valor in campos.items():
        setattr(evento, campo, valor)
    if evento.data_fim < evento.data_inicio:
        raise HTTPException(422, "data_fim deve ser maior ou igual a data_inicio")

    db.commit()
    return to_resumo(evento, confirmados)


@router.delete("/{evento_id}", status_code=204, summary="Excluir evento")
def excluir(evento_id: int, db: Session = Depends(get_db)):
    evento = obter_evento(db, evento_id, lock=True)
    possui = db.scalar(select(func.count(Inscricao.id)).where(Inscricao.evento_id == evento_id))
    if possui:
        raise HTTPException(409, "Evento possui inscrições; cancele o evento em vez de excluí-lo")
    db.delete(evento)
    db.commit()
    return Response(status_code=204)


def _transicao(db: Session, evento_id: int, permitidas: set, nova: SituacaoEvento) -> EventoResumo:
    evento = obter_evento(db, evento_id, lock=True)
    if evento.situacao not in permitidas:
        de = ", ".join(sorted(s.value for s in permitidas))
        raise HTTPException(
            409, f"Transição inválida: evento está {evento.situacao.value}; só é possível a partir de {de}"
        )
    evento.situacao = nova
    db.commit()
    return to_resumo(evento, contar_confirmadas(db, evento_id))


@router.post("/{evento_id}/abrir", response_model=EventoResumo, summary="Abrir evento para inscrições")
def abrir(evento_id: int, db: Session = Depends(get_db)):
    return _transicao(db, evento_id, {SituacaoEvento.PLANEJADO}, SituacaoEvento.ABERTO)


@router.post("/{evento_id}/encerrar", response_model=EventoResumo, summary="Encerrar evento")
def encerrar(evento_id: int, db: Session = Depends(get_db)):
    return _transicao(db, evento_id, {SituacaoEvento.ABERTO}, SituacaoEvento.ENCERRADO)


@router.post("/{evento_id}/cancelar", response_model=EventoResumo, summary="Cancelar evento")
def cancelar(evento_id: int, db: Session = Depends(get_db)):
    return _transicao(
        db, evento_id, {SituacaoEvento.PLANEJADO, SituacaoEvento.ABERTO}, SituacaoEvento.CANCELADO
    )


@router.get(
    "/{evento_id}/participantes",
    response_model=list[InscritoOut],
    summary="Listar participantes inscritos em um evento",
)
def participantes_inscritos(
    evento_id: int,
    situacao: SituacaoInscricao = SituacaoInscricao.CONFIRMADA,
    db: Session = Depends(get_db),
):
    obter_evento(db, evento_id)
    inscricoes = db.scalars(
        select(Inscricao)
        .options(joinedload(Inscricao.participante))
        .where(Inscricao.evento_id == evento_id, Inscricao.situacao == situacao)
        .order_by(Inscricao.criada_em, Inscricao.id)
    ).all()
    return [
        InscritoOut(
            inscricao_id=i.id,
            situacao=i.situacao,
            criada_em=i.criada_em,
            participante=ParticipanteOut.model_validate(i.participante),
        )
        for i in inscricoes
    ]
