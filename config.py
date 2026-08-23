from dataclasses import dataclass
from pathlib import Path

RAIZ_PROJETO = Path(__file__).resolve().parent
DIRETORIO_ENTRADA = RAIZ_PROJETO / "input"
DIRETORIO_SAIDA = RAIZ_PROJETO / "output"
DIRETORIO_DEBUG = RAIZ_PROJETO / "debug_pdf"
RESOLUCAO_DEBUG_IMAGEM = 1000

CSV_NEGOCIOS = "negocios.csv"
CSV_CUSTOS = "custos.csv"
XLSX_EXTRACAO = "extracao.xlsx"
ABA_NEGOCIOS = "Negócios"
ABA_CUSTOS = "Custos"


@dataclass(frozen=True, slots=True)
class PdfLayout:
    bbox_data_pregao: tuple[int, int, int, int]
    bbox_operacoes: tuple[int, int, int, int]
    bbox_resumo_financeiro: tuple[int, int, int, int]

    @classmethod
    def padrao(cls) -> "PdfLayout":
        return cls(
            bbox_data_pregao=(500, 30, 596, 80),
            bbox_operacoes=(30, 245, 560, 400),
            bbox_resumo_financeiro=(298, 435, 560, 640),
        )


LAYOUT_PADRAO = PdfLayout.padrao()
