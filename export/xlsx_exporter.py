from pathlib import Path

import pandas as pd

from config import ABA_CUSTOS, ABA_NEGOCIOS, XLSX_EXTRACAO
from export.mapper import larguras_custos, larguras_negocios
from export.sheet_custos import estilizar_aba as estilizar_custos
from export.sheet_graficos import adicionar_graficos_extracao
from export.sheet_negocios import estilizar_aba as estilizar_negocios


def exportar_xlsx(
    df_negocios: pd.DataFrame,
    df_custos: pd.DataFrame,
    diretorio: Path,
    nome_arquivo: str = XLSX_EXTRACAO,
) -> Path:
    caminho = diretorio / nome_arquivo
    colunas_negocios = list(df_negocios.columns)
    colunas_custos = list(df_custos.columns)

    with pd.ExcelWriter(caminho, engine="openpyxl") as writer:
        df_negocios.to_excel(writer, index=False, sheet_name=ABA_NEGOCIOS)
        df_custos.to_excel(writer, index=False, sheet_name=ABA_CUSTOS)

        estilizar_negocios(
            writer.sheets[ABA_NEGOCIOS],
            colunas_negocios,
            larguras_negocios(),
        )
        estilizar_custos(
            writer.sheets[ABA_CUSTOS],
            colunas_custos,
            larguras_custos(),
        )
        adicionar_graficos_extracao(writer.book, df_negocios, df_custos)

    return caminho
