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
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    executar(diretorio_entrada=args.entrada, diretorio_saida=args.saida, debug=args.debug)


if __name__ == "__main__":
    main()
