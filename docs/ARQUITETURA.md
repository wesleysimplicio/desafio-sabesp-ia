# Arquitetura — Conferência NFSe (Referência Sabesp)

## Visão geral

```mermaid
flowchart LR
  U[Analista Web :8000] --> API[FastAPI]
  API --> LG[LangGraph State Machine]
  LG --> PII[Mascaramento PII]
  PII --> RAG[(PostgreSQL + pgvector)]
  LG --> CREW[CrewAI Agentes]
  CREW --> GW[AI Gateway]
  GW -->|econ / advanced| SIM[LLM / Simulado]
  LG --> HITL[Fila Aprovação Humana]
  HITL --> ERP[ERP Mock]
  LG --> LF[Langfuse opcional]
  LG --> TEL[(telemetry_events)]
```

## Nós LangGraph

1. **ingest_pii** — saneamento LGPD  
2. **rag** — busca vetorial de políticas e pedidos  
3. **conference** — regras determinísticas críticas  
4. **crew** — Extração / Auditoria Fiscal / Validação PC (CrewAI)  
5. **cost** — roteamento de modelo + custo  
6. **finalize** — persistência + fila HITL  

## Componentes

| Componente | Função |
|-----------|--------|
| `architecture/langflow-nfse-pipeline.json` | Import no Langflow (visão visual) |
| `evals/run_eval.py` | Gate CI com 50 notas |
| `infra/terraform/` | IaC cloud (Postgres, secrets, gateway, observabilidade) |

## Segurança e compliance

- RBAC em endpoints HITL  
- HITL obrigatório antes de `erp_written`  
- Traces locais sempre; export Langfuse quando chaves configuradas  