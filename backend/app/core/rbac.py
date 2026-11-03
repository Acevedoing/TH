import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum


class Alcance(StrEnum):
    PROPIO = "propio"
    EQUIPO = "equipo"
    AREA = "area"
    SEDE = "sede"
    EMPRESA = "empresa"


_ORDEN = {Alcance.PROPIO: 0, Alcance.EQUIPO: 1, Alcance.AREA: 2, Alcance.SEDE: 3, Alcance.EMPRESA: 4}


@dataclass(frozen=True)
class AlcanceOtorgado:
    alcance: Alcance
    ref_id: uuid.UUID | None = None  # sede o área cuando el alcance es SEDE/AREA


@dataclass(frozen=True)
class Principal:
    usuario_id: uuid.UUID
    email: str
    nombre: str
    colaborador_id: uuid.UUID | None
    roles: frozenset[str]
    permisos: Mapping[str, frozenset[AlcanceOtorgado]] = field(default_factory=dict)
    debe_cambiar_password: bool = False

    def tiene(self, permiso: str, alcance_minimo: Alcance = Alcance.PROPIO) -> bool:
        return any(_ORDEN[o.alcance] >= _ORDEN[alcance_minimo] for o in self.permisos.get(permiso, ()))

    def alcance_maximo(self, permiso: str) -> Alcance | None:
        otorgados = self.permisos.get(permiso)
        if not otorgados:
            return None
        return max((o.alcance for o in otorgados), key=_ORDEN.__getitem__)

    def referencias(self, permiso: str, alcance: Alcance) -> set[uuid.UUID]:
        """IDs de sede/área sobre los que se tiene el permiso con ese alcance."""
        return {o.ref_id for o in self.permisos.get(permiso, ()) if o.alcance == alcance and o.ref_id}
