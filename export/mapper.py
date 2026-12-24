import pandas as pd

from model.custo import Custo
from model.operacao import Operacao

ROTULO_TOTAL_DIA = "Total"

_LARGURAS_NEGOCIOS = {
    "Data Pregão": 18,
    "Tipo Operação": 18,
    "Ativo": 12,
    "Quantidade": 15,
    "Valor": 16,
    "Total": 16,
    "Strike": 14,
}

_LARGURAS_CUSTOS = {
    "Data Pregão": 18,
    "Descrição": 32,
    "Tipo": 14,
    "Valor": 16,
}


def negocios_para_dataframe(operacoes: list[Operacao]) -> pd.DataFrame:
    dados = [
        {
            "Data Pregão": operacao.data,
            "Tipo Operação": operacao.tipo,
            "Ativo": operacao.ativo,
            "Strike": operacao.strike,
            "Quantidade": operacao.quantidade,
            "Valor": operacao.valor,
            "Total": operacao.total,
        }
        for operacao in operacoes
    ]
    return pd.DataFrame(dados)


def _linha_custo(custo: Custo) -> dict:
    return {
        "Data Pregão": custo.data,
        "Descrição": custo.descricao,
        "Tipo": custo.tipo,
        "Valor": custo.valor,
    }


def _linha_total_dia(valor, data: str) -> dict:
    return {
        "Data Pregão": data,
        "Descrição": ROTULO_TOTAL_DIA,
        "Tipo": "",
        "Valor": valor,
    }


def custos_para_dataframe(
    custos: list[Custo],
    totais_por_dia: bool = False,
) -> pd.DataFrame:
    colunas = ["Data Pregão", "Descrição", "Tipo", "Valor"]
    if not custos:
        return pd.DataFrame(columns=colunas)

    if not totais_por_dia:
        return pd.DataFrame([_linha_custo(custo) for custo in custos])

    dados: list[dict] = []
    grupo_data = custos[0].data
    grupo_valores = []

    for custo in custos:
        if custo.data != grupo_data:
            dados.append(_linha_total_dia(sum(grupo_valores), grupo_data))
            grupo_data = custo.data
            grupo_valores = []

        dados.append(_linha_custo(custo))
        if custo.tipo == "Custo":
            grupo_valores.append(custo.valor)

    dados.append(_linha_total_dia(sum(grupo_valores), grupo_data))
    return pd.DataFrame(dados)


def larguras_negocios() -> dict[str, int]:
    return dict(_LARGURAS_NEGOCIOS)


def larguras_custos() -> dict[str, int]:
    return dict(_LARGURAS_CUSTOS)
