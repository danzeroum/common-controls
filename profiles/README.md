# profiles/ — área de staging dos perfis de tradução

Tradução **fato (check da pse-suite) → controle comum → item de um referencial**. É staging: perfis
próprios em repositórios separados (ex.: `iso-27001-profile`) só com autorização do dono.

| Perfil | Referencial | Universo |
|---|---|---|
| `iso-27001-2022` | ISO/IEC 27001:2022 Anexo A (numeração da 27002:2022) | 93 itens, enumerados |
| `iso-27701-2025` | ISO/IEC 27701:2025 Anexo A — **numeração do projeto ABNT em consulta nacional; conferir na versão publicada** | 78 itens (A.1 31, A.2 18, A.3 29), **não enumerados** |
| `nist-privacy-framework-1.0` | NIST Privacy Framework 1.0, categorias | 18, enumeradas |
| `nist-csf-2.0` | NIST CSF 2.0, categorias | 22, enumeradas |
| `owasp` | API Top 10 (2023), Top 10 (2021), LLM Top 10 (v1.1 — ver nota) | 30, enumerados; só os citados em `base_legal` têm vínculo |
| `lgpd` | LGPD, artigos já presentes em `base_legal` | só os citados (universo não enumerado) |

## Regras (inegociáveis)
1. Cada item: `coverage` ∈ {`technical-partial`, `none`} e `requires_human_review: true`. **Nunca** há "satisfeito/conforme".
2. Um check **nunca** satisfaz sozinho um controle normativo. Evidência organizacional (política, DPA, RIPD,
   treinamento) vem do projeto (`source: project`) — está nos controles comuns, não aqui.
3. Ausência de achado ≠ conformidade. Só `passed` satisfaz; errored, skipped, not_assessed, **AUDITADO PARCIAL**
   e **FORA DE ALCANCE** precisam sobreviver até o item (campo `assessment_policy`, validado por schema).
4. Sem texto de norma: só ID e título curto em redação própria (`null` quando não verificado).
5. Nenhum percentual é apresentado como conformidade.

## Fluxo
```bash
# editar profiles/_source/ (sugestão do analista, universos) → regenerar
python ci/generate_profiles.py
python ci/generate_profile_coverage.py
python ci/validate_profiles.py
```
Os `profiles/*.yaml` e `docs/generated/profile-coverage.md` são gerados; o CI roda os `--check`.

## Origem dos dados
- ISO 27001/27701 e NIST PF/CSF: **sugestão de analista**, a revisar (`_source/analyst-suggestion.yaml`).
- LGPD e OWASP: extraídos de `base_legal` do catálogo da pse-suite (commit fixado em `_source`). Isto não
  acopla o repositório ao código da suíte: é um instantâneo com procedência.
- Títulos: redação própria, **não verificados** contra as normas.

## Buracos honestos
- O universo da 27701:2025 não foi fornecido: só dá para dizer *quantos* itens não têm evidência técnica
  (A.1: 5, A.2: 18, A.3: 17), não *quais*. Para listá-los nominalmente, forneça os 78 IDs e preencha `items`
  em `_source/universe-iso-27701-2025.yaml` com `enumerated: true`.
- O contrato `evidence-bundle/v1-draft` só tem passed/failed/skipped/errored/not_assessed: AUDITADO PARCIAL e
  FORA DE ALCANCE existem no `laudo-pse-1.0` (`alcance`) mas não chegam ao bundle. O perfil exige que sobrevivam;
  o transporte ainda precisa ser definido (ver Fase 5).
- LGPD: o catálogo cita `Art. 7 V` em P-13 (consentimento pré-marcado); inciso V é execução de contrato.
  Reproduzido como citado — vale revisar o catálogo da suíte. O LLM Top 10 do catálogo usa a numeração v1.1.
