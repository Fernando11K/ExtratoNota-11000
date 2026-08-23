import logging
from pathlib import Path

import pandas as pd

from config import CSV_CUSTOS, CSV_NEGOCIOS, DIRETORIO_SAIDA, XLSX_EXTRACAO
from export.mapper import custos_para_dataframe, negocios_para_dataframe
from export.xlsx_exporter import exportar_xlsx
from model.custo import Custo
from model.operacao import Operacao

log = logging.getLogger(__name__)


def exportar_planilhas(
    operacoes: list[Operacao],
    custos: list[Custo],
    diretorio: str | Path = DIRETORIO_SAIDA,
    nome_csv_negocios: str = CSV_NEGOCIOS,
    nome_csv_custos: str = CSV_CUSTOS,
    nome_xlsx: str = XLSX_EXTRACAO,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    diretorio = Path(diretorio)
    diretorio.mkdir(parents=True, exist_ok=True)

    df_negocios = negocios_para_dataframe(operacoes)
    df_custos_csv = custos_para_dataframe(custos)
    df_custos_xlsx = custos_para_dataframe(custos, totais_por_dia=True)

    log.info(
        "   · planilha: %s negócios, %s custos → %s",
        len(df_negocios),
        len(df_custos_csv),
        diretorio.resolve(),
    )

    caminho_csv_negocios = diretorio / nome_csv_negocios
    df_negocios.to_csv(caminho_csv_negocios, index=False, sep=";")
    log.info("   · CSV negócios: %s", caminho_csv_negocios.resolve())

    caminho_csv_custos = diretorio / nome_csv_custos
    df_custos_csv.to_csv(caminho_csv_custos, index=False, sep=";")
    log.info("   · CSV custos: %s", caminho_csv_custos.resolve())

    caminho_xlsx = exportar_xlsx(df_negocios, df_custos_xlsx, diretorio, nome_xlsx)
    log.info("   · XLSX: %s", caminho_xlsx.resolve())

    return df_negocios, df_custos_csv
