"""Exportação da apuração de DARF para planilha."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill

from apuracao.extrator_notas import CODIGO_DARF
from apuracao.ir import ApuracaoMensal
from export.sheet_graficos import adicionar_graficos_darf


def _fmt(valor: Decimal | float) -> float:
    return float(valor)


def exportar_darf(apuracoes: list[ApuracaoMensal], diretorio: Path) -> Path:
    diretorio.mkdir(parents=True, exist_ok=True)
    caminho = diretorio / "darf_apuracao.xlsx"

    linhas_mensal = []
    linhas_ops = []
    linhas_detalhe = []

    for ap in apuracoes:
        status = "ATRASADA" if ap.atrasada else ("A VENCER" if ap.darf_a_pagar > 0 else "SEM DARF")
        linhas_mensal.append(
            {
                "Mês Referência": ap.mes_referencia,
                "Vencimento DARF": ap.vencimento_darf,
                "Status": status,
                "Código DARF": CODIGO_DARF,
                "Lucro Opções (prêmios)": _fmt(ap.lucro_opcoes),
                "Lucro Ações Vista": _fmt(ap.lucro_acoes_vista),
                "Resultado Exercícios": _fmt(ap.lucro_exercicios),
                "Lucro Day Trade": _fmt(ap.lucro_day_trade),
                "Vendas Ações Vista": _fmt(ap.vendas_acoes_vista),
                "Isento Ações (≤ R$ 20 mil)": "Sim" if ap.isento_acoes else "Não",
                "Custos Dedutíveis": _fmt(ap.custos_dedutiveis),
                "Base IR Opções": _fmt(ap.base_calculo_opcoes),
                "Base IR Ações": _fmt(ap.base_calculo_acoes),
                "Base IR Day Trade": _fmt(ap.base_calculo_day_trade),
                "IR Devido Opções (15%)": _fmt(ap.ir_devido_opcoes),
                "IR Devido Ações (15%)": _fmt(ap.ir_devido_acoes),
                "IR Devido Day Trade (20%)": _fmt(ap.ir_devido_day_trade),
                "IRRF Dedo-duro (0,005%)": _fmt(ap.irrf_dedo_duro),
                "IRRF Exercícios (Impostos)": _fmt(ap.irrf_exercicios),
                "IRRF Total Retido": _fmt(ap.irrf_total),
                "DARF a Pagar": _fmt(ap.darf_a_pagar),
                "Observações": " | ".join(ap.observacoes),
            },
        )

        for op in ap.operacoes:
            linhas_ops.append(
                {
                    "Mês": ap.mes_referencia,
                    "Data": op.data,
                    "Categoria": op.categoria,
                    "Operação": op.descricao,
                    "Ativo": op.ativo,
                    "C/V": op.tipo_cv,
                    "Quantidade": op.quantidade,
                    "Preço": _fmt(op.preco),
                    "Valor Total": _fmt(op.valor_total),
                    "Resultado Apurado": _fmt(op.resultado or 0),
                    "Nota": str(int(op.nota_numero)) if op.nota_numero else "",
                },
            )

            linhas_detalhe.append(
                {
                    "Mês": ap.mes_referencia,
                    "Data": op.data,
                    "Tipo": op.categoria,
                    "Detalhe": op.descricao,
                    "Resultado R$": _fmt(op.resultado or 0),
                    "Regra": _regra(op.categoria, ap.isento_acoes),
                },
            )

    df_mensal = pd.DataFrame(linhas_mensal)
    df_ops = pd.DataFrame(linhas_ops)
    df_detalhe = pd.DataFrame(linhas_detalhe)

    total_atrasado = sum(ap.darf_a_pagar for ap in apuracoes if ap.atrasada)

    with pd.ExcelWriter(caminho, engine="openpyxl") as writer:
        df_mensal.to_excel(writer, index=False, sheet_name="DARF Mensal")
        df_ops.to_excel(writer, index=False, sheet_name="Operações")
        df_detalhe.to_excel(writer, index=False, sheet_name="Detalhamento IR")

        resumo = pd.DataFrame(
            [
                {"Item": "Total DARF atrasada", "Valor": _fmt(total_atrasado)},
                {"Item": "Total DARF geral", "Valor": _fmt(sum(ap.darf_a_pagar for ap in apuracoes))},
                {"Item": "Código receita", "Valor": CODIGO_DARF},
                {"Item": "Alíquota opções/ações", "Valor": "15%"},
                {"Item": "Alíquota day trade", "Valor": "20%"},
                {"Item": "Isenção ações swing", "Valor": "Vendas ≤ R$ 20.000/mês"},
                {"Item": "Isenção opções", "Valor": "Não há — todo lucro tributa"},
                {"Item": "Isenção day trade", "Valor": "Não há — todo lucro tributa"},
            ],
        )
        resumo.to_excel(writer, index=False, sheet_name="Resumo")

        for nome in writer.sheets:
            _estilizar(writer.sheets[nome])

        adicionar_graficos_darf(writer.book, df_mensal, df_ops)

    return caminho


def _regra(categoria: str, isento_acoes: bool) -> str:
    if categoria == "OPCAO":
        return "15% sobre lucro líquido de prêmios; sem isenção de R$ 20 mil"
    if categoria == "ACAO_VISTA":
        if isento_acoes:
            return "Isento: vendas à vista do mês ≤ R$ 20.000 (swing trade)"
        return "15% sobre lucro líquido; deduz IRRF 0,005% das vendas"
    if categoria == "EXERCICIO":
        return "Resultado da ação no strike; IR retido na nota (campo Impostos)"
    return "15% sobre lucro líquido; deduz IRRF 0,005% das vendas"


def _estilizar(ws) -> None:
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    atrasada_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    if ws.title == "DARF Mensal" and ws.max_row > 1:
        headers = [c.value for c in ws[1]]
        try:
            col_status = headers.index("Status") + 1
            col_darf = headers.index("DARF a Pagar") + 1
            for row in range(2, ws.max_row + 1):
                if ws.cell(row, col_status).value == "ATRASADA":
                    for col in range(1, ws.max_column + 1):
                        ws.cell(row, col).fill = atrasada_fill
                ws.cell(row, col_darf).number_format = "#,##0.00"
        except ValueError:
            pass

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 2, 45)
