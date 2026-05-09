from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

import pdfplumber
import re

from pdfplumber.page import Page

from operacao import Operacao
from planilha import exportar_planilhas

DIRETORIO_PROJETO = Path(__file__).resolve().parent
DIRETORIO_FONTE = DIRETORIO_PROJETO / "fonte"
NOTAS_CORRETAGEM = DIRETORIO_FONTE / "notas_corretagem.pdf"


def processar(name):
    if not NOTAS_CORRETAGEM.is_file():
        raise FileNotFoundError(
            f"PDF não encontrado: {NOTAS_CORRETAGEM}. Coloque o ficheiro em '{DIRETORIO_FONTE}'."
        )
    with pdfplumber.open(NOTAS_CORRETAGEM) as pdf:
        paginas = reversed(pdf.pages)
        todas_operacoes = []

        for pagina in paginas:
            operacoes = processarPagina(pagina)
            todas_operacoes.extend(operacoes)

    exportar_planilhas(todas_operacoes)


def desenha_pdf(pagina, bbox):
    im = pagina.to_image(resolution=200)  # 'resolution' melhora a qualidade do print
    im.draw_rect(bbox, stroke="red", stroke_width=2)
    index = pagina.page_number
    im.save(DIRETORIO_PROJETO / f"debug_bbox{index}.png")


def processarPagina(pagina: Page) -> list[Operacao]:
    operacoes = []
    # Coordenadas: (x0, y0, x1, y1)
    # x0, y0: Canto superior esquerdo
    # x1, y1: Canto inferior direito
    # x1 = 596 -> Largura (até onde o retângulo vai para a direita)
    # y1 = 842 -> Altura (até onde o retângulo desce na página)

    bbox = (500, 30, 596, 80)

    areaDataPregao = pagina.within_bbox(bbox, relative=False)
    dataPregao = re.search(r"\d{2}/\d{2}/\d{4}", areaDataPregao.extract_text()).group()

    bbox = (30, 245, 596, 400)

    desenha_pdf(pagina, bbox)
    areaOperacoes = pagina.within_bbox(bbox, relative=False)
    negocios = areaOperacoes.extract_text_simple().splitlines()

    for negocio in negocios:
        # print(re.search(r"\bPN \d{2},\d{2} \b", negocio).group())
        tipo = re.search(r"\s(C|V)\s", negocio).group(1)
        ativo = re.search(r"\s(\w{3,5}\d{3})|(\w+)\s+PN", negocio)
        ativo = ativo.group(1) or ativo.group(2)
        quantidade = re.search(r"\s(\d{3,5})\s", negocio).group(1)
        valorCapturado = re.findall(r"\s(\d{1,6},\d{2})\s", negocio)

        if len(valorCapturado) > 1:
            strike = normalizaStringDecimal(valorCapturado[0])
            valor = normalizaStringDecimal(valorCapturado[1])
        else:
            strike = None
            valor = normalizaStringDecimal(valorCapturado[0])

        operacao = Operacao(dataPregao,
                            tipo,
                            ativo,
                            int(quantidade),
                            converte_decimal(valor),
                            converte_decimal(strike)
                            )
        operacoes.append(operacao)

    return operacoes


def normalizaStringDecimal(valor):
    valor = valor.replace(".", "")
    valor = valor.replace(",", ".")
    return valor


def converte_decimal(valor):
    try:
        return Decimal(str(valor)).quantize(
            Decimal("0.00"),
            rounding=ROUND_HALF_UP
        )
    except (InvalidOperation, TypeError):
        return Decimal("0.00")


if __name__ == '__main__':
    processar('PyCharm')
