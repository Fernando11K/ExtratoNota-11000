import logging
from pathlib import Path

import pdfplumber

from config import LAYOUT_PADRAO, PdfLayout
from model.custo import Custo
from model.operacao import Operacao
from parsing.pagina_parser import PaginaParser

log = logging.getLogger(__name__)


class PdfExtractor:
    def __init__(
        self,
        pagina_parser: PaginaParser | None = None,
        layout: PdfLayout | None = None,
        debug: bool = False,
    ) -> None:
        self._pagina_parser = pagina_parser or PaginaParser(
            layout=layout or LAYOUT_PADRAO,
            debug=debug,
        )

    def extrair(self, caminho_pdf: Path) -> tuple[list[Operacao], list[Custo]]:
        operacoes: list[Operacao] = []
        custos: list[Custo] = []

        with pdfplumber.open(caminho_pdf) as pdf:
            log.info("2/4 Ler páginas: %s (ordem natural 1 → última)", len(pdf.pages))

            for pagina in pdf.pages:
                ops_pagina, custos_pagina = self._pagina_parser.parse(pagina)
                log.info(
                    "   · página %s → %s negócios, %s custos",
                    pagina.page_number,
                    len(ops_pagina),
                    len(custos_pagina),
                )
                operacoes.extend(ops_pagina)
                custos.extend(custos_pagina)

        return operacoes, custos
