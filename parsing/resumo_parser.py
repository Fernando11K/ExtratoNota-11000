import logging

from model.custo import Custo
from parsing.decimal_utils import converte_decimal, normaliza_string_decimal
from parsing.patterns import (
    RE_VALOR_FIM_LINHA,
    RE_VALORES_IRRF,
    RE_VALORES_MONETARIOS,
)

log = logging.getLogger(__name__)

ROTULOS_CUSTO: tuple[tuple[str, str, bool], ...] = (
    ("Taxa de liquidação", "Taxa de liquidação", False),
    ("Taxa de Registro", "Taxa de Registro", False),
    ("Taxa de termo/opções", "Taxa de termo/opções", False),
    ("Taxa A.N.A.", "Taxa A.N.A.", False),
    ("Emolumentos", "Emolumentos", False),
    ("Taxa de Transf. de Ativos", "Taxa de Transf. de Ativos", False),
    ("Taxa Operacional", "Taxa Operacional", False),
    ("Execução", "Execução", False),
    ("Taxa de Custódia", "Taxa de Custódia", False),
    ("Impostos", "Impostos", False),
    ("I.R.R.F. s/ operações", "I.R.R.F. s/ operações", True),
)


class ResumoFinanceiroParser:
    def parse(self, linhas: list[str], data_pregao: str) -> list[Custo]:
        custos: list[Custo] = []

        for linha in linhas:
            for rotulo, descricao, usar_irrf in ROTULOS_CUSTO:
                if rotulo not in linha:
                    continue

                if usar_irrf:
                    match = RE_VALORES_IRRF.search(linha)
                else:
                    match = RE_VALORES_MONETARIOS.search(linha)
                    if match is None:
                        match = RE_VALOR_FIM_LINHA.search(linha)
                if match is None:
                    log.warning(
                        "Valor não encontrado em '%s' (pregão %s)",
                        linha.strip(),
                        data_pregao,
                    )
                    break

                valor = converte_decimal(normaliza_string_decimal(match.group(1)))
                custos.append(Custo(data_pregao, descricao, valor))
                break

        return custos
