"""Extração de operações e metadados fiscais das notas de corretagem."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import pdfplumber

from config import LAYOUT_PADRAO
from parsing.linha_grouper import agrupar_linhas_negocios
from parsing.patterns import (
    RE_ACAO,
    RE_CODIGO_OPCAO,
    RE_TRECHO_BOVESPA,
    RE_VALOR_MONETARIO,
)

ALIQUOTA_IR_OPCOES = Decimal("0.15")
ALIQUOTA_IR_ACOES = Decimal("0.15")
ALIQUOTA_IR_DAY_TRADE = Decimal("0.20")
ALIQUOTA_IRRF = Decimal("0.00005")
ISENCAO_VENDAS_ACOES = Decimal("20000.00")
CODIGO_DARF = "6015"


@dataclass
class OperacaoFiscal:
    data: str
    mes: str
    tipo_cv: str
    ativo: str
    quantidade: int
    preco: Decimal
    valor_total: Decimal
    categoria: str
    descricao: str
    nota_numero: str = ""
    irrf_retido: Decimal = Decimal("0")
    impostos_retidos: Decimal = Decimal("0")
    custos_operacionais: Decimal = Decimal("0")
    vendas_vista_mes_nota: Decimal = Decimal("0")
    resultado: Decimal | None = None


@dataclass
class ResumoNota:
    data: str
    mes: str
    nota_numero: str
    vendas_vista: Decimal = Decimal("0")
    compras_vista: Decimal = Decimal("0")
    opcoes_compras: Decimal = Decimal("0")
    opcoes_vendas: Decimal = Decimal("0")
    impostos: Decimal = Decimal("0")
    irrf: Decimal = Decimal("0")
    taxa_operacional: Decimal = Decimal("0")
    emolumentos: Decimal = Decimal("0")
    taxa_liquidacao: Decimal = Decimal("0")
    taxa_registro: Decimal = Decimal("0")
    taxa_transf: Decimal = Decimal("0")
    taxa_termo: Decimal = Decimal("0")
    taxa_ana: Decimal = Decimal("0")
    execucao: Decimal = Decimal("0")
    taxa_custodia: Decimal = Decimal("0")
    operacoes: list[OperacaoFiscal] = field(default_factory=list)

    @property
    def custos_totais(self) -> Decimal:
        return (
            self.taxa_operacional
            + self.emolumentos
            + self.taxa_liquidacao
            + self.taxa_registro
            + self.taxa_transf
            + self.taxa_termo
            + self.taxa_ana
            + self.execucao
            + self.taxa_custodia
        )


def _br(valor: str | Decimal | None) -> Decimal:
    if valor is None:
        return Decimal("0")
    if isinstance(valor, Decimal):
        return valor
    return Decimal(str(valor).replace(".", "").replace(",", "."))


def _extrair_irrf(texto: str) -> Decimal:
    match = re.search(
        r"I\.R\.R\.F\. s/ operações, base R\$[\d.,]+\s+([\d.,]+)",
        texto,
    )
    return _br(match.group(1)) if match else Decimal("0")


def _extrair_decimal(texto: str, padrao: str) -> Decimal:
    match = re.search(padrao, texto)
    return _br(match.group(1)) if match else Decimal("0")


def _classificar(linha: str, ativo: str, preco: Decimal, eh_acao: bool) -> str:
    if "EXERC" in linha:
        return "EXERCICIO"
    if eh_acao:
        return "ACAO_VISTA"
    if ativo.endswith("E") and preco > Decimal("10"):
        return "EXERCICIO"
    return "OPCAO"


def _parse_operacao(
    linha: str,
    data: str,
    mes: str,
    meta: ResumoNota,
) -> OperacaoFiscal | None:
    trecho = RE_TRECHO_BOVESPA.search(linha)
    if trecho is None:
        return None

    trecho_bovespa = trecho.group()
    match_cv = re.search(r"\s(C|V)\s", trecho_bovespa)
    if match_cv is None:
        return None

    tipo_cv = match_cv.group(1)
    match_qtd = re.search(r"\s(\d{3,5})\s", trecho_bovespa)
    if match_qtd is None:
        return None

    quantidade = int(match_qtd.group(1))
    valores = RE_VALOR_MONETARIO.findall(trecho_bovespa)
    if not valores:
        return None

    preco = _br(valores[-2] if len(valores) >= 2 else valores[-1])

    ativo = ""
    eh_acao = False
    match_opcao = RE_CODIGO_OPCAO.search(linha)
    match_acao = RE_ACAO.search(linha)
    if match_acao:
        ativo = match_acao.group(1)
        eh_acao = True
    elif match_opcao:
        ativo = match_opcao.group(1)

    if not ativo:
        return None

    categoria = _classificar(linha, ativo, preco, eh_acao)
    tipo_label = "Compra" if tipo_cv == "C" else "Venda"
    descricao = f"{tipo_label} {categoria.replace('_', ' ').title()} {ativo} @ R$ {preco}"

    return OperacaoFiscal(
        data=data,
        mes=mes,
        tipo_cv=tipo_cv,
        ativo=ativo,
        quantidade=quantidade,
        preco=preco,
        valor_total=preco * quantidade,
        categoria=categoria,
        descricao=descricao,
        nota_numero=meta.nota_numero,
        irrf_retido=meta.irrf,
        impostos_retidos=meta.impostos,
        custos_operacionais=meta.custos_totais,
        vendas_vista_mes_nota=meta.vendas_vista,
    )


def extrair_notas(diretorio: Path) -> list[ResumoNota]:
    notas: list[ResumoNota] = []

    for caminho_pdf in sorted(diretorio.glob("*.pdf")):
        with pdfplumber.open(caminho_pdf) as pdf:
            for pagina in pdf.pages:
                area_data = pagina.within_bbox(LAYOUT_PADRAO.bbox_data_pregao, relative=False)
                texto_data = area_data.extract_text() or ""
                match_data = re.search(r"(\d{2}/\d{2}/\d{4})", texto_data)
                if match_data is None:
                    continue

                data = match_data.group(1)
                _, mes, ano = data.split("/")
                mes_ano = f"{ano}-{mes}"
                texto_pagina = pagina.extract_text() or ""

                match_nota = re.search(r"Nr\. nota Folha Data pregão\s*\n(\d+)", texto_pagina)
                nota_numero = _br(match_nota.group(1)) if match_nota else Decimal("0")

                meta = ResumoNota(
                    data=data,
                    mes=mes_ano,
                    nota_numero=nota_numero,
                    vendas_vista=_extrair_decimal(texto_pagina, r"Vendas à vista\s+([\d.,]+)"),
                    compras_vista=_extrair_decimal(texto_pagina, r"Compras à vista\s+([\d.,]+)"),
                    opcoes_compras=_extrair_decimal(texto_pagina, r"Opções - compras\s+([\d.,]+)"),
                    opcoes_vendas=_extrair_decimal(texto_pagina, r"Opções - vendas\s+([\d.,]+)"),
                    impostos=_extrair_decimal(texto_pagina, r"Impostos\s+([\d.,]+)"),
                    irrf=_extrair_irrf(texto_pagina),
                    taxa_operacional=_extrair_decimal(texto_pagina, r"Taxa Operacional\s+([\d.,]+)"),
                    emolumentos=_extrair_decimal(texto_pagina, r"Emolumentos\s+([\d.,]+)"),
                    taxa_liquidacao=_extrair_decimal(texto_pagina, r"Taxa de liquidação\s+([\d.,]+)"),
                    taxa_registro=_extrair_decimal(texto_pagina, r"Taxa de Registro\s+([\d.,]+)"),
                    taxa_transf=_extrair_decimal(
                        texto_pagina,
                        r"Taxa de Transf\. de Ativos\s+([\d.,]+)",
                    ),
                    taxa_termo=_extrair_decimal(
                        texto_pagina,
                        r"Taxa de termo/opções\s+([\d.,]+)",
                    ),
                    taxa_ana=_extrair_decimal(texto_pagina, r"Taxa A\.N\.A\.\s+([\d.,]+)"),
                    execucao=_extrair_decimal(texto_pagina, r"Execução\s+([\d.,]+)"),
                    taxa_custodia=_extrair_decimal(
                        texto_pagina,
                        r"Taxa de Custódia\s+([\d.,]+)",
                    ),
                )

                area_ops = pagina.within_bbox(LAYOUT_PADRAO.bbox_operacoes, relative=False)
                linhas = (area_ops.extract_text_simple() or "").splitlines()
                for linha in agrupar_linhas_negocios(linhas):
                    operacao = _parse_operacao(linha, data, mes_ano, meta)
                    if operacao is not None:
                        meta.operacoes.append(operacao)

                notas.append(meta)

    return notas
