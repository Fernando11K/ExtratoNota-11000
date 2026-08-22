class Operacao:

    def __init__(self, data, tipo, ativo, quantidade, valor, strike=None):
        self.data = data
        self.tipo = "Compra" if tipo == "C" else "Venda"
        self.ativo = ativo
        self.quantidade = quantidade
        self.valor = valor
        self.strike = strike

    @property
    def total(self):
        # Compra = saída de caixa (−); Venda = entrada (+)
        return (
            -self.quantidade * self.valor
            if self.tipo == "Compra"
            else self.quantidade * self.valor
        )

    def __str__(self):
        detalhes = (
            f" Data: {self.data} Tipo: {self.tipo} Ativo: {self.ativo} "
            f"Quantidade: {self.quantidade}  Preço: R$ {self.valor} Total: R$ {self.total}"
        )

        if self.strike:
            detalhes += f" | Strike: R$ {self.strike:.2f}"

        return detalhes
