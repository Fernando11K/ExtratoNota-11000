import re

RE_DATA_PREGAO = re.compile(r"\d{2}/\d{2}/\d{4}")
RE_TIPO_OPERACAO = re.compile(r"\s(C|V)\s")
RE_LINHA_BOVESPA = re.compile(r"1-BOVESPA\s+")
RE_CODIGO_OPCAO = re.compile(r"(?:OPCAO DE\s+)?([A-Z]{4,8}\d{2,3}[A-Z]?)\b")
RE_NOME_ACAO = (
    r"(?:VISTA|D2S)\s+"
    r"([A-Z][A-Z0-9]*)"
    r"(?:\s+S/?A\.?)?"
    r"(?:\s+[A-Z0-9]+)*"
    r"\s+(?:PN|ON|UNT)\b"
)
RE_ACAO = re.compile(RE_NOME_ACAO)
RE_ATIVO = re.compile(
    r"(?:OPCAO DE\s+)?([A-Z]{4,8}\d{2,3}[A-Z]?)\b"
    r"|" + RE_NOME_ACAO
)
RE_QUANTIDADE = re.compile(r"\s(\d{3,5})\s")
RE_VALOR_MONETARIO = re.compile(r"\d{1,3}(?:\.\d{3})*,\d{2}")
RE_VALORES_MONETARIOS = re.compile(r"\s(\d{1,3}(?:\.\d{3})*,\d{2})\s")
RE_STRIKE = re.compile(
    r"PN\s+(\d{1,3}(?:\.\d{3})*,\d{2})(?:\s+(?:[A-Z]{3,5}|D)\b)?"
    r"|(?:COMPRA|VENDA)\s+(\d{1,3}(?:\.\d{3})*,\d{2})\s+[A-Z]{3,5}"
    r"|(?:^|\s)(\d{1,3}(?:\.\d{3})*,\d{2})\s+[A-Z]{3,5}",
)
RE_RODAPE = re.compile(r"^(VENDA|COMPRA)\s(/|[A-Z]{2,3}(?:/[A-Z]{2,3})?)$")
RE_VALORES_IRRF = re.compile(r"\s(\d{1,3}(?:\.\d{3})*,\d{2})$")
RE_VALOR_FIM_LINHA = re.compile(r"(\d{1,3}(?:\.\d{3})*,\d{2})$")
RE_TRECHO_BOVESPA = re.compile(r"1-BOVESPA\s+.+\s[DC]\b")
