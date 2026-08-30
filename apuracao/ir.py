"""Apuração mensal de IR e cálculo de DARF (código 6015)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from apuracao.extrator_notas import (
    ALIQUOTA_IR_ACOES,
    ALIQUOTA_IR_OPCOES,
    ALIQUOTA_IRRF,
    CODIGO_DARF,
    ISENCAO_VENDAS_ACOES,
    OperacaoFiscal,
    ResumoNota,
    extrair_notas,
)

QTD = Decimal("0.01")


@dataclass
class Posicao:
    quantidade: int = 0
    custo_medio: Decimal = Decimal("0")


@dataclass
class ApuracaoMensal:
    mes: str
    mes_referencia: str
    vencimento_darf: str
    atrasada: bool
    lucro_opcoes: Decimal = Decimal("0")
    lucro_acoes_vista: Decimal = Decimal("0")
    lucro_exercicios: Decimal = Decimal("0")
    prejuizo_opcoes_acumulado: Decimal = Decimal("0")
    prejuizo_acoes_acumulado: Decimal = Decimal("0")
    vendas_acoes_vista: Decimal = Decimal("0")
    isento_acoes: bool = False
    custos_dedutiveis: Decimal = Decimal("0")
    base_calculo_opcoes: Decimal = Decimal("0")
    base_calculo_acoes: Decimal = Decimal("0")
    ir_devido_opcoes: Decimal = Decimal("0")
    ir_devido_acoes: Decimal = Decimal("0")
    ir_devido_exercicios: Decimal = Decimal("0")
    irrf_dedo_duro: Decimal = Decimal("0")
    irrf_exercicios: Decimal = Decimal("0")
    irrf_total: Decimal = Decimal("0")
    darf_a_pagar: Decimal = Decimal("0")
    operacoes: list[OperacaoFiscal] = field(default_factory=list)
    observacoes: list[str] = field(default_factory=list)


def _q(valor: Decimal) -> Decimal:
    return valor.quantize(QTD, rounding=ROUND_HALF_UP)


def _parse_mes(mes: str) -> tuple[int, int]:
    ano, mes_num = mes.split("-")
    return int(ano), int(mes_num)


def _vencimento_darf(mes: str) -> date:
    ano, mes_num = _parse_mes(mes)
    if mes_num == 12:
        return date(ano + 1, 1, 31)
    proximo = mes_num + 1
    proximo_ano = ano
    if proximo == 2:
        ultimo = 29 if proximo_ano % 4 == 0 and (proximo_ano % 100 != 0 or proximo_ano % 400 == 0) else 28
    elif proximo in {4, 6, 9, 11}:
        ultimo = 30
    else:
        ultimo = 31
    return date(proximo_ano, proximo, ultimo)


def _mes_referencia(mes: str) -> str:
    ano, mes_num = _parse_mes(mes)
    nomes = {
        1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
        5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
        9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro",
    }
    return f"{nomes[mes_num]}/{ano}"


def _processar_posicao(
    posicoes: dict[str, Posicao],
    ticker: str,
    tipo_cv: str,
    quantidade: int,
    preco: Decimal,
) -> Decimal:
    pos = posicoes.setdefault(ticker, Posicao())
    resultado = Decimal("0")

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
            resultado += Decimal(qtd_fechar) * (pos.custo_medio - preco)
            pos.quantidade += qtd_fechar
            restante = quantidade - qtd_fechar
            if restante > 0:
                pos.custo_medio = preco
                pos.quantidade = restante
    else:
        if pos.quantidade <= 0:
            nova_qtd_abs = abs(pos.quantidade) + quantidade
            pos.custo_medio = (
                (Decimal(abs(pos.quantidade)) * pos.custo_medio + Decimal(quantidade) * preco)
                / Decimal(nova_qtd_abs)
            )
            pos.quantidade -= quantidade
        else:
            qtd_fechar = min(quantidade, pos.quantidade)
            resultado += Decimal(qtd_fechar) * (preco - pos.custo_medio)
            pos.quantidade -= qtd_fechar
            restante = quantidade - qtd_fechar
            if restante > 0:
                pos.custo_medio = preco
                pos.quantidade = -restante

    return _q(resultado)


def apurar(notas: list[ResumoNota], data_referencia: date | None = None) -> list[ApuracaoMensal]:
    data_referencia = data_referencia or date.today()
    operacoes = sorted(
        (op for nota in notas for op in nota.operacoes),
        key=lambda op: datetime.strptime(op.data, "%d/%m/%Y"),
    )

    posicoes_opcao: dict[str, Posicao] = {}
    posicoes_acao: dict[str, Posicao] = {}
    meses_dados: dict[str, dict] = {}

    for nota in notas:
        bucket = meses_dados.setdefault(
            nota.mes,
            {
                "custos": Decimal("0"),
                "irrf": Decimal("0"),
                "impostos": Decimal("0"),
                "vendas_vista": Decimal("0"),
                "operacoes": [],
            },
        )
        bucket["custos"] += nota.custos_totais
        bucket["irrf"] += nota.irrf
        bucket["impostos"] += nota.impostos
        bucket["vendas_vista"] += sum(
            (op.valor_total for op in nota.operacoes if op.categoria == "ACAO_VISTA" and op.tipo_cv == "V"),
            Decimal("0"),
        )

    for op in operacoes:
        if op.categoria == "OPCAO":
            op.resultado = _processar_posicao(
                posicoes_opcao, op.ativo, op.tipo_cv, op.quantidade, op.preco,
            )
        elif op.categoria == "ACAO_VISTA":
            op.resultado = _processar_posicao(
                posicoes_acao, op.ativo, op.tipo_cv, op.quantidade, op.preco,
            )
        elif op.categoria == "EXERCICIO":
            if op.tipo_cv == "V":
                _processar_posicao(
                    posicoes_acao, "PETROBRAS", op.tipo_cv, op.quantidade, op.preco,
                )
            else:
                _processar_posicao(
                    posicoes_acao, "PETROBRAS", op.tipo_cv, op.quantidade, op.preco,
                )
            op.resultado = Decimal("0")

        meses_dados[op.mes]["operacoes"].append(op)

    prejuizo_opcoes = Decimal("0")
    prejuizo_acoes = Decimal("0")
    apuracoes: list[ApuracaoMensal] = []

    for mes in sorted(meses_dados):
        dados = meses_dados[mes]
        vencimento = _vencimento_darf(mes)

        lucro_opcoes = sum(
            (op.resultado for op in dados["operacoes"] if op.categoria == "OPCAO" and op.resultado),
            Decimal("0"),
        )
        lucro_acoes_vista = sum(
            (op.resultado for op in dados["operacoes"] if op.categoria == "ACAO_VISTA" and op.resultado),
            Decimal("0"),
        )

        irrf_exercicios = _q(dados["impostos"])
        lucro_exercicios = _q(irrf_exercicios / ALIQUOTA_IR_ACOES) if irrf_exercicios > 0 else Decimal("0")

        vendas_vista = _q(dados["vendas_vista"])
        isento = vendas_vista <= ISENCAO_VENDAS_ACOES
        custos = _q(dados["custos"])

        lucro_opcoes_liq = _q(lucro_opcoes)
        lucro_acoes_liq = _q(lucro_acoes_vista)

        base_opcoes = Decimal("0")
        base_acoes = Decimal("0")
        ir_devido_acoes = Decimal("0")

        if isento:
            lucro_total_liq = _q(lucro_opcoes_liq - custos)
            base_opcoes = _q(lucro_total_liq - prejuizo_opcoes)
            if base_opcoes < 0:
                prejuizo_opcoes = _q(-base_opcoes)
                base_opcoes = Decimal("0")
            else:
                prejuizo_opcoes = Decimal("0")
            if lucro_acoes_liq < 0:
                prejuizo_acoes = _q(prejuizo_acoes + (-lucro_acoes_liq))
        else:
            lucro_total_liq = _q(lucro_opcoes_liq + lucro_acoes_liq - custos)
            if lucro_total_liq > 0:
                if lucro_opcoes_liq > 0 and lucro_acoes_liq > 0:
                    prop_opc = lucro_opcoes_liq / (lucro_opcoes_liq + lucro_acoes_liq)
                    base_opcoes = _q(lucro_total_liq * prop_opc)
                    base_acoes = _q(lucro_total_liq * (Decimal("1") - prop_opc))
                elif lucro_opcoes_liq > 0:
                    base_opcoes = lucro_total_liq
                elif lucro_acoes_liq > 0:
                    base_acoes = lucro_total_liq
            elif lucro_total_liq < 0:
                if lucro_opcoes_liq < 0:
                    prejuizo_opcoes = _q(prejuizo_opcoes + (-lucro_opcoes_liq))
                if lucro_acoes_liq < 0:
                    prejuizo_acoes = _q(prejuizo_acoes + (-lucro_acoes_liq))

            base_opcoes = _q(base_opcoes - prejuizo_opcoes)
            if base_opcoes < 0:
                prejuizo_opcoes = _q(-base_opcoes)
                base_opcoes = Decimal("0")
            else:
                prejuizo_opcoes = Decimal("0")

            if base_acoes > 0:
                base_acoes = _q(base_acoes - prejuizo_acoes)
                if base_acoes < 0:
                    prejuizo_acoes = _q(-base_acoes)
                    base_acoes = Decimal("0")
                else:
                    prejuizo_acoes = Decimal("0")
                ir_devido_acoes = _q(base_acoes * ALIQUOTA_IR_ACOES)
            elif lucro_acoes_liq < 0:
                prejuizo_acoes = _q(prejuizo_acoes + (-lucro_acoes_liq))

        ir_devido_opcoes = _q(base_opcoes * ALIQUOTA_IR_OPCOES)
        ir_devido_exercicios = _q(lucro_exercicios * ALIQUOTA_IR_ACOES)
        irrf_dedo_duro = _q(dados["irrf"])
        irrf_total = _q(irrf_dedo_duro + irrf_exercicios)

        ir_total = _q(ir_devido_opcoes + ir_devido_acoes + ir_devido_exercicios)
        darf = _q(max(Decimal("0"), ir_total - irrf_total))

        obs = []
        if isento and vendas_vista > 0:
            obs.append(
                f"Vendas à vista R$ {vendas_vista:.2f} ≤ R$ 20.000 → isento de IR sobre ações (swing trade)",
            )
        if irrf_exercicios > 0:
            obs.append(
                f"IR retido em exercícios (campo Impostos): R$ {irrf_exercicios:.2f} "
                f"≈ 15% sobre ganho estimado de R$ {lucro_exercicios:.2f}",
            )
        if prejuizo_opcoes > 0:
            obs.append(f"Prejuízo opções acumulado para meses seguintes: R$ {prejuizo_opcoes:.2f}")
        if prejuizo_acoes > 0:
            obs.append(f"Prejuízo ações acumulado para meses seguintes: R$ {prejuizo_acoes:.2f}")

        apuracoes.append(
            ApuracaoMensal(
                mes=mes,
                mes_referencia=_mes_referencia(mes),
                vencimento_darf=vencimento.strftime("%d/%m/%Y"),
                atrasada=vencimento < data_referencia and darf > 0,
                lucro_opcoes=_q(lucro_opcoes),
                lucro_acoes_vista=_q(lucro_acoes_vista),
                lucro_exercicios=lucro_exercicios,
                prejuizo_opcoes_acumulado=prejuizo_opcoes,
                prejuizo_acoes_acumulado=prejuizo_acoes,
                vendas_acoes_vista=vendas_vista,
                isento_acoes=isento,
                custos_dedutiveis=custos,
                base_calculo_opcoes=_q(base_opcoes),
                base_calculo_acoes=_q(base_acoes),
                ir_devido_opcoes=ir_devido_opcoes,
                ir_devido_acoes=ir_devido_acoes,
                ir_devido_exercicios=ir_devido_exercicios,
                irrf_dedo_duro=irrf_dedo_duro,
                irrf_exercicios=irrf_exercicios,
                irrf_total=irrf_total,
                darf_a_pagar=darf,
                operacoes=dados["operacoes"],
                observacoes=obs,
            ),
        )

    return apuracoes


def apurar_de_pdfs(diretorio: Path, data_referencia: date | None = None) -> list[ApuracaoMensal]:
    return apurar(extrair_notas(diretorio), data_referencia=data_referencia)
