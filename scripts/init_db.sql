CREATE EXTENSION IF NOT EXISTS vector;

-- Usuários e RBAC (mock)
CREATE TABLE app_users (
    id SERIAL PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('analista', 'aprovador', 'admin', 'engenharia'))
);

INSERT INTO app_users (username, display_name, role) VALUES
  ('analista.suprimentos', 'Analista Suprimentos', 'analista'),
  ('supervisor.hitl', 'Supervisor HITL', 'aprovador'),
  ('admin.ia', 'Admin IA', 'admin');

-- RAG documentos
CREATE TABLE rag_documents (
    id SERIAL PRIMARY KEY,
    doc_type TEXT NOT NULL,
    external_key TEXT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    metadata JSONB DEFAULT '{}',
    embedding vector(64)
);

CREATE INDEX ON rag_documents USING hnsw (embedding vector_cosine_ops);

-- Execuções do pipeline
CREATE TABLE conference_runs (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL,
    input_payload JSONB NOT NULL,
    output_payload JSONB,
    divergences JSONB DEFAULT '[]',
    confidence REAL,
    routed_model TEXT,
    execution_cost_brl REAL,
    graph_trace JSONB DEFAULT '[]',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE TABLE hitl_items (
    id UUID PRIMARY KEY,
    run_id UUID REFERENCES conference_runs(id),
    status TEXT NOT NULL DEFAULT 'pending',
    assigned_role TEXT DEFAULT 'aprovador',
    decision TEXT,
    decided_by TEXT,
    decision_notes TEXT,
    erp_written BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    decided_at TIMESTAMPTZ
);

CREATE TABLE audit_log (
    id SERIAL PRIMARY KEY,
    event_type TEXT NOT NULL,
    actor TEXT,
    payload JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE telemetry_events (
    id SERIAL PRIMARY KEY,
    trace_id TEXT,
    span_name TEXT,
    model TEXT,
    tokens_in INT,
    tokens_out INT,
    latency_ms INT,
    cost_brl REAL,
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE monthly_cost_rollup (
    month_key TEXT PRIMARY KEY,
    executions INT DEFAULT 0,
    approved_deliveries INT DEFAULT 0,
    total_cost_brl REAL DEFAULT 0
);

-- Seed RAG (embeddings preenchidos pelo app na subida)
INSERT INTO rag_documents (doc_type, external_key, title, content, metadata) VALUES
('policy', 'POL-SUP-001', 'Política de Conferência NFSe',
 'Toda NFSe de serviço deve estar vinculada a pedido de compra aprovado. Valor da nota não pode exceder 5% do saldo do pedido. ISS deve seguir alíquota municipal cadastrada.',
 '{"version":"1.2"}'),
('fiscal', 'NFSE-RJ', 'Regras ISS São Paulo/RJ',
 'Código de serviço LC 116 deve coincidir com descrição contratada. Retenções INSS/CSRF quando aplicável.',
 '{}'),
('purchase_order', 'PC-2025-1042', 'Pedido PC-2025-1042',
 'Fornecedor CNPJ 12.345.678/0001-90. Serviço manutenção predial. Valor autorizado R$ 18.500,00. ISS 5%. Código 07.02.',
 '{"cnpj":"12.345.678/0001-90","valor":18500,"iss_aliquota":5,"codigo_servico":"07.02"}'),
('purchase_order', 'PC-2025-2088', 'Pedido PC-2025-2088',
 'Fornecedor CNPJ 98.765.432/0001-10. Limpeza industrial. Valor R$ 9.200,00. ISS 2%. Código 07.10.',
 '{"cnpj":"98.765.432/0001-10","valor":9200,"iss_aliquota":2,"codigo_servico":"07.10"}'),
('purchase_order', 'PC-2025-3011', 'Pedido PC-2025-3011',
 'Fornecedor CNPJ 11.222.333/0001-44. Consultoria ambiental. Valor R$ 42.000,00. ISS 5%. Código 17.01.',
 '{"cnpj":"11.222.333/0001-44","valor":42000,"iss_aliquota":5,"codigo_servico":"17.01"}');