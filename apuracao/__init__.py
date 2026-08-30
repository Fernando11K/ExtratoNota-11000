"""Apuração de IR e geração de planilha DARF."""

from apuracao.darf_exporter import exportar_darf
from apuracao.ir import apurar_de_pdfs

__all__ = ["apurar_de_pdfs", "exportar_darf"]
