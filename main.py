import argparse
import logging
from pathlib import Path

from config import DIRETORIO_ENTRADA, DIRETORIO_SAIDA
from pipeline import executar


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extrai negócios e custos de notas de corretagem em PDF.",
    )
    parser.add_argument(
        "--entrada",
        type=Path,
        default=DIRETORIO_ENTRADA,
        help="Pasta com arquivos PDF",
    )
    parser.add_argument(
        "--saida",
        type=Path,
        default=DIRETORIO_SAIDA,
        help="Pasta de destino das planilhas",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Salva PNG em debug_pdf/ com as áreas de extração desenhadas",
    )
    parser.add_argument(
        "--darf",
        action="store_true",
        help="Gera planilha de apuração de DARF (IR) em output/darf_apuracao.xlsx",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    if args.darf:
        from apuracao.darf_exporter import exportar_darf
        from apuracao.ir import apurar_de_pdfs

        apuracoes = apurar_de_pdfs(args.entrada)
        caminho = exportar_darf(apuracoes, args.saida)
        log = logging.getLogger(__name__)
        total = sum(a.darf_a_pagar for a in apuracoes)
        atrasadas = sum(a.darf_a_pagar for a in apuracoes if a.atrasada)
        log.info("DARF: %s meses apurados → %s", len(apuracoes), caminho.resolve())
        log.info("Total DARF: R$ %.2f (atrasada: R$ %.2f)", total, atrasadas)
        return

    executar(diretorio_entrada=args.entrada, diretorio_saida=args.saida, debug=args.debug)


if __name__ == "__main__":
    main()
