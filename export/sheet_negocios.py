from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from export.mapper import ROTULO_TOTAL_DIA
from export.styles import (
    ROTULO_TOTAL_GERAL,
    aplicar_formato_celula,
    criar_borda,
    criar_zebra,
    estilizar_cabecalho,
    estilizar_linha,
    finalizar_planilha,
    mapa_colunas,
    ajustar_larguras_colunas,
)


def preencher_total_geral(
    ws,
    mapa_col: dict,
    ultima_linha_dados: int,
    coluna_total: str = "Total",
) -> int:
    linha_rodape = ultima_linha_dados + 1
    ws.cell(row=linha_rodape, column=1, value=ROTULO_TOTAL_GERAL)

    if coluna_total not in mapa_col:
        return linha_rodape

    indice_coluna_total = mapa_col[coluna_total]
    letra = get_column_letter(indice_coluna_total)
    celula = ws.cell(row=linha_rodape, column=indice_coluna_total)

    if ultima_linha_dados >= 2:
        celula.value = f"=SUM({letra}2:{letra}{ultima_linha_dados})"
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
        estilizar_linha(ws, i, quantidade_colunas, borda, zebra)
        for nome, j in mapa_col.items():
            aplicar_formato_celula(nome, ws.cell(row=i, column=j), ws.cell(row=i, column=j).value)

    linha_rodape = preencher_total_geral(ws, mapa_col, ultima_linha_dados, coluna_total="Total")
    estilizar_linha(ws, linha_rodape, quantidade_colunas, borda, zebra)

    for nome, j in mapa_col.items():
        aplicar_formato_celula(nome, ws.cell(row=linha_rodape, column=j), ws.cell(row=linha_rodape, column=j).value)

    cel_rotulo = ws.cell(row=linha_rodape, column=1)
    if cel_rotulo.value == ROTULO_TOTAL_GERAL:
        cel_rotulo.font = Font(name="Calibri", size=11, bold=True)
        cel_rotulo.alignment = Alignment(horizontal="left", vertical="center")

    ajustar_larguras_colunas(ws, colunas, larguras)
    finalizar_planilha(ws, quantidade_colunas, ultima_linha_dados)
