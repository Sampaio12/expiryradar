# Matriz de testes — ExpiryRadar 1.0.0

Execução: `python3 -m unittest discover -s tests` → **Ran 52 tests — OK (52/52 PASSOU)**.
Ambiente: Python 3.12.3, Linux, somente biblioteca padrão. Evidência adicional:
`docs/demo-output.txt` (execução real da demo) e instalação limpa em venv
(`pip install -e .` → `expiryradar --version` = `expiryradar 1.0.0`).

Legenda: PASSOU = comportamento observado igual ao esperado na execução acima.

## Modelo e validação (tests/test_expiryradar.py::ModelTests)

| ID | Funcionalidade | Esperado | Procedimento | Obtido | Status |
|---|---|---|---|---|---|
| T01 | Item válido com padrões | category=other, remind=30, cost=0.0 | criar Item mínimo | igual ao esperado | PASSOU |
| T02 | Nome vazio | ValidationError | Item(name="   ") | erro levantado | PASSOU |
| T03 | Nome >120 chars | ValidationError | nome com 121 chars | erro levantado | PASSOU |
| T04 | Data em formato errado | ValidationError | expires_on="01/06/2027" | erro levantado | PASSOU |
| T05 | Data impossível | ValidationError | 2026-02-29 (não bissexto) | erro levantado | PASSOU |
| T06 | Data bissexta real | aceita | parse_date("2028-02-29") | 2028-02-29 | PASSOU |
| T07 | Categoria inválida | ValidationError | category="banana" | erro levantado | PASSOU |
| T08 | Categoria normalizada | "domain" | category="DOMAIN" | "domain" | PASSOU |
| T09 | remind_days negativo | ValidationError | remind_days=-1 | erro levantado | PASSOU |
| T10 | remind_days >365 | ValidationError | remind_days=366 | erro levantado | PASSOU |
| T11 | Custo negativo | ValidationError | cost=-5 | erro levantado | PASSOU |
| T12 | Custo arredondado | 10.01 | cost=10.005 | 10.01 | PASSOU |
| T13 | Status EXPIRED | EXPIRED, -1d | expira 2026-12-30, hoje 2026-12-31 | EXPIRED/-1 | PASSOU |
| T14 | Status EXPIRING no limite | EXPIRING | faltam 30d, janela 30d | EXPIRING | PASSOU |
| T15 | Status OK fora da janela | OK | faltam 60d, janela 30d | OK | PASSOU |
| T16 | Vence hoje | EXPIRING, 0d | expires_on=hoje, janela 0 | EXPIRING/0 | PASSOU |
| T17 | Campo desconhecido no dict | ValidationError | from_dict com campo extra | erro levantado | PASSOU |
| T18 | Dict sem nome | ValidationError | from_dict sem "name" | erro levantado | PASSOU |
| T19 | Roundtrip to_dict/from_dict | dicts idênticos | serializar e reconstruir | idênticos | PASSOU |

## Serviço (ServiceTests)

| ID | Funcionalidade | Esperado | Procedimento | Obtido | Status |
|---|---|---|---|---|---|
| T20 | Adicionar e buscar | item recuperado por id | add + get | igual | PASSOU |
| T21 | Buscar id inexistente | NotFoundError | get("nope") | erro levantado | PASSOU |
| T22 | Lista ordenada por vencimento | ordem crescente de data | add fora de ordem + list | A antes de B | PASSOU |
| T23 | Filtros categoria/status | só itens correspondentes | list(category/status) | 1 item cada | PASSOU |
| T24 | Atualizar campos | nome/data novos, id igual | update | igual | PASSOU |
| T25 | Update com data inválida | ValidationError e dado intacto | update p/ 2027-13-01 | erro; original preservado | PASSOU |
| T26 | Remover | item some do store | remove + get | NotFoundError após | PASSOU |
| T27 | Remover inexistente | NotFoundError | remove("nope") | erro levantado | PASSOU |
| T28 | Arquivar/desarquivar | some da lista, volta ao desarquivar | archive/unarchive | igual | PASSOU |
| T29 | Busca por dono/notas | encontra, caixa-insensível | search("alice"), search("REGISTRAR") | 1 resultado | PASSOU |
| T30 | Busca vazia | ValidationError | search("  ") | erro levantado | PASSOU |
| T31 | Alertas | só EXPIRED+EXPIRING | 3 itens (old/soon/far) | [Old, Soon] | PASSOU |
| T32 | Estatísticas | totais por status/categoria/custo | stats c/ 3 itens | 1/1/1, custo 60.0 | PASSOU |
| T33 | due_between | só itens na janela; dias<0 rejeitado | janela 30d | [A]; erro p/ -1 | PASSOU |
| T34 | Import válido | 2 itens importados | import_items(2 linhas) | 2 | PASSOU |
| T35 | Import tudo-ou-nada | 0 itens após linha inválida | 1 linha boa + 1 ruim | erro; lista vazia | PASSOU |
| T36 | Import id duplicado | aborta sem alterar o store | id já existente | erro; 1 item mantido | PASSOU |

## Armazenamento (StorageTests)

| ID | Funcionalidade | Esperado | Procedimento | Obtido | Status |
|---|---|---|---|---|---|
| T37 | Arquivo ausente | lista vazia | load sem arquivo | [] | PASSOU |
| T38 | Save/load + backup .bak | 2 itens; .bak existe | save duas vezes | igual | PASSOU |
| T39 | Arquivo corrompido | StorageError e arquivo intacto | gravar "{broken" e load | erro; conteúdo preservado | PASSOU |
| T40 | Versão de schema errada | StorageError | version=99 | erro levantado | PASSOU |
| T41 | IDs duplicados no arquivo | StorageError | payload com id repetido | erro levantado | PASSOU |

## Exportadores (ExporterTests)

| ID | Funcionalidade | Esperado | Procedimento | Obtido | Status |
|---|---|---|---|---|---|
| T42 | Export JSON | lista c/ status calculado | to_json | 2 itens, EXPIRING | PASSOU |
| T43 | CSV anti-injeção de fórmula | "'=2+5 formula" | to_csv c/ nome "=2+5 formula" | prefixo ' presente | PASSOU |
| T44 | HTML escapado | &lt;script&gt;, sem script cru | to_html c/ payload XSS | escapado | PASSOU |
| T45 | Markdown escapa pipe | "a\\|b" | to_markdown c/ nome "a\|b" | escapado | PASSOU |

## CLI (CliTests)

| ID | Funcionalidade | Esperado | Procedimento | Obtido | Status |
|---|---|---|---|---|---|
| T46 | Fluxo add/list/check | exit 0; check=0 só c/ EXPIRING | comandos via main() | 0/0/0 | PASSOU |
| T47 | check com EXPIRED | exit 3 | add vencido + check | 3 | PASSOU |
| T48 | add com data inválida | exit 1 | --expires 2026-02-29 | 1 | PASSOU |
| T49 | show inexistente | exit 1 | show missing-id | 1 | PASSOU |
| T50 | Leituras repetidas | estáveis, exit 0 | list/list/stats seguidos | 0/0/0 | PASSOU |
| T51 | Export + import em outro arquivo | exit 0 e item visível | export --out; import; list | igual | PASSOU |
| T52 | EXPIRYRADAR_TODAY inválida | exit 1 com erro claro | env="31-12-2026" | 1 | PASSOU |

## Auditoria independente (sondagens fora da suíte)

| ID | Sondagem | Resultado |
|---|---|---|
| A01 | Demo real com 5 itens de exemplo (import/list/check/stats) | saída coerente; check exit=3 por haver 1 EXPIRED — `docs/demo-output.txt` |
| A02 | Instalação limpa em venv (`pip install -e .`) | console script responde `expiryradar 1.0.0` e lista a demo |
| A03 | Busca por segredos/TODO no código | grep sem credenciais, tokens, TODO ou FIXME |
| A04 | Consistência README × código | comandos, códigos de saída e variáveis conferidos contra `cli.py` |

## Limitações conhecidas (declaradas, não escondidas)

- Store single-user, sem lock para escrita concorrente de vários processos.
- Status calculado por dia civil (não por hora).
- Sem notificações ativas: o alerta acontece quando `check` é executado (ex.: via cron).
