from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from .models import SituacaoEvento, SituacaoInscricao


def _sem_fuso(v: Optional[datetime]) -> Optional[datetime]:
    return v.replace(tzinfo=None) if v is not None else v


class ParticipanteCreate(BaseModel):
    nome: str = Field(min_length=1, max_length=150, examples=["Ana Souza"])
    email: EmailStr = Field(examples=["ana@exemplo.com"])


class ParticipanteUpdate(BaseModel):
    nome: Optional[str] = Field(default=None, min_length=1, max_length=150)
    email: Optional[EmailStr] = None


class ParticipanteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    email: str
    criado_em: datetime


class EventoCreate(BaseModel):
    titulo: str = Field(min_length=1, max_length=200)
    descricao: Optional[str] = None
    data_inicio: datetime
    data_fim: datetime
    capacidade: int = Field(gt=0)

    @field_validator("data_inicio", "data_fim")
    @classmethod
    def _fuso(cls, v):
        return _sem_fuso(v)

    @model_validator(mode="after")
    def _periodo(self):
        if self.data_fim < self.data_inicio:
            raise ValueError("data_fim deve ser maior ou igual a data_inicio")
        return self


class EventoUpdate(BaseModel):
    titulo: Optional[str] = Field(default=None, min_length=1, max_length=200)
    descricao: Optional[str] = None
    data_inicio: Optional[datetime] = None
    data_fim: Optional[datetime] = None
    capacidade: Optional[int] = Field(default=None, gt=0)

    @field_validator("data_inicio", "data_fim")
    @classmethod
    def _fuso(cls, v):
        return _sem_fuso(v)


class EventoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    titulo: str
    descricao: Optional[str]
    data_inicio: datetime
    data_fim: datetime
    capacidade: int
    situacao: SituacaoEvento


class EventoResumo(EventoOut):
    confirmados: int
    vagas_restantes: int


class InscricaoCreate(BaseModel):
    participante_id: int
    evento_id: int


class InscricaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    participante_id: int
    evento_id: int
    situacao: SituacaoInscricao
    criada_em: datetime
    cancelada_em: Optional[datetime]


class InscricaoComEvento(InscricaoOut):
    evento: EventoOut


class InscritoOut(BaseModel):
    inscricao_id: int
    situacao: SituacaoInscricao
    criada_em: datetime
    participante: ParticipanteOut


class ConfirmadosPorEvento(BaseModel):
    evento_id: int
    titulo: str
    situacao: SituacaoEvento
    confirmados: int


class VagasPorEvento(BaseModel):
    evento_id: int
    titulo: str
    situacao: SituacaoEvento
    capacidade: int
    confirmados: int
    vagas_restantes: int


class ParticipanteMultiplosEventos(BaseModel):
    participante: ParticipanteOut
    total_eventos: int
    eventos: list[EventoOut]
