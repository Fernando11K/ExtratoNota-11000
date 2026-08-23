import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

FMT_MOEDA = "R$ #,##0.00;[Red]R$ #,##0.00"
FMT_INT = "#,##0"
ROTULO_TOTAL_GERAL = "Total Geral"
SIDE_BORDA_FINA = Side(style="thin", color="C8C8C8")


def criar_borda() -> Border:
    return Border(
        left=SIDE_BORDA_FINA,
        right=SIDE_BORDA_FINA,
        top=SIDE_BORDA_FINA,
        bottom=SIDE_BORDA_FINA,
    )


def criar_zebra() -> PatternFill:
    return PatternFill("solid", fgColor="F5F7FA")


def estilizar_cabecalho(ws, quantidade_colunas: int, borda: Border) -> None:
    preenchimento = PatternFill("solid", fgColor="1F4E79")
    fonte = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
    alinhamento = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for j in range(1, quantidade_colunas + 1):
        cell = ws.cell(row=1, column=j)
        cell.fill = preenchimento
        cell.font = fonte
        cell.alignment = alinhamento
        cell.border = borda

    ws.row_dimensions[1].height = 22


def mapa_colunas(ws, quantidade_colunas: int) -> dict:
    return {ws.cell(row=1, column=j).value: j for j in range(1, quantidade_colunas + 1)}


def aplicar_formato_celula(nome: str, cell, valor) -> None:
    if nome == "Quantidade" and pd.notna(valor):
        cell.number_format = FMT_INT
        cell.alignment = Alignment(horizontal="right", vertical="center")
    elif nome in ("Valor", "Total") and pd.notna(valor):
        cell.number_format = FMT_MOEDA
        cell.alignment = Alignment(horizontal="right", vertical="center")
    elif nome == "Strike" and pd.notna(valor) and valor != "":
        cell.number_format = FMT_MOEDA
        cell.alignment = Alignment(horizontal="right", vertical="center")
    elif nome in ("Tipo Operação", "Ativo", "Data Pregão", "Tipo", "Descrição"):
        horizontal = "left" if nome == "Descrição" else "center"
        cell.alignment = Alignment(horizontal=horizontal, vertical="center")


def estilizar_linha(
    ws,
    linha: int,
    quantidade_colunas: int,
    borda: Border,
    zebra: PatternFill | None,
) -> None:
    fill_linha = zebra if linha % 2 == 0 and zebra is not None else None

    for j in range(1, quantidade_colunas + 1):
        cell = ws.cell(row=linha, column=j)
        cell.border = borda
        cell.font = Font(name="Calibri", size=11)
        cell.alignment = Alignment(vertical="center")
        if fill_linha is not None:
            cell.fill = fill_linha


def ajustar_larguras_colunas(ws, colunas: list[str], larguras: dict[str, int]) -> None:
    from openpyxl.utils import get_column_letter

    for j, nome in enumerate(colunas, start=1):
        ws.column_dimensions[get_column_letter(j)].width = larguras.get(nome, 12)


def finalizar_planilha(ws, quantidade_colunas: int, ultima_linha_dados: int) -> None:
    from openpyxl.utils import get_column_letter

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(quantidade_colunas)}{ultima_linha_dados}"
