# ExtratoNota 11000

Extrai **negócios** (compras/vendas) e **custos** (taxas do resumo financeiro) de notas de corretagem em PDF e exporta para planilhas CSV e Excel.

O projeto **continua em evolução** e passará por atualizações e melhorias ao longo do tempo (novas funcionalidades, correções e suporte a outros layouts/corretoras).

> **Compatibilidade:** atualmente suporta **apenas notas de corretagem da corretora Rico**. PDFs de outras corretoras não serão interpretados corretamente sem adaptação do código.

## Requisitos

- Python 3.11+
- Dependências em `requirements.txt`

## Instalação

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Uso

Coloque os PDFs na pasta `input/` e execute:

```bash
python main.py
```

Para gerar a planilha de apuração de DARF:

```bash
python main.py --darf
```

### Opções

| Flag | Padrão | Descrição |
|------|--------|-----------|
| `--entrada` | `input/` | Pasta com arquivos `.pdf` |
| `--saida` | `output/` | Pasta de destino das planilhas |
| `--debug` | desligado | Gera PNGs em `debug_pdf/` com as áreas de extração |
| `--darf` | desligado | Gera a planilha de apuração de DARF (IR) em `output/darf_apuracao.xlsx` |

Exemplos:

```bash
python main.py --entrada input/ --saida output/
python main.py --debug
python main.py --darf
```

## Saída

Arquivos gerados em `output/`:

| Arquivo | Conteúdo |
|---------|----------|
| `extracao.xlsx` | Planilha principal com negócios, custos e gráficos |
| `negocios.csv` | Negócios em CSV |
| `custos.csv` | Custos em CSV |
| `darf_apuracao.xlsx` | Apuração mensal de IR e DARF, com gráficos, gerada com `--darf` |

### Aba **Negócios**

Colunas: Data Pregão, Tipo Operação, Ativo, Strike, Quantidade, Valor, Total.

- **Compra** → Total negativo (saída de caixa)
- **Venda** → Total positivo (entrada)

### Aba **Custos**

Colunas: Data Pregão, Descrição, Tipo, Valor.

- Cada taxa do resumo financeiro vira uma linha (Tipo sempre `Custo`)
- Data mesclada por dia, incluindo a linha **Total** do dia
- **Total Geral** no rodapé

### Aba **Gráficos**

A planilha de extração ganha a aba **Gráficos**, com a situação atual, o resultado líquido mês a mês, o resultado de caixa e o fluxo de caixa por ativo. O resultado líquido considera o estoque a preço de custo: compra de ação não entra como prejuízo. A planilha da DARF também ganha a aba **Gráficos**, com a DARF a pagar, o resultado por modalidade e o resultado apurado por ativo.

## Modo debug

Com `--debug`, cada página do PDF gera um PNG em `debug_pdf/`:

| Cor | Área |
|-----|------|
| Vermelho | Negócios |
| Azul | Resumo financeiro |
| Verde | Data do pregão |

Útil para calibrar as coordenadas (`bbox`) em `config.py` quando o layout da nota mudar.

## Estrutura do projeto

```
ExtratoNota-11000/
├── main.py              # CLI e ponto de entrada
├── pipeline.py          # Orquestração do fluxo
├── config.py            # Pastas, layout PDF, nomes de arquivos
├── model/               # Operacao, Custo
├── parsing/             # Leitura e interpretação do PDF
└── export/              # Geração de CSV e XLSX
```

### Fluxo

```
PDF (input/)
  → PdfExtractor
  → PaginaParser (negócios + custos)
  → exportar_planilhas
  → output/
```

## Configuração

O layout do PDF da **Rico** está em `config.py` na classe `PdfLayout`:

- `bbox_data_pregao` — data do pregão
- `bbox_operacoes` — tabela de negócios
- `bbox_resumo_financeiro` — taxas e emolumentos

As taxas reconhecidas no resumo estão em `parsing/resumo_parser.py` (`ROTULOS_CUSTO`).

## Limitações

- Funciona **somente com notas da corretora Rico** (layout e rótulos calibrados para esse PDF).
- Mudanças no layout da nota pela Rico exigem ajuste de `bbox` e possivelmente dos rótulos/regex.
- Outras corretoras exigem nova calibração ou extensão do parser.
- PDFs devem ter texto selecionável (não funciona bem com scan sem OCR).

## Aviso de responsabilidade

Este software é fornecido **sem garantias**. O autor **não se responsabiliza** por erros de extração, decisões de investimento, apuração fiscal, impostos ou qualquer prejuízo decorrente do uso dos dados gerados. Sempre confira os resultados com as notas originais e, se necessário, com um profissional habilitado.

## Licença

Este projeto é open source sob a [MIT License](LICENSE). Uso, modificação e uso comercial são permitidos, desde que o aviso de copyright seja mantido.

## Autor

**Fernando Ferreira Mendonça** — [LinkedIn](https://www.linkedin.com/in/fernando11000/)
