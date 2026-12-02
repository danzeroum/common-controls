# ADR-007 — O catálogo aceita uma lista explícita de versões verificadas da suíte

- **Status:** proposed (aguarda revisão do dono)
- **Data:** 2026-12-02

## Contexto
O catálogo fixava uma só versão da pse-suite (0.21.0@91a937f). Quando a `main` da pse foi a 0.22.0, todo bundle atual saiu
`BLOQUEADO` (`provenance_invalid`) e os 20 controles viraram `blocked`. A fixação estrita é correta (invariante 5: CI estrito só usa
versão/commit fixados), mas **uma** versão única obriga a re-fixar a cada release e deixa consumidores em versões anteriores sem avaliação.

## Opções
1. **Uma versão fixada.** Simples; todo release da suíte quebra o catálogo até alguém re-fixar; impede janela de migração.
2. **Lista explícita de versões verificadas** (recomendada). Cada versão com manifesto próprio (commit + `catalog_hash` + capabilities),
   verificada por inspeção do commit. Versão fora da lista continua `BLOQUEADA`.
3. Faixa semver (`>=0.21`). **Rejeitada**: aceitaria versões nunca verificadas — viola a invariante 5.

## Decisão
Opção 2. `mappings/pse-suite.yaml` ganha `accepted_suite_versions` (schema `suite-mapping`), com `suite_version` = versão corrente.
- Cada versão aceita precisa de `suites/pse-suite/v<versão>.yaml` com `release_verified: true`.
- O validador (`validate_suite_compatibility`) exige: manifesto presente, verificado, e **todas** as assertions `implemented` do mapping
  presentes e com a **mesma capability** (`ACCEPTED-VERSION-*`); a versão corrente tem de estar na lista.
- Na exportação OSCAL, o bundle é comparado ao manifesto **da sua própria versão**: versão fora da lista → bloqueado; versão listada com
  commit ou `catalog_hash` diferente do fixado para ela → bloqueado.
- Lista atual: `0.21.0@91a937f`, `0.22.0@a98220b`, `0.22.1@786f1d8`. As três têm o mesmo `catalog_hash`.

## Honestidade
- `release_verified: true` é por **commit**; não há tag pública. 0.22.1 aponta para o head do PR da pse-suite (ainda não mergeado); **se o merge for squash o SHA muda e o manifesto deve ser re-fixado**. Quando o dono publicar tag, fixe o commit da tag.
- Bundles da 0.21.0 e 0.22.0 **não** conseguem passar na verificação de integridade: o adaptador dessas versões gerava hash canônico fora do ADR-002 (corrigido na 0.22.1). Elas ficam na lista porque a *suíte* foi verificada; o bloqueio por hash é uma barreira independente e correta.
- Remover versões antigas da lista é a forma de encerrar o suporte; não há expiração automática.

## Consequências
Um release novo da suíte exige: manifesto novo + entrada na lista + PR (revisão humana). Nada é aceito por padrão.
