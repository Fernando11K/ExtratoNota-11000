"""Montagem de abas com tabelas e gráficos do Excel."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

import pandas as pd
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.legend import Legend
from openpyxl.chart.marker import DataPoint
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from export.mapper import ROTULO_TOTAL_DIA
from export.resultado_liquido import resultado_liquido_mensal, situacao_atual
from export.styles import FMT_MOEDA, ROTULO_TOTAL_GERAL

ABA_GRAFICOS = "Gráficos"
_MESES = {
    1: "Jan",
    2: "Fev",
    3: "Mar",
    4: "Abr",
    5: "Mai",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Set",
    10: "Out",
    11: "Nov",
    12: "Dez",
}
_COR_SERIE = "1F4E79"
_COR_POSITIVO = "1F4E79"
_COR_NEGATIVO = "C0392B"
_COR_LINHA = "C0392B"
_FILL_CABECALHO = PatternFill("solid", fgColor="1F4E79")
_FONTE_CABECALHO = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
_FONTE_TITULO = Font(name="Calibri", bold=True, size=14, color="1F4E79")
_FONTE_TEXTO = Font(name="Calibri", size=11)


def adicionar_graficos_extracao(
    wb,
    df_negocios: pd.DataFrame,
    df_custos: pd.DataFrame,
) -> None:
    mensal = _caixa_mensal(df_negocios, df_custos)
    liquido = resultado_liquido_mensal(df_negocios, df_custos)
    if not liquido.empty:
        liquido = liquido.copy()
        liquido["Mês"] = liquido["Mês"].map(_rotulo_mes)
    situacao = situacao_atual(df_negocios, df_custos, liquido)
    por_ativo = _caixa_por_ativo(df_negocios)
    ws = _nova_aba(wb)
    ws["A1"] = "Situação atual"
    ws["A1"].font = _FONTE_TITULO
    ws["A2"] = (
        "Resultado líquido = líquido das notas + variação do estoque a preço de custo. "
        "Compra de ação fica no estoque e só vira lucro ou prejuízo quando a posição fecha. "
        "Opção vencida pó entra no mês do vencimento. "
        "Barra azul sobe quando o resultado é positivo; barra vermelha desce quando é negativo."
    )
    ws["A2"].font = _FONTE_TEXTO

    linha_situacao = 4
    _escrever_tabela(
        ws,
        linha_situacao,
        ["Item", "Valor"],
        [
            ["Resultado líquido", situacao["Resultado líquido"]],
            ["Resultado bruto", situacao["Resultado bruto"]],
            ["Custos e impostos", situacao["Custos e impostos"]],
            ["Posição", situacao["Posição"]],
            ["Situação", situacao["Situação"]],
        ],
        colunas_moeda={2},
    )
    ws.cell(row=linha_situacao + 4, column=2).number_format = "@"
    ws.cell(row=linha_situacao + 5, column=2).number_format = "@"
    fill_situacao = PatternFill(
        "solid",
        fgColor="F4CCCC" if situacao["Situação"] == "Prejuízo" else "D9EAD3",
    )
    ws.cell(row=linha_situacao + 1, column=1).fill = fill_situacao
    ws.cell(row=linha_situacao + 1, column=2).fill = fill_situacao
    ws.cell(row=linha_situacao + 5, column=1).fill = fill_situacao
    ws.cell(row=linha_situacao + 5, column=2).fill = fill_situacao

    linha_liquido = linha_situacao + 8
    _escrever_tabela(
        ws,
        linha_liquido,
        ["Mês", "Resultado líquido", "Acumulado"],
        [
            [row["Mês"], row["Resultado líquido"], row["Acumulado"]]
            for _, row in liquido.iterrows()
        ],
        colunas_moeda={2, 3},
    )
    if not liquido.empty:
        _grafico_colunas(
            ws,
            titulo="Resultado líquido mês a mês",
            ancora="E4",
            linha_cabecalho=linha_liquido,
            coluna_categoria=1,
            coluna_valor=2,
            quantidade=len(liquido),
        )
        _grafico_linha(
            ws,
            titulo="Resultado líquido acumulado",
            ancora="E20",
            linha_cabecalho=linha_liquido,
            coluna_categoria=1,
            coluna_valor=3,
            quantidade=len(liquido),
        )

    ws["A38"] = "Caixa das notas"
    ws["A38"].font = _FONTE_TITULO
    ws["A39"] = (
        "Resultado de caixa = total dos negócios − custos operacionais − Impostos. "
        "IRRF de 0,005% fica de fora, como no líquido da nota. "
        "Compra de ação reduz o caixa e não é o prejuízo final."
    )
    ws["A39"].font = _FONTE_TEXTO

    linha_mensal = 41
    _escrever_tabela(
        ws,
        linha_mensal,
        ["Mês", "Resultado de caixa", "Caixa acumulado"],
        [
            [row["Mês"], row["Resultado de caixa"], row["Caixa acumulado"]]
            for _, row in mensal.iterrows()
        ],
        colunas_moeda={2, 3},
    )
    if not mensal.empty:
        _grafico_colunas(
            ws,
            titulo="Resultado de caixa mês a mês",
            ancora="E41",
            linha_cabecalho=linha_mensal,
            coluna_categoria=1,
            coluna_valor=2,
            quantidade=len(mensal),
        )
        _grafico_linha(
            ws,
            titulo="Caixa acumulado",
            ancora="E57",
            linha_cabecalho=linha_mensal,
            coluna_categoria=1,
            coluna_valor=3,
            quantidade=len(mensal),
        )

    linha_ativo = linha_mensal + len(mensal) + 3
    _escrever_tabela(
        ws,
        linha_ativo,
        ["Ativo", "Fluxo de caixa"],
        [[row["Ativo"], row["Fluxo de caixa"]] for _, row in por_ativo.iterrows()],
        colunas_moeda={2},
    )
    if not por_ativo.empty:
        _grafico_barras(
            ws,
            titulo="Fluxo de caixa por ativo",
            ancora="E73",
            linha_cabecalho=linha_ativo,
            coluna_categoria=1,
            coluna_valor=2,
            quantidade=len(por_ativo),
        )

    _ajustar_colunas(ws, 3)


def adicionar_graficos_darf(wb, df_mensal: pd.DataFrame, df_ops: pd.DataFrame) -> None:
    ws = _nova_aba(wb)
    ws["A1"] = "Gráficos da apuração"
    ws["A1"].font = _FONTE_TITULO
    ws["A2"] = (
        "Valores da aba DARF Mensal e resultado apurado por ativo. "
        "Barra azul sobe quando o resultado é positivo; barra vermelha desce quando é negativo."
    )
    ws["A2"].font = _FONTE_TEXTO

    mensal = df_mensal.copy()
    linha_mensal = 4
    _escrever_tabela(
        ws,
        linha_mensal,
        ["Mês", "DARF a pagar", "Resultado opções", "Resultado ações", "Resultado day trade"],
        [
            [
                row["Mês Referência"],
                row["DARF a Pagar"],
                row["Lucro Opções (prêmios)"],
                row["Lucro Ações Vista"],
                row["Lucro Day Trade"],
            ]
            for _, row in mensal.iterrows()
        ],
        colunas_moeda={2, 3, 4, 5},
    )
    if not mensal.empty:
        _grafico_colunas(
            ws,
            titulo="DARF a pagar por mês",
            ancora="G4",
            linha_cabecalho=linha_mensal,
            coluna_categoria=1,
            coluna_valor=2,
            quantidade=len(mensal),
        )
        _grafico_colunas(
            ws,
            titulo="Resultado mensal por modalidade",
            ancora="G20",
            linha_cabecalho=linha_mensal,
            coluna_categoria=1,
            colunas_valor=(3, 5),
            quantidade=len(mensal),
            agrupado=True,
        )

    por_ativo = _resultado_por_ativo(df_ops)
    linha_ativo = linha_mensal + len(mensal) + 3
    _escrever_tabela(
        ws,
        linha_ativo,
        ["Ativo", "Resultado apurado"],
        [[row["Ativo"], row["Resultado apurado"]] for _, row in por_ativo.iterrows()],
        colunas_moeda={2},
    )
    if not por_ativo.empty:
        _grafico_barras(
            ws,
            titulo="Resultado apurado por ativo",
            ancora="G36",
            linha_cabecalho=linha_ativo,
            coluna_categoria=1,
            coluna_valor=2,
            quantidade=len(por_ativo),
        )

    _ajustar_colunas(ws, 5)


def _caixa_mensal(df_negocios: pd.DataFrame, df_custos: pd.DataFrame) -> pd.DataFrame:
    negocios = df_negocios.copy()
    custos = _custos_de_caixa(df_custos)
    if negocios.empty and custos.empty:
        return pd.DataFrame(columns=["Mês", "Resultado de caixa", "Caixa acumulado"])

    negocios["Mes"] = negocios["Data Pregão"].map(_chave_mes)
    custos["Mes"] = custos["Data Pregão"].map(_chave_mes)
    negocios["Total"] = negocios["Total"].map(_decimal)
    custos["Valor"] = custos["Valor"].map(_decimal)

    bruto = negocios.groupby("Mes", sort=True)["Total"].sum()
    saidas = custos.groupby("Mes", sort=True)["Valor"].sum()
    meses = sorted(set(bruto.index) | set(saidas.index))

    linhas = []
    acumulado = Decimal("0")
    for mes in meses:
        resultado = _q(bruto.get(mes, Decimal("0")) - saidas.get(mes, Decimal("0")))
        acumulado = _q(acumulado + resultado)
        linhas.append(
            {
                "Mês": _rotulo_mes(mes),
                "Resultado de caixa": float(resultado),
                "Caixa acumulado": float(acumulado),
            },
        )
    return pd.DataFrame(linhas)


def _caixa_por_ativo(df_negocios: pd.DataFrame) -> pd.DataFrame:
    if df_negocios.empty:
        return pd.DataFrame(columns=["Ativo", "Fluxo de caixa"])
    agrupado = (
        df_negocios.groupby("Ativo", sort=False)["Total"]
        .sum()
        .reset_index()
        .rename(columns={"Total": "Fluxo de caixa"})
    )
    agrupado["Fluxo de caixa"] = agrupado["Fluxo de caixa"].map(lambda v: float(_q(_decimal(v))))
    return agrupado.sort_values("Fluxo de caixa", kind="mergesort")


def _resultado_por_ativo(df_ops: pd.DataFrame) -> pd.DataFrame:
    if df_ops.empty:
        return pd.DataFrame(columns=["Ativo", "Resultado apurado"])
    agrupado = (
        df_ops.groupby("Ativo", sort=False)["Resultado Apurado"]
        .sum()
        .reset_index()
        .rename(columns={"Resultado Apurado": "Resultado apurado"})
    )
    agrupado = agrupado[agrupado["Resultado apurado"] != 0]
    agrupado["Resultado apurado"] = agrupado["Resultado apurado"].map(lambda v: float(_q(_decimal(v))))
    return agrupado.sort_values("Resultado apurado", kind="mergesort")


def _custos_de_caixa(df_custos: pd.DataFrame) -> pd.DataFrame:
    if df_custos.empty:
        return pd.DataFrame(columns=["Data Pregão", "Valor"])
    mascara = df_custos["Descrição"].isin({ROTULO_TOTAL_DIA, ROTULO_TOTAL_GERAL})
    uteis = df_custos.loc[~mascara].copy()
    caixa = uteis[
        (uteis["Tipo"] == "Custo") | (uteis["Descrição"] == "Impostos")
    ]
    return caixa[["Data Pregão", "Valor"]]


def _chave_mes(data: str) -> str:
    parsed = datetime.strptime(str(data), "%d/%m/%Y")
    return parsed.strftime("%Y-%m")


def _decimal(valor) -> Decimal:
    if isinstance(valor, Decimal):
        return valor
    return Decimal(str(valor))


def _q(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _rotulo_mes(chave: str) -> str:
    ano, mes = chave.split("-")
    return f"{_MESES[int(mes)]}/{ano}"


def _nova_aba(wb) -> Worksheet:
    if ABA_GRAFICOS in wb.sheetnames:
        del wb[ABA_GRAFICOS]
    return wb.create_sheet(ABA_GRAFICOS)


def _escrever_tabela(
    ws: Worksheet,
    linha: int,
    cabecalhos: list[str],
    linhas: list[list],
    colunas_moeda: set[int],
) -> None:
    for coluna, nome in enumerate(cabecalhos, start=1):
        cell = ws.cell(row=linha, column=coluna, value=nome)
        cell.fill = _FILL_CABECALHO
        cell.font = _FONTE_CABECALHO
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for offset, valores in enumerate(linhas, start=1):
        for coluna, valor in enumerate(valores, start=1):
            cell = ws.cell(row=linha + offset, column=coluna, value=valor)
            cell.font = _FONTE_TEXTO
            if coluna in colunas_moeda:
                cell.number_format = FMT_MOEDA
                cell.alignment = Alignment(horizontal="right")


def _grafico_colunas(
    ws: Worksheet,
    titulo: str,
    ancora: str,
    linha_cabecalho: int,
    coluna_categoria: int,
    quantidade: int,
    coluna_valor: int | None = None,
    colunas_valor: tuple[int, int] | None = None,
    agrupado: bool = False,
) -> None:
    chart = BarChart()
    chart.type = "col"
    chart.grouping = "clustered" if agrupado else "stacked"
    chart.title = titulo
    chart.y_axis.title = "R$"
    chart.x_axis.title = None
    chart.style = 10
    chart.y_axis.numFmt = FMT_MOEDA
    chart.overlap = 0
    _preencher_dados(
        chart,
        ws,
        linha_cabecalho,
        coluna_categoria,
        quantidade,
        coluna_valor,
        colunas_valor,
    )
    chart.varyColors = False
    if not agrupado:
        chart.legend = None
    _colorir_series_por_sinal(chart, ws, linha_cabecalho, quantidade, coluna_valor, colunas_valor)
    chart.width = 18
    chart.height = 8
    ws.add_chart(chart, ancora)


def _grafico_barras(
    ws: Worksheet,
    titulo: str,
    ancora: str,
    linha_cabecalho: int,
    coluna_categoria: int,
    coluna_valor: int,
    quantidade: int,
) -> None:
    chart = BarChart()
    chart.type = "bar"
    chart.title = titulo
    chart.x_axis.title = "R$"
    chart.style = 10
    chart.x_axis.numFmt = FMT_MOEDA
    chart.legend = None
    chart.varyColors = False
    _preencher_dados(
        chart,
        ws,
        linha_cabecalho,
        coluna_categoria,
        quantidade,
        coluna_valor,
        None,
    )
    _colorir_series_por_sinal(chart, ws, linha_cabecalho, quantidade, coluna_valor, None)
    chart.width = 18
    chart.height = max(8, min(16, 4 + quantidade * 0.35))
    ws.add_chart(chart, ancora)


def _grafico_linha(
    ws: Worksheet,
    titulo: str,
    ancora: str,
    linha_cabecalho: int,
    coluna_categoria: int,
    coluna_valor: int,
    quantidade: int,
) -> None:
    chart = LineChart()
    chart.title = titulo
    chart.y_axis.title = "R$"
    chart.style = 10
    chart.y_axis.numFmt = FMT_MOEDA
    chart.legend = None
    _preencher_dados(
        chart,
        ws,
        linha_cabecalho,
        coluna_categoria,
        quantidade,
        coluna_valor,
        None,
    )
    chart.series[0].graphicalProperties.line.solidFill = _COR_LINHA
    chart.series[0].graphicalProperties.line.width = 25000
    chart.width = 18
    chart.height = 8
    ws.add_chart(chart, ancora)


def _preencher_dados(
    chart,
    ws: Worksheet,
    linha_cabecalho: int,
    coluna_categoria: int,
    quantidade: int,
    coluna_valor: int | None,
    colunas_valor: tuple[int, int] | None,
) -> None:
    if colunas_valor is not None:
        dados = Reference(
            ws,
            min_col=colunas_valor[0],
            max_col=colunas_valor[1],
            min_row=linha_cabecalho,
            max_row=linha_cabecalho + quantidade,
        )
    else:
        dados = Reference(
            ws,
            min_col=coluna_valor,
            max_col=coluna_valor,
            min_row=linha_cabecalho,
            max_row=linha_cabecalho + quantidade,
        )
    categorias = Reference(
        ws,
        min_col=coluna_categoria,
        min_row=linha_cabecalho + 1,
        max_row=linha_cabecalho + quantidade,
    )
    chart.add_data(dados, titles_from_data=True)
    chart.set_categories(categorias)
    chart.shape = 4
    if chart.legend is None:
        chart.legend = Legend()


def _colorir_series_por_sinal(
    chart,
    ws: Worksheet,
    linha_cabecalho: int,
    quantidade: int,
    coluna_valor: int | None,
    colunas_valor: tuple[int, int] | None,
) -> None:
    if colunas_valor is not None:
        colunas = range(colunas_valor[0], colunas_valor[1] + 1)
    else:
        colunas = [coluna_valor]

    for serie, coluna in zip(chart.series, colunas):
        pontos = []
        for indice in range(quantidade):
            valor = ws.cell(row=linha_cabecalho + 1 + indice, column=coluna).value or 0
            ponto = DataPoint(idx=indice)
            ponto.graphicalProperties.solidFill = (
                _COR_POSITIVO if float(valor) >= 0 else _COR_NEGATIVO
            )
            pontos.append(ponto)
        serie.data_points = pontos
        serie.graphicalProperties.solidFill = _COR_POSITIVO


def _ajustar_colunas(ws: Worksheet, quantidade: int) -> None:
    larguras = {1: 22, 2: 22, 3: 20, 4: 16, 5: 14}
    for coluna in range(1, quantidade + 1):
        ws.column_dimensions[get_column_letter(coluna)].width = larguras.get(coluna, 14)
    ws.row_dimensions[1].height = 22
    ws.freeze_panes = "A4"
    ws.sheet_view.showGridLines = False
