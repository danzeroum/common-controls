# Cobertura por perfil — relatório gerado

> **Gerado** por `ci/generate_profile_coverage.py`. Nunca editar à mão.
> Versão do gerador: 0.1.0

**Leia assim.** *Tocado* = há ao menos um controle comum cuja evidência técnica (checks da pse-suite) se relaciona com o item, segundo uma sugestão de analista **a revisar**. Isso **não** é item satisfeito, **não** é conformidade e **não** é certificação. Todo vínculo é `technical-partial` e exige revisão humana; evidência organizacional (política, DPA, RIPD, treinamento) vem do projeto (`source: project`). Ausência de achado não é conformidade: só `passed` satisfaz, e os estados AUDITADO PARCIAL, FORA DE ALCANCE e indeterminado precisam chegar ao perfil como estão. Nenhum percentual é apresentado.

## iso-27001-2022

*ISO/IEC 27001:2022 — Anexo A (controles de referencia, numeracao da ISO/IEC 27002:2022)*

- Universo: 93 itens (enumerado).
- Tocados: **32 de 93**; sem evidência técnica: **61**.

| Seção | Tocados | Universo |
|---|---:|---:|
| 5 Organizacionais | 16 | 37 |
| 6 Pessoas | 0 | 8 |
| 7 Físicos | 0 | 14 |
| 8 Tecnológicos | 16 | 34 |

**Sem evidência técnica (nominal):**

`5.1` Políticas de segurança, `5.2` Papéis e responsabilidades, `5.3` Segregação de funções, `5.4` Responsabilidades da direção, `5.5` Contato com autoridades, `5.6` Contato com grupos especializados, `5.7` Inteligência de ameaças, `5.8` Segurança em projetos, `5.10` Uso aceitável de ativos, `5.11` Devolução de ativos, `5.16` Gestão de identidades, `5.22` Monitoramento de serviços de fornecedores, `5.24` Planejamento de gestão de incidentes, `5.25` Avaliação de eventos, `5.26` Resposta a incidentes, `5.27` Aprendizado com incidentes, `5.28` Coleta de evidências, `5.32` Propriedade intelectual, `5.33` Proteção de registros, `5.35` Revisão independente, `5.36` Conformidade com políticas, `6.1` Verificação de candidatos, `6.2` Termos de contratação, `6.3` Conscientização e treinamento, `6.4` Processo disciplinar, `6.5` Responsabilidades após desligamento, `6.6` Acordos de confidencialidade, `6.7` Trabalho remoto, `6.8` Notificação de eventos, `7.1` Perímetros físicos, `7.2` Entrada física, `7.3` Proteção de escritórios e salas, `7.4` Monitoramento físico, `7.5` Proteção contra ameaças físicas, `7.6` Trabalho em áreas seguras, `7.7` Mesa e tela limpas, `7.8` Posicionamento de equipamentos, `7.9` Ativos fora das instalações, `7.10` Mídias de armazenamento, `7.11` Utilidades de suporte, `7.12` Cabeamento, `7.13` Manutenção de equipamentos, `7.14` Descarte seguro de equipamentos, `8.1` Dispositivos de usuário final, `8.7` Proteção contra malware, `8.8` Gestão de vulnerabilidades técnicas, `8.13` Cópias de segurança, `8.14` Redundância, `8.16` Monitoramento de atividades, `8.17` Sincronização de relógios, `8.18` Utilitários privilegiados, `8.19` Instalação de software, `8.20` Segurança de redes, `8.21` Segurança de serviços de rede, `8.22` Segregação de redes, `8.23` Filtragem web, `8.25` Ciclo de vida de desenvolvimento seguro, `8.27` Arquitetura de sistemas segura, `8.29` Testes de segurança, `8.32` Gestão de mudanças, `8.34` Proteção em testes de auditoria

<details><summary>Itens tocados → controles comuns (via checks)</summary>

| Item | Controles comuns | Via checks |
|---|---|---|
| `5.9` | CTRL-INV-001 | P-04, P-16, E-08 |
| `5.12` | CTRL-INV-001 | P-04, P-16, S-12 |
| `5.13` | CTRL-INV-001 | S-12 |
| `5.14` | CTRL-AIS-001, CTRL-APP-001, CTRL-MIN-001, CTRL-XFR-001 | P-23, S-05, S-08, S-16, E-11 |
| `5.15` | CTRL-ACC-001 | S-01 |
| `5.17` | CTRL-SEC-001 | S-06, S-09, S-20 |
| `5.18` | CTRL-ACC-001 | S-15 |
| `5.19` | CTRL-TPR-001 | S-04, S-18 |
| `5.20` | CTRL-AIS-001, CTRL-TPR-001 | S-04, E-11 |
| `5.21` | CTRL-TPR-001 | S-04, S-18, E-13 |
| `5.23` | CTRL-XFR-001 | S-16 |
| `5.29` | CTRL-AIE-001 | E-09 |
| `5.30` | CTRL-AIE-001 | E-09 |
| `5.31` | CTRL-BAS-001, CTRL-XFR-001 | P-08, S-08 |
| `5.34` | CTRL-ADM-001, CTRL-AIE-001, CTRL-AIS-001, CTRL-BAS-001, CTRL-CON-001, CTRL-FIN-001, CTRL-MIN-001, CTRL-TIT-001 | P-05, P-07, P-08, P-10, P-13, P-15, P-17, P-22, S-07, S-22, E-00, E-01, E-03, E-04, E-05, E-06, E-10 |
| `5.37` | CTRL-AIE-001 | E-07 |
| `8.2` | CTRL-ACC-001 | S-15 |
| `8.3` | CTRL-ACC-001 | P-11, S-01, S-15 |
| `8.4` | CTRL-APP-001 | S-21 |
| `8.5` | CTRL-SEC-001 | S-09, S-17 |
| `8.6` | CTRL-APP-001 | S-02 |
| `8.9` | CTRL-APP-001 | S-13, S-19, S-21 |
| `8.10` | CTRL-RET-001 | P-02, P-03, P-19 |
| `8.11` | CTRL-AIS-001, CTRL-ANO-001, CTRL-CRY-001, CTRL-DEV-001, CTRL-LOG-001 | P-01, P-06, P-09, P-20, S-14, E-11, E-12 |
| `8.12` | CTRL-AIS-001, CTRL-APP-001, CTRL-LOG-001, CTRL-MIN-001, CTRL-SEC-001 | P-14, P-23, P-24, S-02, S-03, S-05, S-20, E-11 |
| `8.15` | CTRL-ADM-001, CTRL-FIN-001, CTRL-LOG-001 | P-01, S-07, E-02 |
| `8.24` | CTRL-ANO-001, CTRL-CRY-001, CTRL-RET-001 | P-06, P-18, P-19, P-20 |
| `8.26` | CTRL-ACC-001, CTRL-AIS-001, CTRL-APP-001, CTRL-INV-001, CTRL-MIN-001, CTRL-SEC-001 | P-05, P-11, P-14, S-01, S-02, S-10, S-12, S-17, S-19 |
| `8.28` | CTRL-AIS-001, CTRL-APP-001, CTRL-LOG-001, CTRL-SEC-001 | S-03, S-06, S-10, S-11, S-13 |
| `8.30` | CTRL-TPR-001 | E-13 |
| `8.31` | CTRL-DEV-001 | S-14 |
| `8.33` | CTRL-DEV-001 | S-14 |

</details>

## iso-27701-2025

*ISO/IEC 27701:2025 — Anexo A (numeracao do projeto ABNT em consulta nacional; conferir na versao publicada)*

- Universo declarado: 78 itens (A.1: 31, A.2: 18, A.3: 29); **não enumerado** neste repositório.
- Tocados: **38 de 78**.

| Seção | Tocados | Universo | Sem evidência técnica (contagem) |
|---|---:|---:|---:|
| A.1 | 26 | 31 | 5 |
| A.2 | 0 | 18 | 18 |
| A.3 | 12 | 29 | 17 |

**Sem evidência técnica (nominal):** _indisponível_ — O universo (IDs e titulos de todos os 78 itens) NAO foi fornecido nem verificado. So os itens citados na sugestao do analista existem aqui, sem titulo. Os demais ficam como contagem, nao como lista nominal.

<details><summary>Itens tocados → controles comuns (via checks)</summary>

| Item | Controles comuns | Via checks |
|---|---|---|
| `A.1.2.2` | CTRL-AIS-001, CTRL-BAS-001, CTRL-FIN-001, CTRL-INV-001 | P-04, P-15, S-07, S-22 |
| `A.1.2.3` | CTRL-AIS-001, CTRL-BAS-001, CTRL-INV-001 | P-04, P-08, P-15, S-22 |
| `A.1.2.4` | CTRL-CON-001 | P-07, P-13 |
| `A.1.2.5` | CTRL-CON-001 | P-07, P-13, P-22 |
| `A.1.2.6` | CTRL-AIE-001 | P-17, E-05, E-06, E-07 |
| `A.1.2.7` | CTRL-AIS-001, CTRL-TPR-001 | S-04, E-11 |
| `A.1.2.9` | CTRL-ADM-001, CTRL-AIE-001, CTRL-INV-001 | P-04, P-16, E-02, E-07, E-08 |
| `A.1.3.4` | CTRL-ADM-001, CTRL-CON-001 | P-22, E-01 |
| `A.1.3.5` | CTRL-CON-001 | P-07 |
| `A.1.3.6` | CTRL-ADM-001 | E-03 |
| `A.1.3.7` | CTRL-RET-001 | P-03, P-19 |
| `A.1.3.9` | CTRL-TIT-001 | P-10 |
| `A.1.3.10` | CTRL-ADM-001, CTRL-TIT-001 | P-10, E-03 |
| `A.1.3.11` | CTRL-ADM-001 | E-00, E-01, E-02, E-03, E-04 |
| `A.1.4.2` | CTRL-AIS-001, CTRL-MIN-001 | P-05, P-24, E-11 |
| `A.1.4.3` | CTRL-AIE-001, CTRL-AIS-001, CTRL-FIN-001 | P-15, P-17, S-07, E-05 |
| `A.1.4.4` | CTRL-AIE-001 | E-06, E-10 |
| `A.1.4.5` | CTRL-MIN-001 | P-05, P-24 |
| `A.1.4.6` | CTRL-ANO-001 | P-09, P-20, E-12 |
| `A.1.4.8` | CTRL-INV-001, CTRL-RET-001 | P-02, P-16 |
| `A.1.4.9` | CTRL-RET-001 | P-02, P-03, P-19 |
| `A.1.4.10` | CTRL-AIS-001, CTRL-APP-001, CTRL-MIN-001 | P-23, S-05, E-11 |
| `A.1.5.2` | CTRL-XFR-001 | S-08, S-16 |
| `A.1.5.3` | CTRL-XFR-001 | S-08, S-16 |
| `A.1.5.4` | CTRL-XFR-001 | S-08 |
| `A.1.5.5` | CTRL-INV-001, CTRL-TPR-001 | S-04, S-18, E-08, E-13 |
| `A.3.5` | CTRL-INV-001 | P-04, S-12 |
| `A.3.6` | CTRL-INV-001 | S-12 |
| `A.3.7` | CTRL-APP-001, CTRL-MIN-001 | P-23, S-05 |
| `A.3.9` | CTRL-ACC-001 | S-01, S-15 |
| `A.3.10` | CTRL-TPR-001 | S-04, S-18, E-13 |
| `A.3.12` | CTRL-AIE-001 | E-09 |
| `A.3.23` | CTRL-SEC-001 | S-06, S-09, S-17, S-20 |
| `A.3.25` | CTRL-FIN-001, CTRL-LOG-001 | P-01, S-07 |
| `A.3.26` | CTRL-CRY-001 | P-06, P-18 |
| `A.3.28` | CTRL-ACC-001, CTRL-AIS-001, CTRL-APP-001, CTRL-LOG-001 | P-11, P-14, S-01, S-02, S-03, S-10, S-11, S-13, S-19, S-21 |
| `A.3.29` | CTRL-AIS-001 | S-11 |
| `A.3.31` | CTRL-DEV-001 | S-14 |

</details>

## nist-privacy-framework-1.0

*NIST Privacy Framework 1.0 — categorias*

- Universo: 18 itens (enumerado).
- Tocados: **11 de 18**; sem evidência técnica: **7**.

| Seção | Tocados | Universo |
|---|---:|---:|
| CM | 1 | 2 |
| CT | 3 | 3 |
| GV | 1 | 4 |
| ID | 3 | 4 |
| PR | 3 | 5 |

**Sem evidência técnica (nominal):**

`CM.PO-P` Políticas de comunicação, `GV.AT-P` Conscientização e treinamento, `GV.MT-P` Monitoramento e revisão, `GV.RM-P` Estratégia de gestão de risco, `ID.BE-P` Ambiente de negócio, `PR.MA-P` Manutenção, `PR.PO-P` Políticas de proteção de dados

<details><summary>Itens tocados → controles comuns (via checks)</summary>

| Item | Controles comuns | Via checks |
|---|---|---|
| `CM.AW-P` | CTRL-ADM-001, CTRL-AIE-001 | E-01, E-07 |
| `CT.DM-P` | CTRL-ADM-001, CTRL-FIN-001, CTRL-MIN-001, CTRL-RET-001, CTRL-TIT-001 | P-02, P-03, P-05, P-10, P-19, S-07, E-02, E-03 |
| `CT.DP-P` | CTRL-ANO-001, CTRL-DEV-001 | P-09, P-20, S-14, E-12 |
| `CT.PO-P` | CTRL-ADM-001, CTRL-AIS-001, CTRL-BAS-001, CTRL-CON-001 | P-07, P-13, P-15, P-22, S-22, E-04 |
| `GV.PO-P` | CTRL-BAS-001 | P-08 |
| `ID.DE-P` | CTRL-AIS-001, CTRL-TPR-001, CTRL-XFR-001 | S-04, S-08, S-16, S-18, E-11, E-13 |
| `ID.IM-P` | CTRL-ADM-001, CTRL-INV-001 | P-04, P-16, S-12, E-00, E-08 |
| `ID.RA-P` | CTRL-AIE-001 | P-17, E-05, E-06, E-10 |
| `PR.AC-P` | CTRL-ACC-001, CTRL-SEC-001 | P-11, S-01, S-06, S-09, S-15, S-17, S-20 |
| `PR.DS-P` | CTRL-APP-001, CTRL-CRY-001, CTRL-LOG-001, CTRL-MIN-001 | P-01, P-06, P-14, P-18, P-23, P-24, S-03, S-05 |
| `PR.PT-P` | CTRL-AIE-001, CTRL-AIS-001, CTRL-APP-001 | S-02, S-10, S-11, S-13, S-19, S-21, E-09 |

</details>

## nist-csf-2.0

*NIST CSF 2.0 — categorias*

- Universo: 22 itens (enumerado).
- Tocados: **9 de 22**; sem evidência técnica: **13**.

| Seção | Tocados | Universo |
|---|---:|---:|
| DE | 0 | 2 |
| GV | 2 | 6 |
| ID | 2 | 3 |
| PR | 4 | 5 |
| RC | 0 | 2 |
| RS | 1 | 4 |

**Sem evidência técnica (nominal):**

`DE.AE` Análise de eventos adversos, `DE.CM` Monitoramento contínuo, `GV.OV` Supervisão, `GV.PO` Política, `GV.RM` Estratégia de gestão de risco, `GV.RR` Papéis, responsabilidades e autoridades, `ID.IM` Melhoria, `PR.AT` Conscientização e treinamento, `RC.CO` Comunicação da recuperação, `RC.RP` Execução do plano de recuperação, `RS.AN` Análise de incidentes, `RS.CO` Comunicação da resposta, `RS.MA` Gestão de incidentes

<details><summary>Itens tocados → controles comuns (via checks)</summary>

| Item | Controles comuns | Via checks |
|---|---|---|
| `GV.OC` | CTRL-BAS-001, CTRL-XFR-001 | P-08, S-08 |
| `GV.SC` | CTRL-AIS-001, CTRL-TPR-001, CTRL-XFR-001 | S-04, S-16, S-18, E-11, E-13 |
| `ID.AM` | CTRL-ADM-001, CTRL-AIE-001, CTRL-INV-001 | P-04, P-16, S-12, E-00, E-07, E-08 |
| `ID.RA` | CTRL-AIE-001 | E-05, E-06 |
| `PR.AA` | CTRL-ACC-001, CTRL-SEC-001 | P-11, S-01, S-06, S-09, S-15, S-17, S-20 |
| `PR.DS` | CTRL-ANO-001, CTRL-APP-001, CTRL-CRY-001, CTRL-DEV-001, CTRL-LOG-001, CTRL-MIN-001, CTRL-RET-001 | P-01, P-02, P-03, P-05, P-06, P-09, P-14, P-18, P-19, P-20, P-23, P-24, S-03, S-05, S-14, E-12 |
| `PR.IR` | CTRL-APP-001 | S-02 |
| `PR.PS` | CTRL-ADM-001, CTRL-AIS-001, CTRL-APP-001, CTRL-FIN-001 | S-07, S-10, S-11, S-13, S-19, S-21, E-02 |
| `RS.MI` | CTRL-AIE-001 | E-09 |

</details>

## owasp

*OWASP — API Security Top 10 (2023), Top 10 (2021), LLM Top 10*

- Itens do perfil: 30, todos tocados — universo **não enumerado** (). Não há lista de itens sem evidência.

<details><summary>Itens tocados → controles comuns (via checks)</summary>

| Item | Controles comuns | Via checks |
|---|---|---|
| `A05` | CTRL-SEC-001 | S-17 |
| `A07` | CTRL-SEC-001 | S-09 |
| `API1` | CTRL-ACC-001 | S-01 |
| `API4` | CTRL-APP-001 | S-02 |
| `LLM01` | CTRL-AIS-001 | S-10 |
| `LLM02` | CTRL-AIS-001 | S-11 |

</details>

## lgpd

*LGPD (Lei 13.709/2018) — artigos citados em base_legal da pse-suite*

- Itens do perfil: 28, todos tocados — universo **não enumerado** (universo NAO enumerado: so os artigos ja presentes em base_legal; coverage none nao se aplica). Não há lista de itens sem evidência.

<details><summary>Itens tocados → controles comuns (via checks)</summary>

| Item | Controles comuns | Via checks |
|---|---|---|
| `Art. 5 I` | CTRL-MIN-001 | P-24 |
| `Art. 6` | CTRL-ANO-001 | P-20 |
| `Art. 6 I` | CTRL-AIS-001, CTRL-BAS-001, CTRL-INV-001 | P-15, P-16, S-22 |
| `Art. 6 III` | CTRL-ACC-001, CTRL-AIS-001, CTRL-MIN-001 | P-05, P-15, P-24, S-05, S-15 |
| `Art. 6 IX` | CTRL-AIE-001 | P-17, E-05 |
| `Art. 6 V` | CTRL-INV-001 | P-16 |
| `Art. 6 VI` | CTRL-INV-001 | S-12 |
| `Art. 6 VII` | CTRL-APP-001 | P-14, P-23 |
| `Art. 6 VIII` | CTRL-APP-001, CTRL-DEV-001 | S-13, S-14, S-19 |
| `Art. 7` | CTRL-BAS-001, CTRL-CON-001 | P-07, S-22 |
| `Art. 7 I` | CTRL-CON-001 | P-22 |
| `Art. 7 V` | CTRL-CON-001 | P-13 |
| `Art. 8` | CTRL-CON-001 | P-07, P-22 |
| `Art. 8 §1` | CTRL-CON-001 | P-13 |
| `Art. 11` | CTRL-AIE-001, CTRL-BAS-001, CTRL-CRY-001 | P-08, P-17, P-18 |
| `Art. 12` | CTRL-ANO-001 | P-20, E-12 |
| `Art. 15` | CTRL-RET-001 | P-02 |
| `Art. 16` | CTRL-INV-001, CTRL-RET-001 | P-02, P-16, P-19 |
| `Art. 18` | CTRL-ADM-001 | E-03 |
| `Art. 18 V` | CTRL-TIT-001 | P-10 |
| `Art. 18 VI` | CTRL-RET-001 | P-03, P-19 |
| `Art. 20` | CTRL-ADM-001, CTRL-AIE-001 | E-01, E-02, E-07 |
| `Art. 20 §3` | CTRL-ADM-001 | E-04 |
| `Art. 33` | CTRL-XFR-001 | S-08, S-16 |
| `Art. 37` | CTRL-ADM-001, CTRL-FIN-001, CTRL-INV-001, CTRL-TPR-001 | P-04, S-07, S-18, E-02, E-08 |
| `Art. 39` | CTRL-TPR-001 | S-04, S-18, E-13 |
| `Art. 42` | CTRL-AIS-001, CTRL-ANO-001, CTRL-TPR-001 | S-18, E-11, E-12, E-13 |
| `Art. 46` | CTRL-ACC-001, CTRL-AIS-001, CTRL-APP-001, CTRL-CRY-001, CTRL-DEV-001, CTRL-INV-001, CTRL-LOG-001, CTRL-SEC-001 | P-01, P-06, P-14, P-18, P-23, S-03, S-06, S-09, S-10, S-11, S-12, S-13, S-14, S-15, S-17, S-19, S-20, S-21, E-11 |

</details>

## Como regenerar

```bash
python ci/generate_profiles.py
python ci/generate_profile_coverage.py
```
