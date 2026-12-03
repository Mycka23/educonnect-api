from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import Inscricao, Participante, SituacaoInscricao
from ..schemas import (
    InscricaoComEvento,
    ParticipanteCreate,
    ParticipanteOut,
    ParticipanteUpdate,
)
from ..services import obter_participante

router = APIRouter(prefix="/participantes", tags=["Participantes"])


def _email_em_uso(db: Session, email: str, ignorar_id: Optional[int] = None) -> bool:
    stmt = select(Participante.id).where(Participante.email == email)
    if ignorar_id is not None:
        stmt = stmt.where(Participante.id != ignorar_id)
    return db.scalar(stmt) is not None


@router.post("", response_model=ParticipanteOut, status_code=201, summary="Cadastrar participante")
def cadastrar(dados: ParticipanteCreate, db: Session = Depends(get_db)):
    if _email_em_uso(db, dados.email):
        raise HTTPException(409, "Já existe participante com este e-mail")
    participante = Participante(nome=dados.nome, email=dados.email)
    db.add(participante)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Já existe participante com este e-mail")
    db.refresh(participante)
    return participante


@router.get("", response_model=list[ParticipanteOut], summary="Listar participantes")
def listar(db: Session = Depends(get_db)):
    return db.scalars(select(Participante).order_by(Participante.id)).all()


@router.get("/{participante_id}", response_model=ParticipanteOut, summary="Consultar participante")
def consultar(participante_id: int, db: Session = Depends(get_db)):
    return obter_participante(db, participante_id)


@router.put("/{participante_id}", response_model=ParticipanteOut, summary="Atualizar participante")
def atualizar(participante_id: int, dados: ParticipanteUpdate, db: Session = Depends(get_db)):
    participante = obter_participante(db, participante_id)
    campos = {k: v for k, v in dados.model_dump(exclude_unset=True).items() if v is not None}
    if "email" in campos and _email_em_uso(db, campos["email"], participante_id):
        raise HTTPException(409, "Já existe participante com este e-mail")
    for campo, valor in campos.items():
        setattr(participante, campo, valor)
    db.commit()
    db.refresh(participante)
    return participante


@router.delete("/{participante_id}", status_code=204, summary="Excluir participante")
def excluir(participante_id: int, db: Session = Depends(get_db)):
    participante = obter_participante(db, participante_id)
    possui = db.scalar(
        select(func.count(Inscricao.id)).where(Inscricao.participante_id == participante_id)
    )
    if possui:
        raise HTTPException(409, "Participante possui inscrições e não pode ser excluído")
    db.delete(participante)
    db.commit()
    return Response(status_code=204)


@router.get(
    "/{participante_id}/inscricoes",
    response_model=list[InscricaoComEvento],
    summary="Consultar inscrições de um participante",
)
def inscricoes_do_participante(
    participante_id: int,
    situacao: Optional[SituacaoInscricao] = None,
    db: Session = Depends(get_db),
):
    obter_participante(db, participante_id)
    stmt = (
        select(Inscricao)
        .options(joinedload(Inscricao.evento))
        .where(Inscricao.participante_id == participante_id)
        .order_by(Inscricao.id)
    )
    if situacao is not None:
        stmt = stmt.where(Inscricao.situacao == situacao)
    return db.scalars(stmt).all()
