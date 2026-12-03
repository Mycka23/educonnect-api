import enum
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class SituacaoEvento(str, enum.Enum):
    PLANEJADO = "PLANEJADO"
    ABERTO = "ABERTO"
    ENCERRADO = "ENCERRADO"
    CANCELADO = "CANCELADO"


class SituacaoInscricao(str, enum.Enum):
    CONFIRMADA = "CONFIRMADA"
    CANCELADA = "CANCELADA"


def _enum(cls):
    return Enum(cls, values_callable=lambda e: [m.value for m in e], name=cls.__name__.lower())


class Participante(Base):
    __tablename__ = "participantes"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(150), unique=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Evento(Base):
    __tablename__ = "eventos"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    titulo: Mapped[str] = mapped_column(String(200))
    descricao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    data_inicio: Mapped[datetime] = mapped_column(DateTime)
    data_fim: Mapped[datetime] = mapped_column(DateTime)
    capacidade: Mapped[int] = mapped_column(Integer)
    situacao: Mapped[SituacaoEvento] = mapped_column(
        _enum(SituacaoEvento), default=SituacaoEvento.PLANEJADO
    )
    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Inscricao(Base):
    __tablename__ = "inscricoes"
    __table_args__ = (
        UniqueConstraint("participante_id", "evento_id", name="uq_inscricao_participante_evento"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    participante_id: Mapped[int] = mapped_column(ForeignKey("participantes.id"))
    evento_id: Mapped[int] = mapped_column(ForeignKey("eventos.id"))
    situacao: Mapped[SituacaoInscricao] = mapped_column(
        _enum(SituacaoInscricao), default=SituacaoInscricao.CONFIRMADA
    )
    criada_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    cancelada_em: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    participante: Mapped[Participante] = relationship()
    evento: Mapped[Evento] = relationship()
