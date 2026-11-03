from typing import Annotated

from fastapi import Query
from pydantic import BaseModel


class Pagina[T](BaseModel):
    items: list[T]
    total: int
    pagina: int
    tamano: int


class ParamsPagina(BaseModel):
    pagina: int = 1
    tamano: int = 50

    @property
    def offset(self) -> int:
        return (self.pagina - 1) * self.tamano


def params_pagina(
    pagina: Annotated[int, Query(ge=1)] = 1,
    tamano: Annotated[int, Query(ge=1, le=200)] = 50,
) -> ParamsPagina:
    return ParamsPagina(pagina=pagina, tamano=tamano)
