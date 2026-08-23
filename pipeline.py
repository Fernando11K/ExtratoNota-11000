import logging
from datetime import datetime
from pathlib import Path

from config import DIRETORIO_ENTRADA, DIRETORIO_SAIDA
from export.exporter import exportar_planilhas
from model.custo import Custo
from model.operacao import Operacao
from parsing.pdf_extractor import PdfExtractor

log = logging.getLogger(__name__)


def _chave_data(item: Operacao | Custo) -> datetime:
    return datetime.strptime(item.data, "%d/%m/%Y")


def executar(
    diretorio_entrada: Path | None = None,
    diretorio_saida: Path | None = None,
    debug: bool = False,
) -> None:
    entrada = diretorio_entrada or DIRETORIO_ENTRADA
    saida = diretorio_saida or DIRETORIO_SAIDA
    extrator = PdfExtractor(debug=debug)

    arquivos_pdf = sorted(entrada.glob("*.pdf"))
    if not arquivos_pdf:
        raise FileNotFoundError(f"Nenhum PDF encontrado em '{entrada}'.")

    todas_operacoes: list[Operacao] = []
    todos_custos: list[Custo] = []

    for caminho_pdf in arquivos_pdf:
        log.info("1/4 Abrir PDF: %s", caminho_pdf.resolve())
        operacoes, custos = extrator.extrair(caminho_pdf)
        todas_operacoes.extend(operacoes)
        todos_custos.extend(custos)

    log.info(
        "3/4 Extraído: %s negócios e %s custos no total",
        len(todas_operacoes),
        len(todos_custos),
    )

    todas_operacoes.sort(key=_chave_data, reverse=True)
    todos_custos.sort(key=_chave_data, reverse=True)

    exportar_planilhas(todas_operacoes, todos_custos, saida)
    log.info("4/4 Exportação terminada.")
