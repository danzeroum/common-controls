# Exportação OSCAL Assessment Results

```bash
python ci/oscal_assessment_results.py \
  --bundle pse-evidence-bundle.json \          # pse evidence-bundle (pse-suite >= 0.21.0)
  --project-evidence project-evidence.json \   # opcional: evidência organizacional (source: project; schema project-evidence/v0.1, ADR-009)
  --laudo laudo.json \                         # opcional: carrega `alcance` e indeterminados do laudo
  --now-utc 2026-12-02T12:00:00Z \
  --output ar.json
```

Saída: JSON **OSCAL 1.1.3** (`assessment-results`), validada contra o esquema oficial **vendorizado**
(`schemas/vendor/`, com fonte, versão e SHA-256; sem rede). A saída é determinística (UUIDs v5) dado o mesmo conjunto de entradas.

Códigos de saída: `0` gerado · `1` gerado com bundle **bloqueado** (integridade/contrato/proveniência) · `2` erro de entrada.

## Mapeamento

| Origem | OSCAL |
|---|---|
| assertion da PSE | `observation` com método `TEST`, `collected` = `executed_at`, origem = componente `pse-suite` e props: versão, commit, `catalog_hash`, schema de origem, modo, capability, fingerprint, sujeito (repo, commit, tree, escopo) e hash canônico do bundle |
| artefato do projeto | `observation` com método `EXAMINE` |
| controle comum | `finding` (`target` = `objective-id` `CTRL-…`) |
| item de perfil `technical-partial` | `finding` que **nunca** é `satisfied` |

### Estados (o ponto central)
O OSCAL só tem `satisfied` / `not-satisfied` no alvo. Para não promover nada, o estado completo viaja em
`props` (`evaluation-state`, namespace `…/common-controls/ns/oscal`):

| `evaluation-state` | Regra | `target.status.state` |
|---|---|---|
| `satisfied` | **toda** evidência obrigatória `passed` e fresca; controle `active` | `satisfied` |
| `not_satisfied` | ≥1 evidência obrigatória `failed` | `not-satisfied` (`reason: fail`) |
| `partially_satisfied` | nenhuma falhou, ≥1 `passed`, ≥1 indeterminada | `not-satisfied` (`reason: other`) |
| `indeterminate` | nenhuma `passed`, nenhuma falhou (skipped/errored/not_assessed/ausente/vencida/planejada) | `not-satisfied` (`reason: other`) |
| `blocked` | bundle recusado (hash, versão/commit/`catalog_hash` fora do fixado, schema) | `not-satisfied` |

Itens de perfil: `technical-evidence-supports-pending-human-review` ou `technical-evidence-incomplete`; sempre `not-satisfied`
com `requires-human-review: true` — nem com todos os controles satisfeitos o item é "satisfeito".

`AUDITADO PARCIAL`, `FORA DE ALCANCE` e indeterminados do laudo (`--laudo`) aparecem em `result.props` e em **cada** finding de perfil
(`scope-limitation`). Perfis: itens com cobertura `none` não viram finding; a contagem fica em `result.props`
(`profile-items-without-technical-evidence`) e o detalhe nominal em `docs/generated/profile-coverage.md`.

## Buracos honestos
- `import-ap` é obrigatório no OSCAL e não existe plano de avaliação: `href` é declarado vazio (`#assessment-plan-not-provided`), não inventado.
- `not_applicable` (decisão do `project`) **não** é suportado ainda: um controle sem aplicabilidade sai `indeterminate`/`not-satisfied`.
- **Alcance (ADR-008):** o bundle pode trazer `scope_coverage` (AUDITADO PARCIAL → `partial`, FORA DE ALCANCE → `out_of_scope`); o OSCAL o lê sem `--laudo`. **Ausente = `scope-coverage: not-declared` (alcance desconhecido), nunca "completo".** `--laudo` continua aceito (deduplicado). A emissão pela pse-suite é opt-in (esquema antigo recusa o campo).
- O esquema OSCAL usa classes Unicode ECMAScript (`\p{L}`); o validador as traduz para `re` em tempo de validação (o arquivo vendorizado fica intacto).
- Não testei importação em ferramenta GRC real, só validação contra o JSON Schema oficial.
- Evidência de projeto é arquivo declarativo sem assinatura: quem a produz é o `project`.

## Evidência de projeto (ADR-009)

Formato: `schemas/project-evidence.schema.json` (`project-evidence/v0.1`). O documento só vale se o hash canônico conferir e o
`subject` (repositório + commit) for o mesmo do evidence-bundle; caso contrário toda a evidência de projeto é recusada e cada
exigência `source: project` sai `rejected`. `result.props.project-evidence-binding` diz `absent`, `legacy-unbound`, `bound` ou
`rejected`. `freshness_days` vale também para artefato de projeto, medido por `collected_at`.
