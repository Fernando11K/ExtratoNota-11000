import logging
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

import pdfplumber
import re

from pdfplumber.page import Page

from operacao import Operacao
from planilha import exportar_planilhas

log = logging.getLogger(__name__)

RAIZ_PROJETO = Path(__file__).resolve().parent
DIRETORIO_ENTRADA = RAIZ_PROJETO / "entrada"
DIRETORIO_DEBUG_PDF = RAIZ_PROJETO / "debug_pdf"

#(x0, y0, x1, y1)
BBOX_DATA_PREGAO = (500, 30, 596, 80)
BBOX_OPERACOES = (30, 245, 596, 400)

RESOLUCAO_DEBUG_IMAGEM = 200

RE_DATA_PREGAO = re.compile(r"\d{2}/\d{2}/\d{4}")
RE_TIPO_OPERACAO = re.compile(r"\s(C|V)\s")
RE_ATIVO = re.compile(r"\s(\w{3,5}\d{3})|(\w+)\s+PN")
RE_QUANTIDADE = re.compile(r"\s(\d{3,5})\s")
RE_VALORES_MONETARIOS = re.compile(r"\s(\d{1,6},\d{2})\s")


def processar() -> None:
    """Extrai operações do PDF em entrada/ e exporta para saida/."""
    arquivos_pdf = sorted(DIRETORIO_ENTRADA.glob("*.pdf"))
    if not arquivos_pdf:
        raise FileNotFoundError(
            f"Nenhum PDF encontrado em '{DIRETORIO_ENTRADA}'."
        )
    todas_operacoes = []
    for caminho_pdf in arquivos_pdf:
        log.info("1/4 Abrir PDF: %s", caminho_pdf.resolve())

        with pdfplumber.open(caminho_pdf) as pdf:
            log.info("2/4 Ler páginas: %s (ordem natural 1 → última)", len(pdf.pages))

            for pagina in pdf.pages:
                operacoes = processar_pagina(pagina)
                log.info("   · página %s → %s negócios", pagina.page_number, len(operacoes))
                todas_operacoes.extend(operacoes)

    log.info("3/4 Extraído: %s operações no total", len(todas_operacoes))
    todas_operacoes.sort(
        key=lambda op: datetime.strptime(op.data, "%d/%m/%Y"),
        reverse=True,
    )
    exportar_planilhas(todas_operacoes)
    log.info("4/4 Exportação terminada.")


def desenhar_pdf_debug(pagina, bbox):
    imagem = pagina.to_image(resolution=RESOLUCAO_DEBUG_IMAGEM)
    imagem.draw_rect(bbox, stroke="red", stroke_width=2)
    index = pagina.page_number
    imagem.save(DIRETORIO_DEBUG_PDF / f"debug_bbox{index}.png")


def processar_pagina(pagina: Page) -> list[Operacao]:
    operacoes = []

    area_data_pregao = pagina.within_bbox(BBOX_DATA_PREGAO, relative=False)
    data_pregao = RE_DATA_PREGAO.search(area_data_pregao.extract_text()).group()

    area_operacoes = pagina.within_bbox(BBOX_OPERACOES, relative=False)
    negocios = area_operacoes.extract_text_simple().splitlines()

    for negocio in negocios:
        tipo = RE_TIPO_OPERACAO.search(negocio).group(1)
        match_ativo = RE_ATIVO.search(negocio)
        ativo = match_ativo.group(1) or match_ativo.group(2)
        quantidade = RE_QUANTIDADE.search(negocio).group(1)
        valor_capturado = RE_VALORES_MONETARIOS.findall(negocio)

        if len(valor_capturado) > 1:
            strike = normaliza_string_decimal(valor_capturado[0])
            valor = normaliza_string_decimal(valor_capturado[1])
        else:
            strike = None
            valor = normaliza_string_decimal(valor_capturado[0])

        operacao = Operacao(
            data_pregao,
            tipo,
            ativo,
            int(quantidade),
            converte_decimal(valor),
            converte_decimal(strike),
        )
        operacoes.append(operacao)

    return operacoes


def normaliza_string_decimal(valor):
    valor = valor.replace(".", "")
    valor = valor.replace(",", ".")
    return valor


def converte_decimal(valor):
    try:
        return Decimal(str(valor)).quantize(
            Decimal("0.00"),
            rounding=ROUND_HALF_UP,
        )
    except (InvalidOperation, TypeError):
        return Decimal("0.00")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    processar()
