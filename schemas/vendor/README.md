# Esquemas externos vendorizados

Copiados **sem alteração**, para que validação e testes rodem **sem rede**.

| Arquivo | Fonte | Versão |
|---|---|---|
| `oscal_assessment-results_schema-1.1.3.json` | https://github.com/usnistgov/OSCAL/releases/download/v1.1.3/oscal_assessment-results_schema.json (asset da release v1.1.3, obtido em 2026-12-01) | OSCAL 1.1.3, modelo Assessment Results (JSON Schema draft-07, `$id` `http://csrc.nist.gov/ns/oscal/1.1.3/oscal-ar-schema.json`) |

`SHA256SUMS` guarda o hash; `tests/test_oscal_ar.py` o confere (alterar o esquema reprova).
Atualizar = baixar de novo da release, registrar nova versão aqui e rodar os testes.
