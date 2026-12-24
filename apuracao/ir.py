"""Apuração mensal de IR e cálculo de DARF (código 6015)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from apuracao.extrator_notas import (
    ALIQUOTA_IR_ACOES,
    ALIQUOTA_IR_DAY_TRADE,
    ALIQUOTA_IR_OPCOES,
    ALIQUOTA_IRRF,
    CODIGO_DARF,
    ISENCAO_VENDAS_ACOES,
    OperacaoFiscal,
    ResumoNota,
    extrair_notas,
)

QTD = Decimal("0.01")
_ORDEM_CATEGORIA = {"OPCAO": 0, "EXERCICIO": 1, "ACAO_VISTA": 2}
_MESES_CALL = "ABCDEFGHIJKL"
_MESES_PUT = "MNOPQRSTUVWX"
_RE_SERIE_OPCAO = re.compile(r"^([A-Z]{4})([A-X])")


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
    lucro_day_trade: Decimal = Decimal("0")
    prejuizo_opcoes_acumulado: Decimal = Decimal("0")
    prejuizo_acoes_acumulado: Decimal = Decimal("0")
    prejuizo_day_trade_acumulado: Decimal = Decimal("0")
    vendas_acoes_vista: Decimal = Decimal("0")
    isento_acoes: bool = False
    custos_dedutiveis: Decimal = Decimal("0")
    base_calculo_opcoes: Decimal = Decimal("0")
    base_calculo_acoes: Decimal = Decimal("0")
    base_calculo_day_trade: Decimal = Decimal("0")
    ir_devido_opcoes: Decimal = Decimal("0")
    ir_devido_acoes: Decimal = Decimal("0")
    ir_devido_exercicios: Decimal = Decimal("0")
    ir_devido_day_trade: Decimal = Decimal("0")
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


def _terceira_sexta(ano: int, mes: int) -> date:
    primeiro = date(ano, mes, 1)
    delta = (4 - primeiro.weekday()) % 7
    return date(ano, mes, 1 + delta + 14)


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


def _chave_operacao(op: OperacaoFiscal) -> tuple:
    return (
        datetime.strptime(op.data, "%d/%m/%Y"),
        _ORDEM_CATEGORIA.get(op.categoria, 9),
    )


def _fechar_opcao(
    posicoes_opcao: dict[str, Posicao],
    serie: str,
) -> Decimal:
    pos = posicoes_opcao.get(serie)
    if pos is None or pos.quantidade == 0:
        return Decimal("0")
    if pos.quantidade > 0:
        return _processar_posicao(posicoes_opcao, serie, "V", pos.quantidade, Decimal("0"))
    return _processar_posicao(posicoes_opcao, serie, "C", -pos.quantidade, Decimal("0"))


def _operacao_sintetica(
    data: str,
    mes: str,
    tipo_cv: str,
    ativo: str,
    quantidade: int,
    categoria: str,
    descricao: str,
    resultado: Decimal,
) -> OperacaoFiscal:
    return OperacaoFiscal(
        data=data,
        mes=mes,
        tipo_cv=tipo_cv,
        ativo=ativo,
        quantidade=quantidade,
        preco=Decimal("0"),
        valor_total=Decimal("0"),
        categoria=categoria,
        descricao=descricao,
        resultado=resultado,
    )


def _consumir_pernas(
    pernas: list[list],
    quantidade: int,
) -> Decimal:
    restante = quantidade
    valor = Decimal("0")
    while restante > 0 and pernas:
        qtd_perna, preco = pernas[0]
        usado = min(restante, qtd_perna)
        valor += Decimal(usado) * preco
        qtd_perna -= usado
        restante -= usado
        if qtd_perna == 0:
            pernas.pop(0)
        else:
            pernas[0][0] = qtd_perna
    return valor


def _day_trade_do_dia(
    overnight: int,
    compras: list[tuple[int, Decimal]],
    vendas: list[tuple[int, Decimal]],
) -> tuple[Decimal, Decimal]:
    q_compra = sum(q for q, _ in compras)
    q_venda = sum(q for q, _ in vendas)
    if q_compra == 0 or q_venda == 0:
        return Decimal("0"), Decimal("0")

    if overnight >= 0:
        swing_venda = min(q_venda, overnight)
        swing_compra = 0
    else:
        swing_compra = min(q_compra, -overnight)
        swing_venda = 0

    dt_venda = q_venda - swing_venda
    dt_compra = q_compra - swing_compra
    dt_qty = min(dt_venda, dt_compra)
    if dt_qty <= 0:
        return Decimal("0"), Decimal("0")

    vendas_restantes = [[q, p] for q, p in vendas]
    compras_restantes = [[q, p] for q, p in compras]
    _consumir_pernas(vendas_restantes, swing_venda)
    _consumir_pernas(compras_restantes, swing_compra)
    valor_venda = _consumir_pernas(vendas_restantes, dt_qty)
    valor_compra = _consumir_pernas(compras_restantes, dt_qty)
    return _q(valor_venda - valor_compra), _q(valor_venda)


def _apurar_day_trade(operacoes: list[OperacaoFiscal]) -> tuple[dict[str, Decimal], dict[str, Decimal]]:
    lucro_mes: dict[str, Decimal] = {}
    vendas_mes: dict[str, Decimal] = {}
    posicoes: dict[str, int] = {}
    por_dia: dict[tuple[str, str], dict] = {}

    for op in operacoes:
        if op.categoria == "OPCAO":
            ticker = op.ativo
        elif op.categoria == "ACAO_VISTA":
            ticker = op.ativo
        elif op.categoria == "EXERCICIO":
            ticker = _acao_do_exercicio(op.ativo)
        else:
            continue

        chave = (op.data, ticker)
        bucket = por_dia.setdefault(
            chave,
            {"mes": op.mes, "compras": [], "vendas": [], "overnight": None},
        )
        if bucket["overnight"] is None:
            bucket["overnight"] = posicoes.get(ticker, 0)
        if op.tipo_cv == "C":
            bucket["compras"].append((op.quantidade, op.preco))
            posicoes[ticker] = posicoes.get(ticker, 0) + op.quantidade
        else:
            bucket["vendas"].append((op.quantidade, op.preco))
            posicoes[ticker] = posicoes.get(ticker, 0) - op.quantidade

    for (_data, _ticker), bucket in por_dia.items():
        lucro, vendas = _day_trade_do_dia(
            bucket["overnight"] or 0,
            bucket["compras"],
            bucket["vendas"],
        )
        if lucro == 0 and vendas == 0:
            continue
        mes = bucket["mes"]
        lucro_mes[mes] = lucro_mes.get(mes, Decimal("0")) + lucro
        vendas_mes[mes] = vendas_mes.get(mes, Decimal("0")) + vendas

    return lucro_mes, vendas_mes


def _garantir_mes(meses_dados: dict[str, dict], mes: str) -> dict:
    return meses_dados.setdefault(
        mes,
        {
            "custos": Decimal("0"),
            "irrf": Decimal("0"),
            "impostos": Decimal("0"),
            "vendas_vista": Decimal("0"),
            "operacoes": [],
        },
    )


def apurar(notas: list[ResumoNota], data_referencia: date | None = None) -> list[ApuracaoMensal]:
    data_referencia = data_referencia or date.today()
    operacoes = sorted(
        (op for nota in notas for op in nota.operacoes),
        key=_chave_operacao,
    )

    posicoes_opcao: dict[str, Posicao] = {}
    posicoes_acao: dict[str, Posicao] = {}
    abertura_opcao: dict[str, date] = {}
    meses_dados: dict[str, dict] = {}

    for nota in notas:
        bucket = _garantir_mes(meses_dados, nota.mes)
        bucket["custos"] += nota.custos_totais
        bucket["irrf"] += nota.irrf
        bucket["impostos"] += nota.impostos
        bucket["vendas_vista"] += nota.vendas_vista

    for op in operacoes:
        if op.categoria == "OPCAO":
            antes = posicoes_opcao.get(op.ativo, Posicao()).quantidade
            op.resultado = _processar_posicao(
                posicoes_opcao, op.ativo, op.tipo_cv, op.quantidade, op.preco,
            )
            depois = posicoes_opcao[op.ativo].quantidade
            if antes == 0 and depois != 0:
                abertura_opcao[op.ativo] = datetime.strptime(op.data, "%d/%m/%Y").date()
            elif depois == 0:
                abertura_opcao.pop(op.ativo, None)
        elif op.categoria == "ACAO_VISTA":
            op.resultado = _processar_posicao(
                posicoes_acao, op.ativo, op.tipo_cv, op.quantidade, op.preco,
            )
        elif op.categoria == "EXERCICIO":
            serie = _serie_opcao(op.ativo)
            pos_opcao = posicoes_opcao.get(serie)
            qtd_aberta = abs(pos_opcao.quantidade) if pos_opcao else 0
            tipo_baixa = "V" if pos_opcao and pos_opcao.quantidade > 0 else "C"
            resultado_opcao = _fechar_opcao(posicoes_opcao, serie)
            if qtd_aberta:
                fechamento = _operacao_sintetica(
                    op.data,
                    op.mes,
                    tipo_baixa,
                    serie,
                    qtd_aberta,
                    "OPCAO",
                    f"Baixa exercício {serie} @ R$ 0",
                    resultado_opcao,
                )
                meses_dados[op.mes]["operacoes"].append(fechamento)
            abertura_opcao.pop(serie, None)
            op.resultado = _processar_posicao(
                posicoes_acao,
                _acao_do_exercicio(op.ativo),
                op.tipo_cv,
                op.quantidade,
                op.preco,
            )

        meses_dados[op.mes]["operacoes"].append(op)

    for serie, pos in list(posicoes_opcao.items()):
        if pos.quantidade == 0:
            continue
        data_abertura = abertura_opcao.get(serie, data_referencia)
        vencimento = _data_vencimento_opcao(serie, data_abertura)
        if vencimento is None or vencimento > data_referencia:
            continue
        quantidade = abs(pos.quantidade)
        tipo_cv = "V" if pos.quantidade > 0 else "C"
        resultado = _fechar_opcao(posicoes_opcao, serie)
        mes = f"{vencimento.year}-{vencimento.month:02d}"
        baixa = _operacao_sintetica(
            vencimento.strftime("%d/%m/%Y"),
            mes,
            tipo_cv,
            serie,
            quantidade,
            "OPCAO",
            f"Vencimento pó {serie} @ R$ 0",
            resultado,
        )
        _garantir_mes(meses_dados, mes)["operacoes"].append(baixa)

    lucro_dt_mes, vendas_dt_mes = _apurar_day_trade(operacoes)

    prejuizo_opcoes = Decimal("0")
    prejuizo_acoes = Decimal("0")
    prejuizo_day_trade = Decimal("0")
    apuracoes: list[ApuracaoMensal] = []

    for mes in sorted(meses_dados):
        dados = meses_dados[mes]
        vencimento = _vencimento_darf(mes)

        lucro_opcoes = sum(
            (op.resultado for op in dados["operacoes"] if op.categoria == "OPCAO" and op.resultado),
            Decimal("0"),
        )
        lucro_acoes_bruto = sum(
            (
                op.resultado
                for op in dados["operacoes"]
                if op.categoria in {"ACAO_VISTA", "EXERCICIO"} and op.resultado
            ),
            Decimal("0"),
        )
        lucro_exercicios = sum(
            (op.resultado for op in dados["operacoes"] if op.categoria == "EXERCICIO" and op.resultado),
            Decimal("0"),
        )
        lucro_day_trade = _q(lucro_dt_mes.get(mes, Decimal("0")))
        lucro_acoes_vista = _q(lucro_acoes_bruto - lucro_day_trade)

        irrf_exercicios = _q(dados["impostos"])
        vendas_vista = _q(dados["vendas_vista"] - vendas_dt_mes.get(mes, Decimal("0")))
        if vendas_vista < 0:
            vendas_vista = Decimal("0")
        isento = vendas_vista <= ISENCAO_VENDAS_ACOES
        custos = _q(dados["custos"])

        lucro_opcoes_liq = _q(lucro_opcoes)
        lucro_acoes_liq = lucro_acoes_vista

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

        base_day_trade = Decimal("0")
        if lucro_day_trade > 0:
            base_day_trade = _q(lucro_day_trade - prejuizo_day_trade)
            if base_day_trade < 0:
                prejuizo_day_trade = _q(-base_day_trade)
                base_day_trade = Decimal("0")
            else:
                prejuizo_day_trade = Decimal("0")
        elif lucro_day_trade < 0:
            prejuizo_day_trade = _q(prejuizo_day_trade + (-lucro_day_trade))

        ir_devido_opcoes = _q(base_opcoes * ALIQUOTA_IR_OPCOES)
        ir_devido_exercicios = Decimal("0")
        ir_devido_day_trade = _q(base_day_trade * ALIQUOTA_IR_DAY_TRADE)
        irrf_dedo_duro = _q(dados["irrf"])
        irrf_total = _q(irrf_dedo_duro + irrf_exercicios)

        ir_total = _q(
            ir_devido_opcoes + ir_devido_acoes + ir_devido_exercicios + ir_devido_day_trade,
        )
        darf = _q(max(Decimal("0"), ir_total - irrf_total))

        obs = []
        if isento and vendas_vista > 0:
            obs.append(
                f"Vendas à vista R$ {vendas_vista:.2f} ≤ R$ 20.000 → isento de IR sobre ações (swing trade)",
            )
        if not isento and dados["vendas_vista"] > 0:
            obs.append(
                f"Vendas à vista R$ {_q(dados['vendas_vista']):.2f} acima de R$ 20.000 → swing trade tributável",
            )
        if lucro_exercicios:
            obs.append(f"Resultado de exercícios no strike: R$ {lucro_exercicios:.2f}")
        if irrf_exercicios > 0:
            obs.append(f"IR retido em exercícios (campo Impostos): R$ {irrf_exercicios:.2f}")
        if lucro_day_trade:
            obs.append(f"Day trade R$ {lucro_day_trade:.2f} tributado a 20%, sem isenção de R$ 20 mil")
        if prejuizo_opcoes > 0:
            obs.append(f"Prejuízo opções acumulado para meses seguintes: R$ {prejuizo_opcoes:.2f}")
        if prejuizo_acoes > 0:
            obs.append(f"Prejuízo ações acumulado para meses seguintes: R$ {prejuizo_acoes:.2f}")
        if prejuizo_day_trade > 0:
            obs.append(f"Prejuízo day trade acumulado para meses seguintes: R$ {prejuizo_day_trade:.2f}")

        apuracoes.append(
            ApuracaoMensal(
                mes=mes,
                mes_referencia=_mes_referencia(mes),
                vencimento_darf=vencimento.strftime("%d/%m/%Y"),
                atrasada=vencimento < data_referencia and darf > 0,
                lucro_opcoes=_q(lucro_opcoes),
                lucro_acoes_vista=_q(lucro_acoes_vista),
                lucro_exercicios=_q(lucro_exercicios),
                lucro_day_trade=lucro_day_trade,
                prejuizo_opcoes_acumulado=prejuizo_opcoes,
                prejuizo_acoes_acumulado=prejuizo_acoes,
                prejuizo_day_trade_acumulado=prejuizo_day_trade,
                vendas_acoes_vista=vendas_vista,
                isento_acoes=isento,
                custos_dedutiveis=custos,
                base_calculo_opcoes=_q(base_opcoes),
                base_calculo_acoes=_q(base_acoes),
                base_calculo_day_trade=_q(base_day_trade),
                ir_devido_opcoes=ir_devido_opcoes,
                ir_devido_acoes=ir_devido_acoes,
                ir_devido_exercicios=ir_devido_exercicios,
                ir_devido_day_trade=ir_devido_day_trade,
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
