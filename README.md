# common-controls

Catálogo versionado de controles técnicos reutilizáveis para o ecossistema de assurance `danzeroum`.

Este repositório não implementa scanners, não executa suites e não reproduz texto integral de normas ISO. Ele define controles verificáveis e os requisitos de evidência que permitem avaliá-los.

## Responsabilidades

- Define controles técnicos reutilizáveis, como `CTRL-DEP-001`.
- Define quais asserções, artefatos e revisões são necessários para satisfazer um controle.
- Mapeia identificadores estáveis de asserções emitidas por suites para requisitos de evidência.
- Publica schemas para validação determinística do catálogo.

## Fora de escopo

- Executar análise estática, DAST, carga ou descoberta ativa.
- Decidir aplicabilidade de uma norma ISO a um projeto.
- Aceitar risco, aprovar exceções ou declarar certificação.
- Acoplar-se ao código interno de `pse-suite`, `qa-suite` ou `project`.

## Arquitetura

```text
suite assertion -> common control -> ISO profile -> project adoption
```

Suites emitem fatos técnicos por IDs próprios, por exemplo `PSE-DEP-INVENTORY-MATCH`. Este catálogo traduz esses fatos em requisitos de evidência de controles. Perfis ISO externos vinculam controles a requisitos normativos. O repositório `project` resolve escopo, risco, exceções e decisão final.

## Primeiro controle

`CTRL-DEP-001` estabelece governança de dependências e vulnerabilidades. Ele exige prova positiva de inventário consistente, varredura de vulnerabilidades e inventário local validado no projeto consumidor.

## Controles sobre a pse-suite 0.21.0

Além do `CTRL-DEP-001`, o catálogo tem 19 controles (`CTRL-INV-001` … `CTRL-DEV-001`) que agrupam os
58 checks da pse-suite 0.21.0 (cada check em exatamente um controle) e, onde o fato é organizacional,
exigem artefatos do projeto (`source: project`). Um check é um **fato técnico**: nenhum controle daqui é
requisito normativo, e `passed` num check não é conformidade. Veja `docs/ADR-005-pse-021-common-controls.md`
e `docs/generated/control-coverage.md`.

## OSCAL

`ci/oscal_assessment_results.py` converte o evidence-bundle da pse-suite (+ evidência do projeto) em **OSCAL
Assessment Results 1.1.3**, validado contra o esquema oficial vendorizado. Ver `docs/OSCAL_ASSESSMENT_RESULTS.md`.

## Conector piloto (GRC)

`ci/ciso_assistant_connector.py --dry-run` gera o **plano** de requisições para o CISO Assistant a partir do OSCAL AR
(sem rede, sem credencial, sem escrita). Decisão e comparação de destinos: `docs/ADR-006-grc-connector-pilot.md`.

## Cadeia ponta a ponta

`ci/e2e_chain.py` (job `e2e-chain` do CI) instala a pse-suite **no commit fixado pelo catálogo** (nunca `main`) e roda
`pse` → `pse evidence-bundle` → OSCAL AR → conector CISO `--dry-run`, conferindo: OSCAL válido, nenhum controle `blocked`
para a versão fixada, bundle de versão não fixada **bloqueado**, plano com 0 escritas. Ver ADR-007.

## Convenções de segurança

- Ausência, erro, expiração ou incompatibilidade de evidência resulta em `not_satisfied`.
- `passed` é o único estado automatizado que satisfaz uma exigência obrigatória.
- Exceções pertencem ao projeto consumidor e devem ter risco, responsável, aprovador, prazo e controles compensatórios.
- Releases consumidoras devem fixar este catálogo por commit SHA imutável.
