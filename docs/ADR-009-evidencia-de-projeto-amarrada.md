# ADR-009 — Evidência de projeto com schema, amarrada ao sujeito do bundle e com frescor

- **Status:** proposed (aguarda revisão do dono)
- **Data:** 2026-12-02
- **Origem:** pedido do consumidor `danzeroum/project` (ADR-033 de lá, seção 6)

## Contexto
`ci/oscal_assessment_results.py --project-evidence` aceitava `{"project_evidence": [...]}` com três lacunas, medidas no código e
em `tests/test_oscal_ar.py`:
1. **sem schema** — o formato existia só no código e no teste;
2. **sem amarração ao sujeito** — nada impedia combinar evidência de projeto de um commit com o bundle técnico de outro;
3. **sem frescor** — `freshness_days` (já permitido pelo `control.schema.json` em qualquer exigência) só era aplicado a assertions.

## Decisão
1. **Schema `project-evidence/v0.1`** (`schemas/project-evidence.schema.json`): `schema_version`, `subject`
   (`repository`, `commit`, `scope_fingerprint` opcional), `project_evidence[]` (`artifact`, `validator`, `status`,
   `collected_at` obrigatório, `reason` e `source_sha256` opcionais) e `integrity.canonical_hash`. `additionalProperties: false`
   em todo nível: o documento não tem onde carregar valor de campo ou texto livre do artefato.
2. **Integridade:** as regras do ADR-002 aplicadas à **raiz** do documento (`ce.compute_project_evidence_hash`).
3. **Amarração:** documento versionado só vale se `subject.repository` e `subject.commit` forem os do evidence-bundle.
   Commit/repositório diferente, hash que não confere, documento fora do schema ou bundle fora do contrato ⇒ a evidência de
   projeto **inteira** é recusada (`rejected`): um documento adulterado não tem item confiável. Cada exigência de projeto sai
   `rejected` (indeterminada), e o AR diz o motivo em `result.props.project-evidence-rejected`.
4. **Frescor:** `freshness_days` passa a valer para `source: project`, medido por `collected_at`. Sem `collected_at` ⇒
   `expired` (idade não comprovável); data no futuro ⇒ `expired`. Nenhum controle do catálogo declara `freshness_days` em
   artefato de projeto hoje: o mecanismo entra sem mudar resultado; ligar prazos por controle é decisão posterior.
5. **Visibilidade:** `result.props.project-evidence-binding` ∈ {`absent`, `legacy-unbound`, `bound`, `rejected`}.

## Compatibilidade (decisão que o dono pode vetar)
- O **legado** (só `project_evidence`, sem `schema_version`) continua aceito e avaliado como antes, mas sai `legacy-unbound` —
  nunca `bound`. Removê-lo é uma decisão futura, depois que os consumidores migrarem.
- Nenhum resultado existente muda: todos os testes de `test_oscal_ar.py` seguem verdes sem alteração.

## Fora desta decisão (buracos honestos)
- O validador (`*_schema`) continua sendo um **nome**: o common-controls não verifica o que o projeto implementou por trás dele.
- `scope_fingerprint` do sujeito é registrado, mas não comparado (o bundle carrega o do alvo; o do projeto pode diferir por
  construção). Comparar exigiria definir de quem é o fingerprint.
