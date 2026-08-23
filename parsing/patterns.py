import re

RE_DATA_PREGAO = re.compile(r"\d{2}/\d{2}/\d{4}")
RE_TIPO_OPERACAO = re.compile(r"\s(C|V)\s")
RE_ATIVO = re.compile(r"\s(\w{3,5}\d{3})|(\w+)\s+PN")
RE_QUANTIDADE = re.compile(r"\s(\d{3,5})\s")
RE_VALORES_MONETARIOS = re.compile(r"\s(\d{1,6},\d{2})\s")
RE_VALORES_IRRF = re.compile(r"\s(\d{1,6},\d{2})$")
RE_VALOR_FIM_LINHA = re.compile(r"(\d{1,6},\d{2})$")
