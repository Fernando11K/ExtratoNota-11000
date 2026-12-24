from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Custo:
    data: str
    descricao: str
    valor: Decimal

    @property
    def tipo(self) -> str:
        if self.descricao in {"Impostos", "I.R.R.F. s/ operações"}:
            return "IRRF"
        return "Custo"

    def __str__(self) -> str:
        return (
            f"Data: {self.data} Tipo: {self.tipo} "
            f"Descrição: {self.descricao} Valor: R$ {self.valor}"
        )
