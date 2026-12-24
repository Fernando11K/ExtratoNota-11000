from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from export.mapper import ROTULO_TOTAL_DIA
from export.styles import (
    FMT_MOEDA,
    ROTULO_TOTAL_GERAL,
    aplicar_formato_celula,
    ajustar_larguras_colunas,
    criar_borda,
    criar_zebra,
    estilizar_cabecalho,
    estilizar_linha,
    finalizar_planilha,
    mapa_colunas,
)


def mesclar_coluna_data(ws, coluna: int, linha_inicio: int, linha_fim: int) -> None:
    if linha_fim <= linha_inicio:
        return

    letra = get_column_letter(coluna)
    grupo_inicio = linha_inicio

    for linha in range(linha_inicio + 1, linha_fim + 2):
        if linha <= linha_fim:
            data_atual = ws.cell(row=linha, column=coluna).value
            data_grupo = ws.cell(row=grupo_inicio, column=coluna).value
            if data_atual == data_grupo:
                continue

        grupo_fim = linha - 1
        if grupo_fim > grupo_inicio:
            for r in range(grupo_inicio + 1, grupo_fim + 1):
                ws.cell(row=r, column=coluna).value = None
            ws.merge_cells(f"{letra}{grupo_inicio}:{letra}{grupo_fim}")
            celula = ws.cell(row=grupo_inicio, column=coluna)
            celula.alignment = Alignment(horizontal="center", vertical="center")

        grupo_inicio = linha


def aplicar_formulas_totais_dia(ws, mapa_col: dict, ultima_linha_dados: int) -> None:
    if "Descrição" not in mapa_col or "Valor" not in mapa_col:
        return

    coluna_descricao = mapa_col["Descrição"]
    coluna_valor = mapa_col["Valor"]
    letra_valor = get_column_letter(coluna_valor)

    for linha in range(2, ultima_linha_dados + 1):
        if ws.cell(row=linha, column=coluna_descricao).value != ROTULO_TOTAL_DIA:
            continue

        linha_fim = linha - 1
        linha_inicio = linha_fim
        while (
            linha_inicio > 2
            and ws.cell(row=linha_inicio - 1, column=coluna_descricao).value
            != ROTULO_TOTAL_DIA
        ):
            linha_inicio -= 1

        ws.cell(row=linha, column=coluna_valor).value = (
            f'=SUMIF({get_column_letter(mapa_col["Tipo"])}{linha_inicio}:{get_column_letter(mapa_col["Tipo"])}{linha_fim},"Custo",{letra_valor}{linha_inicio}:{letra_valor}{linha_fim})'
            if "Tipo" in mapa_col
            else f"=SUM({letra_valor}{linha_inicio}:{letra_valor}{linha_fim})"
        )


def estilizar_linha_total_dia(
    ws,
    linha: int,
    mapa_col: dict,
    borda,
    quantidade_colunas: int,
) -> None:
    fonte_negrito = Font(name="Calibri", size=11, bold=True)

    for j in range(1, quantidade_colunas + 1):
        cell = ws.cell(row=linha, column=j)
        cell.border = borda
        cell.font = fonte_negrito
        cell.alignment = Alignment(vertical="center")

    if "Descrição" in mapa_col:
        cell = ws.cell(row=linha, column=mapa_col["Descrição"])
        cell.alignment = Alignment(horizontal="left", vertical="center")

    if "Valor" in mapa_col:
        cell = ws.cell(row=linha, column=mapa_col["Valor"])
        cell.number_format = FMT_MOEDA
        cell.alignment = Alignment(horizontal="right", vertical="center")


def preencher_total_geral(
    ws,
    mapa_col: dict,
    ultima_linha_dados: int,
) -> int:
    linha_rodape = ultima_linha_dados + 1
    ws.cell(row=linha_rodape, column=1, value=ROTULO_TOTAL_GERAL)

    if "Valor" not in mapa_col:
        return linha_rodape

    coluna_valor = mapa_col["Valor"]
    letra_valor = get_column_letter(coluna_valor)
    celula = ws.cell(row=linha_rodape, column=coluna_valor)

    if ultima_linha_dados >= 2 and "Descrição" in mapa_col:
        coluna_descricao = get_column_letter(mapa_col["Descrição"])
        coluna_tipo = mapa_col.get("Tipo")
        if coluna_tipo:
            letra_tipo = get_column_letter(coluna_tipo)
            celula.value = (
                f'=SUMIF({letra_tipo}2:{letra_tipo}{ultima_linha_dados},"Custo",'
                f"{letra_valor}2:{letra_valor}{ultima_linha_dados})"
            )
        else:
            celula.value = (
                f'=SUMIF({coluna_descricao}2:{coluna_descricao}{ultima_linha_dados},'
                f'"<>{ROTULO_TOTAL_DIA}",'
                f"{letra_valor}2:{letra_valor}{ultima_linha_dados})"
            )
    elif ultima_linha_dados >= 2:
        celula.value = f"=SUM({letra_valor}2:{letra_valor}{ultima_linha_dados})"
    else:
        celula.value = 0

    return linha_rodape


def estilizar_aba(ws, colunas: list[str], larguras: dict[str, int]) -> None:
    borda = criar_borda()
    zebra = criar_zebra()
    quantidade_colunas = len(colunas)

    estilizar_cabecalho(ws, quantidade_colunas, borda)
    mapa_col = mapa_colunas(ws, quantidade_colunas)
    ultima_linha_dados = ws.max_row

    for i in range(2, ultima_linha_dados + 1):
        descricao = (
            ws.cell(row=i, column=mapa_col["Descrição"]).value
            if "Descrição" in mapa_col
            else None
        )
        if descricao == ROTULO_TOTAL_DIA:
            estilizar_linha_total_dia(ws, i, mapa_col, borda, quantidade_colunas)
            continue

        estilizar_linha(ws, i, quantidade_colunas, borda, zebra)
        for nome, j in mapa_col.items():
            aplicar_formato_celula(nome, ws.cell(row=i, column=j), ws.cell(row=i, column=j).value)

    if "Data Pregão" in mapa_col:
        mesclar_coluna_data(ws, mapa_col["Data Pregão"], 2, ultima_linha_dados)

    aplicar_formulas_totais_dia(ws, mapa_col, ultima_linha_dados)

    linha_rodape = preencher_total_geral(ws, mapa_col, ultima_linha_dados)
    estilizar_linha(ws, linha_rodape, quantidade_colunas, borda, zebra)

    for nome, j in mapa_col.items():
        aplicar_formato_celula(
            nome,
            ws.cell(row=linha_rodape, column=j),
            ws.cell(row=linha_rodape, column=j).value,
        )

    cel_rotulo = ws.cell(row=linha_rodape, column=1)
    if cel_rotulo.value == ROTULO_TOTAL_GERAL:
        cel_rotulo.font = Font(name="Calibri", size=11, bold=True)
        cel_rotulo.alignment = Alignment(horizontal="left", vertical="center")

    ajustar_larguras_colunas(ws, colunas, larguras)
    finalizar_planilha(ws, quantidade_colunas, ultima_linha_dados)
