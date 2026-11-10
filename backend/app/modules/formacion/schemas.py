import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.formacion.models import CategoriaCurso, EstadoSesion, Modalidad


class Pregunta(BaseModel):
    texto: str = Field(min_length=3, max_length=500)
    opciones: list[str] = Field(min_length=2, max_length=6)
    correcta: int = Field(ge=0)

    @model_validator(mode="after")
    def _correcta_en_rango(self) -> "Pregunta":
        if self.correcta >= len(self.opciones):
            raise ValueError("La respuesta correcta debe ser una de las opciones")
        return self


class CursoIn(BaseModel):
    empresa_id: uuid.UUID
    codigo: str = Field(min_length=2, max_length=20)
    nombre: str = Field(min_length=3, max_length=200)
    categoria: CategoriaCurso
    modalidad: Modalidad = Modalidad.PRESENCIAL
    horas: Decimal = Field(gt=0, max_digits=6, decimal_places=2)
    vigencia_meses: int | None = Field(default=None, ge=1, le=120)
    puntaje_minimo: int = Field(default=70, ge=0, le=100)
    descripcion: str | None = None
    evaluacion: list[Pregunta] = []


class CursoActualizar(BaseModel):
    nombre: str | None = Field(default=None, min_length=3, max_length=200)
    categoria: CategoriaCurso | None = None
    modalidad: Modalidad | None = None
    horas: Decimal | None = Field(default=None, gt=0, max_digits=6, decimal_places=2)
    vigencia_meses: int | None = Field(default=None, ge=1, le=120)
    puntaje_minimo: int | None = Field(default=None, ge=0, le=100)
    descripcion: str | None = None
    evaluacion: list[Pregunta] | None = None


class CursoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    empresa_id: uuid.UUID
    codigo: str
    nombre: str
    categoria: CategoriaCurso
    modalidad: Modalidad
    horas: Decimal
    vigencia_meses: int | None
    puntaje_minimo: int
    descripcion: str | None
    evaluacion: list[dict]


class RequisitoIn(BaseModel):
    curso_id: uuid.UUID
    cargo_id: uuid.UUID
    plazo_dias_ingreso: int = Field(default=30, ge=0, le=365)


class RequisitoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    curso_id: uuid.UUID
    cargo_id: uuid.UUID
    plazo_dias_ingreso: int
    curso_nombre: str | None = None


class SesionIn(BaseModel):
    curso_id: uuid.UUID
    inicio: datetime
    fin: datetime
    lugar: str = Field(min_length=2, max_length=200)
    facilitador: str = Field(min_length=2, max_length=150)
    cupo: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _rango(self) -> "SesionIn":
        if self.inicio.tzinfo is None or self.fin.tzinfo is None:
            raise ValueError("Las fechas de la sesión deben incluir zona horaria")
        if self.fin <= self.inicio:
            raise ValueError("La sesión debe terminar después de empezar")
        return self


class SesionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    curso_id: uuid.UUID
    curso_nombre: str | None = None
    tiene_evaluacion: bool = False
    inicio: datetime
    fin: datetime
    lugar: str
    facilitador: str
    cupo: int | None
    estado: EstadoSesion
    convocados: int = 0
    asistentes: int = 0


class ConvocarIn(BaseModel):
    colaborador_ids: list[uuid.UUID] = []
    cargo_id: uuid.UUID | None = None


class ParticipanteOut(BaseModel):
    colaborador_id: uuid.UUID
    nombre: str
    convocado: bool
    asistio: bool
    metodo: str | None
    pre: Decimal | None
    post: Decimal | None
    aprobado: bool | None
    certificado: str | None


class Eficacia(BaseModel):
    convocados: int
    asistentes: int
    porcentaje_asistencia: Decimal | None
    promedio_pre: Decimal | None
    promedio_post: Decimal | None
    mejora: Decimal | None
    porcentaje_aprobacion: Decimal | None


class DetalleSesion(BaseModel):
    sesion: SesionOut
    participantes: list[ParticipanteOut]
    eficacia: Eficacia


class QrOut(BaseModel):
    token: str
    url: str
    expira_en_segundos: int


class AsistenciaIn(BaseModel):
    token: str | None = None
    firma_imagen: str | None = Field(
        default=None, pattern=r"^data:image/png;base64,[A-Za-z0-9+/=]+$", max_length=300_000
    )


class AsistenciaManualIn(BaseModel):
    colaborador_ids: list[uuid.UUID] = Field(min_length=1)


class PreguntaPublica(BaseModel):
    texto: str
    opciones: list[str]


class EvaluacionOut(BaseModel):
    momento: Literal["pre", "post"]
    preguntas: list[PreguntaPublica]
    puntaje_minimo: int
    intentos_restantes: int


class RespuestasIn(BaseModel):
    momento: Literal["pre", "post"]
    respuestas: list[int]


class ResultadoEvaluacion(BaseModel):
    momento: str
    correctas: int
    total: int
    puntaje: Decimal
    aprobado: bool
    certificado: str | None = None


class MiSesion(BaseModel):
    sesion: SesionOut
    asistio: bool
    pre: Decimal | None
    post: Decimal | None
    aprobado: bool | None


class CertificadoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    colaborador_id: uuid.UUID
    colaborador_nombre: str | None = None
    curso_id: uuid.UUID
    curso_nombre: str | None = None
    origen: str
    codigo_verificacion: str
    emitido_el: date
    vence_el: date | None
    puntaje: Decimal | None
    emisor_externo: str | None
    revocado: bool


class CertificadoExternoIn(BaseModel):
    colaborador_id: uuid.UUID
    curso_id: uuid.UUID
    emitido_el: date
    vence_el: date | None = None
    emisor_externo: str = Field(min_length=2, max_length=200)
    archivo_id: uuid.UUID | None = None


class CumplimientoItem(BaseModel):
    colaborador_id: uuid.UUID
    colaborador_nombre: str
    cargo: str
    curso_id: uuid.UUID
    curso_nombre: str
    categoria: CategoriaCurso
    estado: str
    vence_el: date | None
    fecha_limite: date | None


class Verificacion(BaseModel):
    valido: bool
    estado: str
    titular: str | None = None
    documento: str | None = None
    curso: str | None = None
    horas: Decimal | None = None
    emitido_el: date | None = None
    vence_el: date | None = None
    empresa: str | None = None
