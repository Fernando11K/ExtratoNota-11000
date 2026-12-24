"""Resultado líquido mensal com estoque a preço de custo."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from export.mapper import ROTULO_TOTAL_DIA
from export.styles import ROTULO_TOTAL_GERAL

_MESES_CALL = "ABCDEFGHIJKL"
_MESES_PUT = "MNOPQRSTUVWX"
_RE_SERIE_OPCAO = re.compile(r"^([A-Z]{4})([A-X])")
_ACOES = {"BRASIL", "ITAUUNIBANCO", "LIGHT", "PETROBRAS"}


@dataclass
class _Posicao:
    quantidade: int = 0
    custo_medio: Decimal = Decimal("0")


def resultado_liquido_mensal(
    df_negocios: pd.DataFrame,
    df_custos: pd.DataFrame,
    data_referencia: date | None = None,
) -> pd.DataFrame:
    if df_negocios.empty and df_custos.empty:
        return pd.DataFrame(columns=["Mês", "Resultado líquido", "Acumulado"])

    negocios = df_negocios.copy()
    negocios["Data"] = negocios["Data Pregão"].map(_parse_data)
    negocios = negocios.sort_values(["Data", "Ativo"], kind="mergesort")

    ultima_data = negocios["Data"].max().date() if not negocios.empty else date.today()
    referencia = data_referencia or max(date.today(), ultima_data)

    caixa = _caixa_por_mes(negocios, df_custos)
    posicoes: dict[str, _Posicao] = {}
    abertura: dict[str, date] = {}
    estoque_fim_mes: dict[str, Decimal] = {}

    eventos = _eventos(negocios)
    trades_por_mes: dict[str, list[dict]] = {}
    for _, trades in eventos:
        for trade in trades:
            trades_por_mes.setdefault(trade["Data"].strftime("%Y-%m"), []).append(trade)

    meses_base = sorted(set(caixa) | set(trades_por_mes))
    if not meses_base:
        return pd.DataFrame(columns=["Mês", "Resultado líquido", "Acumulado"])

    for mes in _meses_entre(meses_base[0], max(meses_base[-1], referencia.strftime("%Y-%m"))):
        for trade in trades_por_mes.get(mes, []):
            _aplicar_negocio(posicoes, abertura, trade)
        limite = min(_fim_mes(mes), referencia)
        _vencer_opcoes(posicoes, abertura, limite)
        estoque_fim_mes[mes] = _estoque(posicoes)
        if mes >= referencia.strftime("%Y-%m"):
            break

    meses = sorted(set(caixa) | set(estoque_fim_mes))
    linhas = []
    acumulado = Decimal("0")
    estoque_anterior = Decimal("0")
    for mes in meses:
        estoque_atual = estoque_fim_mes.get(mes, estoque_anterior)
        resultado = _q(caixa.get(mes, Decimal("0")) + (estoque_atual - estoque_anterior))
        acumulado = _q(acumulado + resultado)
        linhas.append(
            {
                "Mês": mes,
                "Resultado líquido": float(resultado),
                "Acumulado": float(acumulado),
            },
        )
        estoque_anterior = estoque_atual

    return pd.DataFrame(linhas)


def situacao_atual(
    df_negocios: pd.DataFrame,
    df_custos: pd.DataFrame,
    mensal: pd.DataFrame,
) -> dict[str, object]:
    bruto = _q(sum((_decimal(v) for v in df_negocios.get("Total", [])), Decimal("0")))
    custos = _q(sum((_decimal(v) for v in _custos_de_caixa(df_custos)["Valor"]), Decimal("0")))
    liquido = _decimal(mensal["Acumulado"].iloc[-1]) if not mensal.empty else Decimal("0")
    if liquido < 0:
        situacao = "Prejuízo"
    elif liquido > 0:
        situacao = "Lucro"
    else:
        situacao = "Zerado"
    return {
        "Resultado líquido": float(liquido),
        "Resultado bruto": float(bruto),
        "Custos e impostos": float(custos),
        "Situação": situacao,
        "Posição": "Zerada" if _posicao_zerada(df_negocios) else "Em aberto",
    }


def _posicao_zerada(df_negocios: pd.DataFrame) -> bool:
    if df_negocios.empty:
        return True
    posicoes: dict[str, _Posicao] = {}
    abertura: dict[str, date] = {}
    negocios = df_negocios.copy()
    negocios["Data"] = negocios["Data Pregão"].map(_parse_data)
    negocios = negocios.sort_values(["Data", "Ativo"], kind="mergesort")
    for _, trades in _eventos(negocios):
        for trade in trades:
            _aplicar_negocio(posicoes, abertura, trade)
    ultima = negocios["Data"].max().date()
    _vencer_opcoes(posicoes, abertura, max(date.today(), ultima))
    return all(pos.quantidade == 0 for pos in posicoes.values())


def _meses_entre(inicio: str, fim: str) -> list[str]:
    ano, mes = map(int, inicio.split("-"))
    ano_fim, mes_fim = map(int, fim.split("-"))
    meses = []
    while (ano, mes) <= (ano_fim, mes_fim):
        meses.append(f"{ano:04d}-{mes:02d}")
        mes += 1
        if mes == 13:
            mes = 1
            ano += 1
    return meses


def _fim_mes(mes: str) -> date:
    ano, numero = map(int, mes.split("-"))
    if numero == 12:
        return date(ano, 12, 31)
    return date(ano, numero + 1, 1) - timedelta(days=1)


def _eventos(negocios: pd.DataFrame) -> list[tuple[date, list[dict]]]:
    if negocios.empty:
        return []
    agrupado: dict[date, list[dict]] = {}
    for registro in negocios.to_dict("records"):
        data = registro["Data"].date()
        agrupado.setdefault(data, []).append(registro)
    eventos = []
    for data in sorted(agrupado):
        trades = sorted(agrupado[data], key=_ordem_negocio)
        eventos.append((data, trades))
    return eventos


def _ordem_negocio(registro: dict) -> tuple[int, str]:
    ativo = str(registro["Ativo"])
    if _eh_exercicio(registro):
        categoria = 1
    elif _eh_opcao(registro):
        categoria = 0
    else:
        categoria = 2
    return categoria, ativo


def _aplicar_negocio(
    posicoes: dict[str, _Posicao],
    abertura: dict[str, date],
    registro: dict,
) -> None:
    ativo = str(registro["Ativo"])
    tipo = "C" if registro["Tipo Operação"] == "Compra" else "V"
    quantidade = int(registro["Quantidade"])
    preco = _decimal(registro["Valor"])
    data = registro["Data"].date()

    if _eh_exercicio(registro):
        serie = _serie_opcao(ativo)
        _zerar_opcao(posicoes, serie)
        abertura.pop(serie, None)
        _aplicar(posicoes, _acao_do_exercicio(ativo), tipo, quantidade, preco)
        return

    if _eh_opcao(registro):
        antes = posicoes.get(ativo, _Posicao()).quantidade
        _aplicar(posicoes, ativo, tipo, quantidade, preco)
        depois = posicoes[ativo].quantidade
        if antes == 0 and depois != 0:
            abertura[ativo] = data
        elif depois == 0:
            abertura.pop(ativo, None)
        return

    _aplicar(posicoes, ativo, tipo, quantidade, preco)


def _vencer_opcoes(
    posicoes: dict[str, _Posicao],
    abertura: dict[str, date],
    data_limite: date,
) -> None:
    for serie, posicao in list(posicoes.items()):
        if posicao.quantidade == 0 or not _parece_opcao(serie):
            continue
        vencimento = _data_vencimento_opcao(serie, abertura.get(serie, data_limite))
        if vencimento is None or vencimento > data_limite:
            continue
        _zerar_opcao(posicoes, serie)
        abertura.pop(serie, None)


def _zerar_opcao(posicoes: dict[str, _Posicao], serie: str) -> None:
    posicao = posicoes.get(serie)
    if posicao is None or posicao.quantidade == 0:
        return
    if posicao.quantidade > 0:
        _aplicar(posicoes, serie, "V", posicao.quantidade, Decimal("0"))
    else:
        _aplicar(posicoes, serie, "C", -posicao.quantidade, Decimal("0"))


def _aplicar(
    posicoes: dict[str, _Posicao],
    ticker: str,
    tipo_cv: str,
    quantidade: int,
    preco: Decimal,
) -> None:
    pos = posicoes.setdefault(ticker, _Posicao())
    if tipo_cv == "C":
        if pos.quantidade >= 0:
            nova_qtd = pos.quantidade + quantidade
            if nova_qtd > 0:
                pos.custo_medio = (
                    (Decimal(pos.quantidade) * pos.custo_medio + Decimal(quantidade) * preco)
                    / Decimal(nova_qtd)
                )
            pos.quantidade = nova_qtd
        else:
            qtd_fechar = min(quantidade, -pos.quantidade)
            pos.quantidade += qtd_fechar
            restante = quantidade - qtd_fechar
            if restante > 0:
                pos.custo_medio = preco
                pos.quantidade = restante
            elif pos.quantidade == 0:
                pos.custo_medio = Decimal("0")
        return

    if pos.quantidade <= 0:
        nova_qtd_abs = abs(pos.quantidade) + quantidade
        pos.custo_medio = (
            (Decimal(abs(pos.quantidade)) * pos.custo_medio + Decimal(quantidade) * preco)
            / Decimal(nova_qtd_abs)
        )
        pos.quantidade -= quantidade
        return

    qtd_fechar = min(quantidade, pos.quantidade)
    pos.quantidade -= qtd_fechar
    restante = quantidade - qtd_fechar
    if restante > 0:
        pos.custo_medio = preco
        pos.quantidade = -restante
    elif pos.quantidade == 0:
        pos.custo_medio = Decimal("0")


def _estoque(posicoes: dict[str, _Posicao]) -> Decimal:
    total = sum(
        (Decimal(pos.quantidade) * pos.custo_medio for pos in posicoes.values()),
        Decimal("0"),
    )
    return _q(total)


def _caixa_por_mes(negocios: pd.DataFrame, df_custos: pd.DataFrame) -> dict[str, Decimal]:
    caixa: dict[str, Decimal] = {}
    if not negocios.empty:
        for _, row in negocios.iterrows():
            mes = row["Data"].strftime("%Y-%m")
            caixa[mes] = caixa.get(mes, Decimal("0")) + _decimal(row["Total"])
    custos = _custos_de_caixa(df_custos)
    if not custos.empty:
        for _, row in custos.iterrows():
            mes = _parse_data(row["Data Pregão"]).strftime("%Y-%m")
            caixa[mes] = caixa.get(mes, Decimal("0")) - _decimal(row["Valor"])
    return {mes: _q(valor) for mes, valor in caixa.items()}


def _custos_de_caixa(df_custos: pd.DataFrame) -> pd.DataFrame:
    if df_custos.empty:
        return pd.DataFrame(columns=["Data Pregão", "Valor"])
    mascara = df_custos["Descrição"].isin({ROTULO_TOTAL_DIA, ROTULO_TOTAL_GERAL})
    uteis = df_custos.loc[~mascara].copy()
    caixa = uteis[(uteis["Tipo"] == "Custo") | (uteis["Descrição"] == "Impostos")]
    return caixa[["Data Pregão", "Valor"]]


def _eh_exercicio(registro: dict) -> bool:
    ativo = str(registro["Ativo"])
    strike = registro.get("Strike")
    if not ativo.endswith("E") or _vazio(strike):
        return False
    return abs(_decimal(registro["Valor"]) - _decimal(strike)) <= Decimal("0.01")


def _eh_opcao(registro: dict) -> bool:
    return (not _vazio(registro.get("Strike"))) and not _eh_exercicio(registro)


def _parece_opcao(ticker: str) -> bool:
    return ticker not in _ACOES and _RE_SERIE_OPCAO.match(ticker) is not None


def _serie_opcao(ativo: str) -> str:
    if ativo.endswith("E") and _RE_SERIE_OPCAO.match(ativo[:-1] or ""):
        return ativo[:-1]
    return ativo


def _acao_do_exercicio(ativo: str) -> str:
    serie = _serie_opcao(ativo)
    if serie.startswith("PETR"):
        return "PETROBRAS"
    match = _RE_SERIE_OPCAO.match(serie)
    return match.group(1) if match else serie


def _data_vencimento_opcao(ativo: str, data_ref: date) -> date | None:
    serie = _serie_opcao(ativo)
    match = _RE_SERIE_OPCAO.match(serie)
    if match is None:
        return None
    letra = match.group(2)
    if letra in _MESES_CALL:
        mes = _MESES_CALL.index(letra) + 1
    elif letra in _MESES_PUT:
        mes = _MESES_PUT.index(letra) + 1
    else:
        return None
    ano = data_ref.year
    if mes < data_ref.month:
        ano += 1
    return _terceira_sexta(ano, mes)


def _terceira_sexta(ano: int, mes: int) -> date:
    primeiro = date(ano, mes, 1)
    delta = (4 - primeiro.weekday()) % 7
    return date(ano, mes, 1 + delta + 14)


def _parse_data(valor) -> datetime:
    if isinstance(valor, datetime):
        return valor
    if isinstance(valor, date):
        return datetime(valor.year, valor.month, valor.day)
    return datetime.strptime(str(valor), "%d/%m/%Y")


def _decimal(valor) -> Decimal:
    if isinstance(valor, Decimal):
        return valor
    if _vazio(valor):
        return Decimal("0")
    return Decimal(str(valor))


def _vazio(valor) -> bool:
    if valor is None:
        return True
    try:
        return bool(pd.isna(valor))
    except TypeError:
        return False


def _q(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
