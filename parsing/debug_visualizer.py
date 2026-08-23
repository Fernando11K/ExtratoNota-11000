from pathlib import Path

from pdfplumber.page import Page

from config import DIRETORIO_DEBUG, RESOLUCAO_DEBUG_IMAGEM, PdfLayout


def salvar_debug_pagina(
    pagina: Page,
    layout: PdfLayout,
    diretorio: Path = DIRETORIO_DEBUG,
    resolucao: int = RESOLUCAO_DEBUG_IMAGEM,
) -> Path:
    diretorio.mkdir(parents=True, exist_ok=True)
    imagem = pagina.to_image(resolution=resolucao)
    imagem.draw_rect(layout.bbox_operacoes, stroke="red", stroke_width=2)
    imagem.draw_rect(layout.bbox_resumo_financeiro, stroke="blue", stroke_width=2)
    imagem.draw_rect(layout.bbox_data_pregao, stroke="green", stroke_width=2)

    caminho = diretorio / f"pagina_{pagina.page_number:03d}.png"
    imagem.save(caminho)
    return caminho
