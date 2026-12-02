# ADR-008 — `scope_coverage`: alcance da suíte dentro do evidence-bundle

- **Status:** proposed (aguarda revisão do dono)
- **Data:** 2026-12-02

## Contexto
Os estados **AUDITADO PARCIAL** e **FORA DE ALCANCE** existem no `laudo-pse-1.0` (`alcance`), mas o `evidence-bundle/v1-draft`
só tem `passed/failed/skipped/errored/not_assessed/not_applicable`. O perfil exige que esses estados sobrevivam até o item
normativo; o OSCAL só os recebia por uma entrada **à parte** (`--laudo`), fora do hash canônico e dependente de alguém lembrar
de passá-la. Sem ela, "nenhum achado" em Rust ou Go era indistinguível de "olhei e está limpo".

## Decisão
Extensão **aditiva e opcional** do bundle (dentro de `evidence_bundle`, ao lado de `assertions`):

```yaml
scope_coverage:
  version: "1"
  partial:      [{kind: language, name: Rust, files: 3}]   # AUDITADO PARCIAL
  out_of_scope: [{kind: language, name: Go,   files: 7}]   # FORA DE ALCANCE
```
- `name`: padrão `^[A-Za-z0-9+#.\- ]{1,40}$` (nunca caminho); `files` ≥ 1 (nunca a lista de arquivos); `kind` só `language` nesta versão.
- **Ausente = alcance NÃO declarado (desconhecido)**, jamais "completo". **Presente e vazio** = a suíte declara não ter limite de linguagem.
- Coberto pelo `canonical_hash`: esconder o limite depois de gerado invalida o bundle.
- A versão do campo é a sua (`version: "1"`); `schema_version` do bundle continua `evidence-bundle/v1-draft`.
- OSCAL: lê o campo e emite `scope-limitation` no resultado e em cada item de perfil; `result.props.scope-coverage` diz a origem
  (`bundle`, `laudo`, `bundle+laudo` ou **`not-declared`**). `--laudo` segue funcionando e é deduplicado.

## Compatibilidade (decisão que o dono pode vetar)
- **Bundles antigos continuam válidos** no esquema novo (o campo não é obrigatório) — testado contra todas as fixtures válidas.
- **Bundle novo com o campo é recusado por um validador do esquema ANTIGO** (`additionalProperties: false`). Por isso o produtor
  é **opt-in** (`pse evidence-bundle --include-scope-coverage`): só se liga depois que o consumidor aceita o campo.
  Isso é aditivo no sentido de leitura (consumidor novo lê tudo), não de escrita (produtor novo → consumidor antigo).
- Não há mudança incompatível em campo existente; por isso não parei para pedir decisão. Se você considera "produtor novo
  quebra consumidor antigo" incompatível, mantenha o opt-in desligado até migrar todos os consumidores.

## Fora desta decisão (buracos honestos)
- Só `kind: language`. Alcance por diretório ou por check exigiria nova `version`.
- O contrato `assurance-contract` (repositório não criado) segue sem existir; a extensão vive aqui, como o resto do draft.
- A cópia do subesquema na pse-suite é verificada por fixture congelada, não por validação cruzada em tempo de teste.
