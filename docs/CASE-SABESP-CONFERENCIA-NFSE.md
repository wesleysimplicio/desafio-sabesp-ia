# Case Sabesp (Vybrant) — Conferência NFSe
**Candidato:** Wesley Simplicio · **Volume:** 2.000 notas/mês · **Teto:** R$ 1,50/nota (R$ 3.000/mês)

## Premissas ilustrativas (anexos não fornecidos)
- Gateway corporativo com modelos `econ-v1` e `advanced-v1`, conectores ERP/ServiceNow e registro de versões.
- Pedidos de compra e políticas seed no PostgreSQL/pgvector (`PC-2025-1042`, `2088`, `3011`).
- Golden dataset de **50 NFSe** sintéticas alinhadas ao teste citado (50 notas satisfatórias).
- ERP/ServiceNow mockados neste repositório; gravação real só após HITL.

---

## 1. Decisão de produção

| Bloqueador (não entrar “wide open”) | Correção no prazo de 30 dias |
|---|---|
| Segredos/chaves no código do agente da analista | Secret Manager + vars de ambiente; modo `simulated` no Docker local |
| Escrita direta no ERP sem HITL | Fila obrigatória HITL + auditoria (`hitl_items`, `audit_log`) |
| Sem RBAC por perfil | Papéis `analista`, `aprovador`, `admin` — aprovação só com `aprovador` |
| LGPD: PII em prompts/logs | Mascaramento no nó inicial LangGraph + política de retenção |
| Sem eval gate / golden dataset versionado | `evals/golden_dataset_50_nfse.json` + `run_eval.py` no CI |
| Sem cotas de custo | Gateway com roteamento econômico/avançado, rollup mensal e alertas |

**Pode entrar em operação controlada agora (30 dias):** piloto **shadow** (somente leitura, recomendação + fila HITL), dashboard na porta 8000, métricas de custo/confiança, RAG de políticas/pedidos, bloqueio de prompt injection, telemetria local (+ Langfuse quando chave existir).

---

## 2. Caminho até a produção

1. **Versionamento:** código (Git), prompts (`prompt_version`), fluxo Langflow exportado, infra Terraform.
2. **Avaliação:** CI roda `pytest` + `evals/run_eval.py` (acurácia ≥ 88%, FP crítico = 0, custo ≤ R$ 1,50).
3. **Promoção:** shadow → canário (5% notas, HITL 100%) → produção gradual; feature flag por área.
4. **Rollback:** redeploy da imagem anterior + pin de prompt/modelo no gateway em < 15 min.
5. **Troca de modelo:** roteamento no AI Gateway (sem alterar código do agente).

---

## 3. Custo

- **Custo por execução:** LLM roteado + overhead fixo RAG/Crew (~R$ 0,40 econômico · ~R$ 0,97 avançado no simulador).
- **Custo por entrega aprovada:** `custo_total / entregas_aprovadas_no_HITL` (inclui reprocessos de notas reprovadas na fila).
- **Estratégia < R$ 1,50:** (1) pré-validação determinística antes do modelo caro; (2) roteamento por complexidade; (3) cache/RAG pgvector para pedidos recorrentes; (4) cotas mensais R$ 3.000 com alarme em 80%.

*Exemplo mensal:* 2.000 execuções × ~R$ 0,55 médio ≈ R$ 1.100 de inferência; com 15% de retrabalho e HITL, **custo por aprovada** permanece abaixo do teto no gate de eval.

---

## 4. Operação

**Analista de Suprimentos (sozinha):** submeter NFSe, ler divergências, aprovar/rejeitar HITL, registrar feedback, ajustar parâmetros de tolerância (ex.: % valor) em catálogo administrável.

**Acionar N2 / Eng. IA:** queda de acurácia vs golden dataset, drift de custo, falha de conector ERP/ServiceNow, estouro de cota, incidente de segurança, rollback ou mudança de modelo/prompt.

---

*Implementação de referência:* `docker compose up --build` · `http://localhost:8000`