import logging

from pdfplumber.page import Page

from config import LAYOUT_PADRAO, PdfLayout
from model.custo import Custo
from model.operacao import Operacao
from parsing.debug_visualizer import salvar_debug_pagina
from parsing.linha_grouper import agrupar_linhas_negocios
from parsing.negocio_parser import NegocioParser
from parsing.patterns import RE_DATA_PREGAO
from parsing.resumo_parser import ResumoFinanceiroParser

log = logging.getLogger(__name__)


class PaginaParser:
    def __init__(
        self,
        layout: PdfLayout | None = None,
        negocio_parser: NegocioParser | None = None,
        resumo_parser: ResumoFinanceiroParser | None = None,
        debug: bool = False,
    ) -> None:
        self._layout = layout or LAYOUT_PADRAO
        self._negocio_parser = negocio_parser or NegocioParser()
        self._resumo_parser = resumo_parser or ResumoFinanceiroParser()
        self._debug = debug

    def parse(self, pagina: Page) -> tuple[list[Operacao], list[Custo]]:
        if self._debug:
            caminho = salvar_debug_pagina(pagina, self._layout)
            log.info("   · debug: %s", caminho.resolve())
        area_data_pregao = pagina.within_bbox(
            self._layout.bbox_data_pregao,
            relative=False,
        )
        texto_data = area_data_pregao.extract_text() or ""
        match_data = RE_DATA_PREGAO.search(texto_data)
        if match_data is None:
            log.warning("Data do pregão não encontrada na página %s", pagina.page_number)
            return [], []

        data_pregao = match_data.group()

        area_operacoes = pagina.within_bbox(
            self._layout.bbox_operacoes,
            relative=False,
        )
        area_resumo = pagina.within_bbox(
            self._layout.bbox_resumo_financeiro,
            relative=False,
        )

        linhas_brutas = (area_operacoes.extract_text_simple() or "").splitlines()
        linhas_negocios = agrupar_linhas_negocios(linhas_brutas)
        linhas_resumo = (area_resumo.extract_text_simple() or "").splitlines()

        custos = self._resumo_parser.parse(linhas_resumo, data_pregao)

        operacoes: list[Operacao] = []
        for linha in linhas_negocios:
            operacao = self._negocio_parser.parse(linha, data_pregao)
            if operacao is not None:
                operacoes.append(operacao)

        return operacoes, custos
