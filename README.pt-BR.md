# ExpiryRadar (pt-BR)

**Nunca mais perca um prazo de renovação.** O ExpiryRadar é um rastreador de
vencimentos local-first, em linha de comando, para tudo que expira: documentos,
certificados TLS, domínios, licenças de software, garantias, assinaturas e
contratos. Ele mostra o que já venceu, o que está para vencer e quanto tudo custa —
a partir de um único arquivo JSON na sua própria máquina. Sem conta, sem nuvem,
sem telemetria, zero dependências.

Versão **1.0.0** · Python 3.10+ · Licença MIT · Autor: Marcelo Sampaio Rego

## Instalação

```bash
pip install .
```

## Uso rápido

```bash
expiryradar add "Domínio exemplo.com" --expires 2027-01-15 --category domain --remind-days 45
expiryradar list     # lista ordenada por vencimento
expiryradar check    # alertas; sai com código 3 se algo estiver EXPIRED
expiryradar stats    # estatísticas em JSON
```

Estados possíveis: `EXPIRED` (vencido), `EXPIRING` (dentro da janela de lembrete do
item) e `OK`. A data de "hoje" pode ser fixada com `EXPIRYRADAR_TODAY=AAAA-MM-DD`
para demonstrações, cron e testes reproduzíveis.

## Segurança dos dados

- Escrita atômica (arquivo temporário + rename + fsync) e backup `.bak` a cada salvamento.
- Arquivo corrompido **nunca é sobrescrito**: o programa avisa e preserva o arquivo.
- Exportação CSV neutraliza injeção de fórmulas; HTML é escapado; importação é
  tudo-ou-nada (uma linha inválida aborta tudo).

## Testes

```bash
python3 -m unittest discover -s tests   # 52 testes
```

Documentação completa em inglês no [README.md](README.md) e matriz de testes em
[TESTES.md](TESTES.md).
