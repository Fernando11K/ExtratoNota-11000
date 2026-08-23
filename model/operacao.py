from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Operacao:
    data: str
    tipo: str
    ativo: str
    quantidade: int
    valor: Decimal
    strike: Decimal | None = None

    @classmethod
    def from_codigo(
        cls,
        data: str,
        codigo_tipo: str,
        ativo: str,
        quantidade: int,
        valor: Decimal,
        strike: Decimal | None = None,
    ) -> "Operacao":
        tipo = "Compra" if codigo_tipo == "C" else "Venda"
        return cls(data, tipo, ativo, quantidade, valor, strike)

    @property
    def total(self) -> Decimal:
        # Compra = saída de caixa (−); Venda = entrada (+)
        if self.tipo == "Compra":
            return -self.quantidade * self.valor
        return self.quantidade * self.valor

    def __str__(self) -> str:
        detalhes = (
            f" Data: {self.data} Tipo: {self.tipo} Ativo: {self.ativo} "
            f"Quantidade: {self.quantidade}  Preço: R$ {self.valor} Total: R$ {self.total}"
        )
        if self.strike:
            detalhes += f" | Strike: R$ {self.strike:.2f}"
        return detalhes
