import logging
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from operacao import Operacao

log = logging.getLogger(__name__)

DIRETORIO_PADRAO = Path(__file__).resolve().parent / "saida"
CSV_PADRAO = "operacoes.csv"
XLSX_PADRAO = "operacoes.xlsx"
ABA_OPERACOES = "Operações"

# Larguras aproximadas (caracteres) por coluna
_LARGURAS_COLUNA = {
    "Data Pregão": 18,
    "Tipo Operação": 18,
    "Ativo": 12,
    "Quantidade": 15,
    "Valor": 16,
    "Total": 16,
    "Strike": 14,
}

_FMT_MOEDA = 'R$ #,##0.00;[Red]R$ #,##0.00'
_FMT_INT = '#,##0'
_ROTULO_TOTAL_GERAL = "Total Geral"
_SIDE_BORDA_FINA = Side(style="thin", color="C8C8C8")


def _preencher_linha_total_geral(ws, mapa_col: dict, ultima_linha_dados: int) -> int:
    """Escreve 'Total Geral' em A e fórmula SUM na coluna Total (sem estilo)."""
    linha_rodape = ultima_linha_dados + 1
    ws.cell(row=linha_rodape, column=1, value=_ROTULO_TOTAL_GERAL)

    if "Total" in mapa_col:
        indice_coluna_total = mapa_col["Total"]
        letra = get_column_letter(indice_coluna_total)
        celula = ws.cell(row=linha_rodape, column=indice_coluna_total)

        if ultima_linha_dados >= 2:
            celula.value = f"=SUM({letra}2:{letra}{ultima_linha_dados})"
        else:
            celula.value = 0
    return linha_rodape


def _operacoes_para_dataframe(operacoes: list[Operacao]) -> pd.DataFrame:
    dados = []
    for operacao in operacoes:
        dados.append(
            {
                "Data Pregão": operacao.data,
                "Tipo Operação": operacao.tipo,
                "Ativo": operacao.ativo,
                "Strike": operacao.strike,
                "Quantidade": operacao.quantidade,
                "Valor": operacao.valor,
                "Total": operacao.total
                if operacao.strike is not None
                else None,
            }
        )
    return pd.DataFrame(dados)


def _aplicar_estilo_worksheet(ws, colunas: list[str]) -> None:
    """Estiliza a aba já preenchida pelo pandas (mesmo ciclo de gravação, sem reabrir o arquivo)."""
    borda = Border(
        left=_SIDE_BORDA_FINA,
        right=_SIDE_BORDA_FINA,
        top=_SIDE_BORDA_FINA,
        bottom=_SIDE_BORDA_FINA,
    )
    preenchimento_cabecalho = PatternFill("solid", fgColor="1F4E79")
    fonte_cabecalho = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
    alinhamento_cabecalho = Alignment(horizontal="center", vertical="center", wrap_text=True)
    zebra = PatternFill("solid", fgColor="F5F7FA")

    quantidade_colunas = len(colunas)
    for j in range(1, quantidade_colunas + 1):
        cell = ws.cell(row=1, column=j)
        cell.fill = preenchimento_cabecalho
        cell.font = fonte_cabecalho
        cell.alignment = alinhamento_cabecalho
        cell.border = borda

    mapa_col = {ws.cell(row=1, column=j).value: j for j in range(1, quantidade_colunas + 1)}
    ultima_linha_dados = ws.max_row

    for i in range(2, ultima_linha_dados + 1):
        fill_linha = zebra if i % 2 == 0 else None
        for j in range(1, quantidade_colunas + 1):
            cell = ws.cell(row=i, column=j)
            cell.border = borda
            cell.font = Font(name="Calibri", size=11)
            cell.alignment = Alignment(vertical="center")
            if fill_linha is not None:
                cell.fill = fill_linha

    for i in range(2, ultima_linha_dados + 1):
        for nome, j in mapa_col.items():
            cell = ws.cell(row=i, column=j)
            v = cell.value
            if nome == "Quantidade" and pd.notna(v):
                cell.number_format = _FMT_INT
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif nome in ("Valor", "Total") and pd.notna(v):
                cell.number_format = _FMT_MOEDA
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif nome == "Strike" and pd.notna(v) and v != "":
                cell.number_format = _FMT_MOEDA
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif nome == "Tipo Operação":
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif nome == "Ativo":
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif nome == "Data Pregão":
                cell.alignment = Alignment(horizontal="center", vertical="center")

    linha_rodape = _preencher_linha_total_geral(ws, mapa_col, ultima_linha_dados)

    i = linha_rodape
    fill_linha = zebra if i % 2 == 0 else None
    for j in range(1, quantidade_colunas + 1):
        cell = ws.cell(row=i, column=j)
        cell.border = borda
        cell.font = Font(name="Calibri", size=11)
        cell.alignment = Alignment(vertical="center")
        if fill_linha is not None:
            cell.fill = fill_linha

    for nome, j in mapa_col.items():
        cell = ws.cell(row=i, column=j)
        v = cell.value
        if nome == "Quantidade" and pd.notna(v):
            cell.number_format = _FMT_INT
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif nome in ("Valor", "Total") and pd.notna(v):
            cell.number_format = _FMT_MOEDA
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif nome == "Strike" and pd.notna(v) and v != "":
            cell.number_format = _FMT_MOEDA
            cell.alignment = Alignment(horizontal="right", vertical="center")
        elif nome == "Tipo Operação":
            cell.alignment = Alignment(horizontal="center", vertical="center")
        elif nome == "Ativo":
            cell.alignment = Alignment(horizontal="center", vertical="center")
        elif nome == "Data Pregão":
            cell.alignment = Alignment(horizontal="center", vertical="center")

    cel_rotulo_total = ws.cell(row=linha_rodape, column=1)
    if cel_rotulo_total.value == _ROTULO_TOTAL_GERAL:
        cel_rotulo_total.font = Font(name="Calibri", size=11, bold=True)
        cel_rotulo_total.alignment = Alignment(horizontal="left", vertical="center")

    ws.row_dimensions[1].height = 22

    for j, nome in enumerate(colunas, start=1):
        letra = get_column_letter(j)
        largura = _LARGURAS_COLUNA.get(nome, 12)
        ws.column_dimensions[letra].width = largura

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(quantidade_colunas)}{ultima_linha_dados}"


def _exportar_planilha_csv(
    df: pd.DataFrame, diretorio: str | Path, nome_arquivo: str = CSV_PADRAO
) -> Path:
    diretorio = Path(diretorio)
    caminho = diretorio / nome_arquivo
    df.to_csv(caminho, index=False, sep=";")
    return caminho


def _exportar_planilha_xlsx(
    df: pd.DataFrame, diretorio: str | Path, nome_arquivo: str = XLSX_PADRAO
) -> Path:
    diretorio = Path(diretorio)
    caminho = diretorio / nome_arquivo
    colunas = list(df.columns)
    with pd.ExcelWriter(caminho, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=ABA_OPERACOES)
        ws = writer.sheets[ABA_OPERACOES]
        _aplicar_estilo_worksheet(ws, colunas)
    return caminho


def exportar_planilhas(
    operacoes: list[Operacao],
    diretorio: str | Path = DIRETORIO_PADRAO,
    nome_csv: str = CSV_PADRAO,
    nome_xlsx: str = XLSX_PADRAO,
) -> pd.DataFrame:
    diretorio = Path(diretorio)
    diretorio.mkdir(parents=True, exist_ok=True)
    df = _operacoes_para_dataframe(operacoes)
    log.info("   · planilha: %s linhas → %s", len(df), diretorio.resolve())

    caminho_csv = _exportar_planilha_csv(df, diretorio, nome_csv)
    log.info("   · CSV: %s", caminho_csv.resolve())
    caminho_xlsx = _exportar_planilha_xlsx(df, diretorio, nome_xlsx)
    log.info("   · XLSX: %s", caminho_xlsx.resolve())
    return df
