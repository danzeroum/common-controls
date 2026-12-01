# ADR-006 — Conector piloto de GRC (desenho + modo simulado)

- **Status:** proposed (aguarda revisão do dono)
- **Data:** 2026-12-01
- **Escopo desta fase:** desenho e `--dry-run` para um único destino. **Nenhuma escrita em instância, nenhuma credencial.**

## Contexto
Os achados da pse-suite chegam, rastreáveis, a controles comuns (Fase 3), perfis (Fase 4) e OSCAL AR (Fase 5).
Falta o último passo: levar isso a uma ferramenta de GRC onde o auditor trabalha. Comparei quatro destinos
**só com o que li em documentação oficial** (URL ao lado). O que não consegui confirmar está marcado.

## Comparação

| | CISO Assistant | OneTrust | Vanta | Drata |
|---|---|---|---|---|
| Custo/acesso | **Community: open source, gratuito, só self-hosted**; PRO comercial ([editions](https://intuitem.gitbook.io/ciso-assistant/introduction/editions)) | Comercial. Módulos/planos exigidos: **não confirmado** | Comercial. Planos: **não confirmado** | Comercial. "402 você precisa fazer upgrade do plano" existe na referência da API ([ref. v2](https://developers.drata.com/openapi/reference/v2/overview/)); **que Custom Connections exija Advanced/Enterprise NÃO foi confirmado** nas páginas que li |
| Modelo | **Applied controls** + **Evidence** (uma evidência prova vários controles/requisitos; revisões versionadas) ([evidence](https://intuitem.gitbook.io/ciso-assistant/concepts/compliance/evidence), [applied controls](https://intuitem.gitbook.io/ciso-assistant/concepts/operations/applied-controls)) | API "Tech Risk & Compliance – IT Risk Management": **Create Control** ([addcontrolusingpost](https://developer.onetrust.com/onetrust/reference/addcontrolusingpost)) | **Recursos** empurrados por API (`PUT https://api.vanta.com/v1/resources/...`), em integração **privada, push-based** ([quickstart](https://developer.vanta.com/docs/quickstart/build-private-integration)) | **Custom Connections**: `POST https://public-api.drata.com/public/v2/custom-connections`; registros em `/custom-connections/{id}/resources/{rid}/records`, upload direto ou por sessão ([recipe](https://developers.drata.com/developer-portal/v2/recipes/custom-connections/)) |
| Anexo/evidência → controle | Nativo: Evidence ↔ applied control / requirement assessment (confirmado **na API da instância**, ver abaixo) | **Confirmado**: `POST /api/controls/v1/control-implementations/{guid}/attachments` ("Attach Files to Control Implementation"; o arquivo antes sobe pela API Upload File) ([ref.](https://developer.onetrust.com/onetrust/reference/addattachmentstoimplementationusingpost)). A ligação é anexo → **control implementation**, não direto ao controle da biblioteca | Dados viram evidência por um **Custom Test** criado **no painel** (Tests → + Create custom test), imutável após criado, **só em integrações privadas**; mapear o teste aos controles é manual ([tests](https://developer.vanta.com/docs/concepts/tests)). Recurso custom também é definido no painel | Registros empurrados são "usados como evidência de conformidade"; o desenho dos esquemas é do cliente (CUSTOM) |
| Autenticação | PAT (`Authorization: Token …`) e service accounts OAuth2; **a API é restrita por lista de IPs** ([API](https://intuitem.gitbook.io/ciso-assistant/ai-and-integrations/api)) | OAuth 2.0 ([scopes](https://developer.onetrust.com/onetrust/reference/oauth-20-scopes)) | OAuth `client_credentials`; criar app exige papel **Admin** | Chave de API / OAuth (não detalhado aqui) |
| Fricção p/ o piloto | Baixa: sobe em Docker local, API inspecionável | Alta: contrato + tenant | Média: tenant + Admin + passos manuais no painel | Média/alta: tenant; elegibilidade do plano a confirmar |

## Decisão (recomendação)
1. **CISO Assistant como primeiro destino** — único que dá para rodar e inspecionar sem cliente pagante, e cujo modelo
   (applied control + evidência com revisão) casa com "controle comum + evidência técnica parcial + revisão humana".
2. **OneTrust, Vanta e Drata só quando houver cliente que pague** o tenant e a integração. Não há como validar nada deles sem acesso.
3. Implementar **apenas `--dry-run`** (`ci/ciso_assistant_connector.py`): lê o OSCAL AR e gera o **plano** de requisições.
   O módulo não tem código de rede nem lê credencial.

## O que o dry-run faz
Para cada controle comum: 1 `POST /api/applied-controls/`, 1 `POST /api/evidences/` e 1 `POST /api/evidence-revisions/`
(+ um `GET /api/folders/` para resolver o domínio). Regras:
- **O conector não declara nada implementado**: o `status` do applied control **não é enviado**; o estado técnico
  (`satisfied/partially_satisfied/not_satisfied/indeterminate/blocked`) vai na descrição.
- Evidência entra **`in_review`** e a revisão **`pending`**; `approved`/`active` são proibidos (o conferidor reprova).
- Itens de perfil (ISO/NIST/LGPD/OWASP) **não são escritos**: ligar a requisito exige resolver o requirement assessment na instância
  e revisão humana; ficam em `deferred_profile_items`.

## Conferência na API da própria instância
Subi `ghcr.io/intuitem/ciso-assistant-community/backend:latest` (digest `sha256:fdc17e6f…`) em Docker local com `DJANGO_DEBUG=True`
e li `GET /api/schema/?format=json` (**API v4.3.5**). Confirmei: `POST` em `/api/applied-controls/`, `/api/evidences/`, `/api/evidence-revisions/`,
`GET /api/folders/`; campos de `AppliedControlWrite` (`name`, `ref_id`, `description`, `folder`, `status`, …), `EvidenceWrite`
(`applied_controls`, `status` ∈ draft/missing/in_review/approved/rejected/expired, …) e `EvidenceRevisionWrite` (`evidence`, `review_status` ∈ pending/approved/rejected, …).
Um subconjunto podado (11 KB, com proveniência) está em `ci/grc/ciso_assistant_api_subset.json`; **todo plano é checado contra ele** e não é emitido se divergir.
A instância era descartável e nada foi escrito nela; as credenciais locais ficaram fora do repositório.

## Buracos honestos / não confirmado
- O **upload do anexo** (revisão multipart vs. `/api/evidences/{id}/upload/`) **não foi exercitado** contra a instância: confirmei só endpoint e campos.
- `latest` muda: a conferência vale para a v4.3.5; reconferir a cada upgrade (o subconjunto carrega a versão).
- Não confirmei planos/preços de OneTrust, Vanta e Drata, nem a exigência Advanced/Enterprise do Drata.
- Resolução de requisitos (ISO/NIST → requirement assessment) e `not_applicable` ficam para uma fase com autorização.
- A API do CISO Assistant exige IP na lista permitida e PAT; isso é configuração da instância do cliente.

## Depende do dono
Autorização para escrever em qualquer instância real; qual instância (e quem guarda o PAT); decisão de compra/contrato para os destinos comerciais.
