# Verificação dos arquivos vazios — dados educacionais do Piauí (SimCAQ)

> [!IMPORTANT]
> **Conclusão:** dos **34.362** arquivos vazios refeitos, **nenhum** voltou com dados novos. A API respondeu normalmente
> (HTTP 200) com lista vazia nos 34.362 casos. **O vazio é real, não foi falha de coleta**, e os arquivos que já temos
> estão corretos.

| Refeitos | Vieram com dado | Continuam vazios (HTTP 200) | Erros |
|---:|---:|---:|---:|
| **34.362** | **0** | **34.362** | **0** |

## Objetivo

Os datasets `dados_educacionais_basicos` e `dados_educacionais_basicos_microdados` foram coletados da API do SimCAQ
(`simcaq.c3sl.ufpr.br`) para municípios do Piauí, com um arquivo por consulta, organizado por categoria, fase, ano e
cruzamento. Alguns desses arquivos existem, mas estão com `"result": []`.

A pergunta era: **esse vazio é real ou a coleta falhou?**

O escopo foi mantido estreito de propósito:

- ✅ refazer a requisição **somente** dos arquivos que já existem com `[]`;
- ✅ guardar o que viesse com dado, na mesma organização e nomenclatura, e registrar o cruzamento;
- ✅ registrar o código HTTP de tudo que não viesse (404, 500, 413…);
- ❌ não testar cruzamentos novos, não fazer requisições de diagnóstico e não inventar arquivos que não existem.

## Como foi feito

```mermaid
flowchart LR
    A["34.362 arquivos<br/>com result: []"] --> B["Mesma URL<br/>(já está no meta do arquivo)"]
    B --> C{"Resposta da API"}
    C -->|"200 com dados"| D["RECUPERADO<br/>salva na pasta nova"]
    C -->|"200 com []"| E["CONTINUA_VAZIO<br/>vazio real"]
    C -->|"4xx / 5xx / rede"| F["ERRO<br/>código no log"]
```

1. **Levantamento** — listei os arquivos com `"result": []` nos dois datasets (`plano/plano_vazios.json`): 8.272 na
   básica e 26.090 na microdados. Cerca de 99% são da categoria `auxiliares`.
2. **Reexecução** — um workflow no GitHub Actions refez cada requisição, em 6 fatias, um job por vez, 8 threads e
   2 req/s, para não sobrecarregar a API.
3. **Registro** — cada arquivo gerou uma linha no log com status, HTTP, tentativas, tempo e URL.
4. **Consolidação** — o job final juntou as fatias em CSVs e num resumo.

| A API respondeu | Status no log | O que acontece |
|---|---|---|
| 200 com dados | `RECUPERADO` | salvo na pasta nova, na mesma organização do dataset |
| 200 com `[]` | `CONTINUA_VAZIO` | não grava; a API confirma que não há dado |
| 400 / 404 | `ERRO_HTTP_4XX` | não grava; código no log, sem nova tentativa |
| 500 / timeout / rede | `ERRO_HTTP_5XX` / `ERRO_REDE` | 4 tentativas com espera crescente; se persistir, código no log |

## Resultado

Execução de **28/10/2026** (run `40746741664`): todos os jobs concluídos com sucesso, cerca de 48 min por fatia,
4h47 no total. Nenhuma fatia parou antes do fim.

| Categoria | Básica | Microdados | Total | Recuperados |
|---|---:|---:|---:|---:|
| auxiliares | 8.192 | 25.862 | 34.054 | 0 |
| matriculas | 26 | 84 | 110 | 0 |
| docentes | 18 | 52 | 70 | 0 |
| turmas | 14 | 42 | 56 | 0 |
| escolas | 12 | 30 | 42 | 0 |
| funcionarios | 10 | 20 | 30 | 0 |
| **Total** | **8.272** | **26.090** | **34.362** | **0** |

Em todas as categorias e cruzamentos o resultado foi o mesmo: HTTP 200 com lista vazia.

### O que isso significa

- Os arquivos vazios que já existem nos datasets **estão corretos** e não precisam ser refeitos nem alterados.
- Não há nada para aplicar: o pacote `recuperados.tar.gz` saiu com 0 arquivos.

### O que este resultado não diz

Ele mostra que a API **não tem dado para essas consultas hoje**, mas não explica o motivo (por exemplo, se a categoria
não se aplica àquele município ou ano, ou se a API simplesmente não cobre). Investigar isso exigiria requisições de
diagnóstico, que ficaram fora do escopo.

## Onde ver os resultados

📄 **[docs/dados_nao_extraidos.md](docs/dados_nao_extraidos.md)** — o que continua sem dado, com os padrões observados
(`auxiliares`: 1.024 pares município × ano; demais categorias: só Nazária em 2007 e 2008).

📁 **[resultados/](resultados)** — cópia dos resultados no repositório:

- `continua_vazio_na_api.csv` — a lista completa dos 34.362 arquivos (a API respondeu 200 com `[]`)
- `resumo_por_cruzamento.csv` — por cruzamento: refeitos, recuperados, continuam vazios, erros
- `resumo.md` — totais por base, categoria e fase

O artefato bruto do workflow (com `log_vazios.jsonl`, uma linha por arquivo) fica em
**Actions → Refazer vazios → run `40746741664` → Artifacts → `vazios-consolidado`** e expira em 27/11/2026.

## Rodar de novo

**Actions → Refazer vazios → Run workflow.** Padrão: 6 fatias, um job por vez, 8 threads, 2 req/s (~5 h no total).
Se 25 falhas 5xx/rede seguidas ocorrerem, a fatia para sozinha.

Para aplicar um resultado no dataset local:

```
python refazer_vazios.py aplicar caminho\recuperados.tar.gz
```

Troca o arquivo vazio pelo recuperado e **nunca sobrescreve um arquivo que já tem dado**. `--dry-run` só conta.
Use `--raiz-basicos` / `--raiz-microdados` se os datasets não estiverem ao lado do script.

## Segunda etapa: dados de ensino superior

A mesma verificação, agora em **outros conjuntos, de ensino superior**, coletados da mesma API (SimCAQ) para os
municípios do Piauí. A primeira etapa (educação básica) já está concluída e **não é refeita**: aqui só roda o que
ainda não foi feito.

| Conjunto | Organização dos arquivos | Arquivos |
|---|---|---:|
| `dados_educacionais_superior` | `categoria/[fase/]ano/cruzamento/<ibge>_<MUNICIPIO>.json` | 119.840 |
| `docentes_por_escola` | `<ibge>_<MUNICIPIO>/ano/dimensao/<ano>_<escola>.json` | 48.578 |
| `docentes_por_escola_superior` | `<ibge>_<MUNICIPIO>/ano/dimensao/<ano>_<ibge>.json` | 7.168 |

### O que o levantamento encontrou (24/11/2026)

| Conjunto | Arquivos | Com dado | Vazios | % vazio | Vazios com URL no `meta` |
|---|---:|---:|---:|---:|---:|
| `dados_educacionais_superior` | 119.840 | 18.625 | **101.215** | 84,5% | 101.215 |
| `docentes_por_escola` | 48.578 | 33.618 | **14.960** | 30,8% | 0 |
| `docentes_por_escola_superior` | 7.168 | 408 | **6.760** | 94,3% | 0 |
| **Total** | **175.586** | **52.651** | **122.935** | **70,0%** | **101.215** |

Nenhum arquivo ilegível ou fora do formato.

**Os vazios aparecem sempre no grupo inteiro.** Um *grupo* é o mesmo município × ano (× escola, em
`docentes_por_escola`; × categoria e fase, em `dados_educacionais_superior`) em todos os seus cruzamentos. Quando um
grupo tem vazio, **todos** os seus cruzamentos estão vazios:

| Conjunto | Grupos com vazio | Grupo inteiro vazio | Só parte vazia |
|---|---:|---:|---:|
| `dados_educacionais_superior` | 10.122 | 10.122 | 0 |
| `docentes_por_escola` | 7.480 | 7.480 | 0 |
| `docentes_por_escola_superior` | 845 | 845 | 0 |

As tabelas por categoria e por ano estão em [`resultados/superior/levantamento.md`](resultados/superior/levantamento.md).

### Por que a reexecução foi para o CI

Na primeira etapa, o levantamento foi local e só a reexecução rodou no GitHub Actions. Aqui o volume é bem maior:
**cerca de 175 mil arquivos** e **122.935 vazios**, mais de três vezes os 34.362 da primeira etapa. Foram muitos para
rodar como o outro rodou, então **julguei melhor levar o processo para o CI** e automatizá-lo, sem depender do
computador local por horas:

- **Levantamento: local.** Ler os 175 mil arquivos um a um no disco travou o computador. Lendo direto dos zips
  (`levantar_vazios.py`), o mesmo levantamento leva segundos.
- **Reexecução: no Actions.** São 101.215 chamadas. A 2 req/s, como na primeira etapa, isso dá cerca de 14 horas. O
  workflow divide em fatias, retoma o que ficar pendente e para sozinho se a API começar a falhar.

### Reexecução

O objetivo é confirmar que **as chamadas que foram feitas** realmente devolvem vazio. Por isso, cada arquivo é refeito
com **exatamente a URL gravada no `meta` do próprio arquivo**. Nenhuma URL é montada (as 101.215 do plano foram
conferidas, uma a uma, contra os arquivos). Status, limites e pacote de saída são os mesmos da primeira etapa.

| Conjunto | Vazios | Situação |
|---|---:|---|
| `dados_educacionais_superior` | 101.215 | no plano `plano/plano_vazios_superior.json.gz` |
| `docentes_por_escola` | 14.960 | sem URL no `meta`: não há chamada registrada para refazer; ficam listados em `plano/vazios_docentes_por_escola.csv` |
| `docentes_por_escola_superior` | 6.760 | sem URL no `meta`: idem, em `plano/vazios_docentes_por_escola_superior.csv` |

### Resultado da rodada 1 (25/11/2026)

Execução de **25/11/2026** (run `45673407510`): 6 fatias, um job por vez, cerca de 25 min por fatia, 2h30 no total.
Todos os jobs terminaram, mas **só 17.242 das 101.215 chamadas foram feitas**:

| Refeitos | Vieram com dado | Continuam vazios (HTTP 200) | Erros (HTTP 500) | Não executados |
|---:|---:|---:|---:|---:|
| **17.242** | **0** | **17.050** | **192** | **83.973** |

- **`cursos/classico` (endpoint `course_count`): concluído.** As 17.050 chamadas voltaram HTTP 200 com `[]`: o vazio
  é real, e nenhum arquivo foi recuperado.
- **`cursos/moderno` (endpoint `course_aggregate`): erro na API.** As 192 chamadas tentadas responderam `HTTP 500`
  (`"Request could not be satisfied due to a database error."`), mesmo depois de até 4 tentativas.
- **O restante não foi executado.** As fatias seguem a ordem do plano, e todas chegaram ao `course_aggregate` logo
  depois de `cursos/classico`. Ali, as 25 falhas seguidas acionaram o disjuntor, que parou cada fatia, como previsto.
  Por isso `docentes`, `instituicoes`, `matriculas` e o resto de `cursos/moderno` ficaram sem registro.

Em 29/11/2026, uma URL gravada de cada endpoint pendente foi chamada de novo. O `course_aggregate` continuava
respondendo `HTTP 500`; os outros cinco (`university_teacher`, `teachers_federative_entity`, `count`,
`university_enrollment` e `superior_enrollment_aggregate`) responderam HTTP 200.

Os resultados estão em [`resultados/superior/`](resultados/superior): `continua_vazio_na_api.csv` (as 17.050),
`erros_http.csv` (as 192), `resumo_por_cruzamento.csv` e `resumo_rodada1.md`. O artefato bruto fica em
**Actions → Refazer vazios (ensino superior) → run `45673407510` → Artifacts → `superior-consolidado`** e expira em
25/12/2026.

### Rodada 2: o que ficou pendente

O plano [`plano/plano_vazios_superior_rodada2.json.gz`](plano) tem as **84.165** chamadas que ficaram de fora (as
83.973 não executadas mais as 192 com erro), com as mesmas URLs gravadas nos arquivos. A única diferença é a ordem: as
7.182 chamadas do `course_aggregate` ficaram **no fim**, para que o erro nesse endpoint não impeça os outros de rodar.

| Endpoint | Pasta | Pendentes |
|---|---|---:|
| `university_teacher` | `docentes/classico` | 29.862 |
| `university_enrollment` | `matriculas/classico` | 25.760 |
| `superior_enrollment_aggregate` | `matriculas/moderno` | 9.480 |
| `count` | `instituicoes` | 8.934 |
| `teachers_federative_entity` | `docentes/moderno_ente` | 2.947 |
| `course_aggregate` (por último) | `cursos/moderno` | 7.182 |
| **Total** | | **84.165** |

**Para rodar:** Actions → **Refazer vazios (ensino superior)** → Run workflow, com o plano
`plano/plano_vazios_superior_rodada2.json.gz` (o padrão). Padrão: 6 fatias, um job por vez, 8 threads, 2 req/s,
cerca de 2h por fatia. O resultado sai no artefato `superior-consolidado`. Se o `course_aggregate` continuar com erro,
cada fatia para quando chegar nele, e só essas chamadas ficam em `plano_proxima_rodada.json.gz`.

Para aplicar os recuperados no dataset local: `python refazer_vazios.py aplicar caminho\recuperados.tar.gz`
(use `--raiz-superior` se o dataset não estiver ao lado do script).

Para refazer o levantamento:

```
python levantar_vazios.py levantamento dados_educacionais_superior.zip docentes_por_escola.zip docentes_por_escola_superior.zip
```

## Terceira etapa: indicadores macros e micros

A mesma verificação no conjunto **`INDICADORES MACROS E MICROS`**: 15 indicadores, cada um com seus cruzamentos e um
arquivo por ano (`indicador/cruzamento/<nome>_<ano>.json`), sem recorte por município.

### O que o levantamento encontrou (25/11/2026)

| Arquivos | Com dado | Vazios | % vazio | Vazios com URL no `meta` |
|---:|---:|---:|---:|---:|
| 2.594 | 1.922 | **672** | 25,9% | **0** |

Nenhum arquivo ilegível ou fora do formato. Os vazios estão em 8 dos 15 indicadores, sempre em anos inteiros: em cada
indicador × ano com vazio, **todos** os cruzamentos estão vazios (21 grupos inteiros, nenhum parcial).

| Indicador | Vazios | Anos com vazio |
|---|---:|---|
| `dados_anos_estudo_2016_2024` | 360 | 2016, 2017, 2018 |
| `dados_contagem_populacao` | 240 | 2020, 2021 |
| `dados_fora_escola_2007_2015` | 21 | 2010 |
| `dados_matricula_bruta_etapa_fixa_2007_2025` | 18 | 2010, 2016 a 2019, 2022 a 2025 |
| `dados_populacao_fora_escola` | 14 | 2020, 2021 |
| `dados_taxa_atendimento_2019_2024` | 12 | 2020, 2021 |
| `dados_matricula_liquida_2007_2015` | 4 | 2010 |
| `dados_taxa_atendimento_2004_2015` | 3 | 2010 |
| **Total** | **672** | |

Os demais 7 indicadores não têm nenhum vazio. As tabelas completas estão em
[`resultados/indicadores/levantamento.md`](resultados/indicadores/levantamento.md), e a lista dos 672 arquivos em
`plano/vazios_indicadores_macros_e_micros.csv`.

### Como foi a extração, e por que o vazio veio da API

Os dados foram extraídos em junho de 2026, com um script por indicador (`extrator_*.py`). Para cada combinação e cada
ano, o script faz uma chamada à API. Todos seguem esta lógica:

```python
response = requests.get(url, timeout=15)
if response.status_code == 200:
    dados = response.json()
    if not dados:
        ...  # registra AVISO e não grava
    else:
        ...  # grava o arquivo e registra SUCESSO
else:
    ...  # registra ERRO e não grava
```

| O que acontece na chamada | Grava arquivo? |
|---|---|
| HTTP 200 com dados | sim |
| HTTP 200 com `{"result": []}` | **sim, é o arquivo vazio** |
| Erro da API (HTTP 4xx ou 5xx) | não |
| Tempo esgotado ou falha de conexão | não |

Por essa lógica, um erro de extração deixaria o arquivo **faltando**, e não vazio. O arquivo vazio só existe se a API
respondeu HTTP 200 com a lista vazia. Ele foi gravado como `SUCESSO` porque `{"result": []}` não é um objeto vazio
para o Python: o `if not dados` não percebe a lista vazia dentro dele.

O que confirma isso nos dados e nos logs:

1. **Os erros reais não geraram arquivo.** Os logs trazem 3 chamadas com `HTTP 500`, todas da taxa de conclusão
   superior (`cap_code,income_range`, em 2019, 2022 e 2023). Nenhuma das três tem arquivo: a pasta está vazia.
2. **Os logs mostram a gravação.** 418 dos 672 vazios aparecem como `SUCESSO` no log do seu indicador. Para os outros
   254 (`dados_contagem_populacao` e `dados_populacao_fora_escola`), o log não foi guardado.
3. **O vazio pega o ano inteiro.** Nenhum indicador tem um ano com parte dos arquivos vazia e parte com dado.

Limites: isso mostra que a API respondeu vazio **na época da extração**, supondo que os scripts guardados são os mesmos
que rodaram. Não explica **por que** a API não tem o dado. Para saber o que ela responde hoje, existe a repescagem.

### Repescagem

Os arquivos não guardam a URL da chamada. As URLs da repescagem vêm dos **scripts que fizeram a extração**: a lógica
deles foi executada sem internet, só para anotar a chamada de cada arquivo. Nos 8 indicadores com vazio, os 2.173
arquivos corresponderam um a um às 2.173 chamadas dos scripts, sem sobra dos dois lados.

As 672 chamadas estão em [`plano/plano_vazios_indicadores.json`](plano/plano_vazios_indicadores.json).

| A API responde hoje | Status | O que acontece |
|---|---|---|
| 200 com dados | `RECUPERADO` | salvo na mesma organização do conjunto |
| 200 com `[]` | `CONTINUA_VAZIO` | não grava; a API confirma que não há dado |
| erro, mesmo após até 4 tentativas | `ERRO_*` | não grava; o código vai para o log |
| 25 falhas seguidas no mesmo endpoint | `NAO_EXECUTADO` | pula o resto desse endpoint e continua os outros |

**Para rodar:** Actions → **Repescagem (indicadores)** → Run workflow. São 672 chamadas a 2 por segundo, cerca de
6 minutos se a API responder normalmente. O resultado sai no artefato `indicadores-resultado`. O job fica **vermelho**
se algum arquivo terminar com erro ou sem executar; o artefato sai mesmo assim, com a lista em `pendentes.csv`.

**Situação:** pronta para rodar, ainda não executada.

## Arquivos

- `refazer_vazios.py` — `planejar`, `executar`, `relatorio`, `consolidar`, `aplicar` (só biblioteca padrão)
- `refazer_lacunas.py` — motor de requisição reaproveitado (tentativas, limite de taxa, formato do arquivo)
- `plano/plano_vazios.json` — a lista dos 34.362 arquivos vazios
- `dados/_municipios_piaui.json` — os 224 municípios
- `.github/workflows/refazer_vazios.yml` — o workflow
- `levantar_vazios.py` — segunda etapa: levantamento dos vazios lendo direto dos zips
- `plano/plano_vazios_superior.json.gz` — segunda etapa: os 101.215 vazios, com a URL gravada em cada arquivo
- `plano/vazios_docentes_por_escola*.csv` — segunda etapa: os vazios dos conjuntos de docentes (sem URL no `meta`)
- `resultados/superior/levantamento.md` — segunda etapa: o levantamento completo, por categoria e por ano
- `plano/plano_vazios_superior_rodada2.json.gz` — segunda etapa: as 84.165 chamadas pendentes da rodada 1
- `resultados/superior/` — segunda etapa: resultado da rodada 1 (vazios confirmados, erros, resumo)
- `.github/workflows/refazer_vazios_superior.yml` — segunda etapa: o workflow da reexecução
- `plano/vazios_indicadores_macros_e_micros.csv` — terceira etapa: os 672 vazios dos indicadores (sem `meta`)
- `resultados/indicadores/levantamento.md` — terceira etapa: o levantamento completo, por indicador e por ano
- `refazer_indicadores.py` — terceira etapa: a repescagem dos indicadores
- `plano/plano_vazios_indicadores.json` — terceira etapa: as 672 chamadas, com a URL de cada arquivo
- `.github/workflows/refazer_indicadores.yml` — terceira etapa: o workflow da repescagem
