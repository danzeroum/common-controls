# ADR-005 — 19 controles comuns sobre a pse-suite 0.21.0

- **Status:** proposed (aguarda revisão do dono)
- **Data:** 2026-12-01

## Contexto
A pse-suite 0.21.0 emite 58 checks, cada um com `capability` estável no catálogo da suíte.
Até aqui o catálogo tinha um controle (`CTRL-DEP-001`, `planned`) preso ao manifesto v0.3.0 (30 checks).

## Decisão
1. Novo manifesto `suites/pse-suite/v0.21.0.yaml` (58 capabilities). O de v0.3.0 fica como histórico.
2. `mappings/pse-suite.yaml` passa a apontar para 0.21.0 e declara os 58 checks como `implemented`.
   `PSE-DEP-*` seguem `planned` (o adaptador não os emite); `CTRL-DEP-001` segue `planned`.
3. 19 controles novos (`CTRL-INV-001` … `CTRL-DEV-001`). Cada um exige `all_of` = checks da PSE
   (`expected_status: passed`) + artefatos do projeto (`source: project`) onde o fato é organizacional.
   Todos os 58 checks aparecem em exatamente um controle.
4. `lifecycle: active` só quando todas as assertions exigidas são `implemented` (validador já cobra).

## Honestidade
- Um check é **fato técnico**. Nenhum destes controles é requisito normativo; a ligação a ISO/NIST
  vive nos perfis (`profiles/`) e é sempre `technical-partial` com revisão humana.
- `release_verified: true` no manifesto 0.21.0 significa commit + versão + `catalog_hash` coerentes,
  verificados **por commit**. Não há tag pública `v0.21.0` (decisão do dono); se o merge do PR da
  pse-suite for squash, o SHA muda e o manifesto deve ser re-fixado.
- Os validadores nomeados nos artefatos de projeto (`ropa_approved_schema`, …) **não existem ainda**
  no `project`: são o contrato do que o projeto deve fornecer. Até lá, o controle não é avaliável como `satisfied`.
- `freshness_days: 30` nos checks é escolha de política minha (o DEP usa 7); revise.
- Estados "AUDITADO PARCIAL" e "FORA DE ALCANCE" existem no laudo (`alcance`), **não** no
  evidence-bundle v1-draft (só passed/failed/skipped/errored/not_assessed). Ver README dos perfis:
  é um buraco do contrato, não resolvido aqui.

## Agrupamentos que mereceriam revisão
- `E-00` (guarda de escopo) em `CTRL-ADM-001`: sem decisão automatizada o check sai `skipped`
  (pack fora de escopo) → o controle fica `not_satisfied`, quando o correto é `not_applicable`.
  Aplicabilidade é do `project`; o catálogo não decide.
- `P-17` (filtro sensível em busca) em `CTRL-AIE-001`: é não discriminação em API, não IA.
- `P-15` (feature de treino sem finalidade) em `CTRL-AIS-001`: poderia estar em `CTRL-BAS-001`.
- `S-12` (ontologia x-ethics no contrato) em `CTRL-INV-001`: é transparência declarativa.
Mantive os agrupamentos pedidos; a ressalva fica registrada aqui.
