-- Estrutura do banco. Rodar uma vez, em um banco vazio.
BEGIN;

CREATE EXTENSION IF NOT EXISTS pg_trgm;  -- busca por descrição parecida

CREATE TABLE clientes (
    id    integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cnpj  char(14) NOT NULL UNIQUE CHECK (cnpj ~ '^[0-9]{14}$'),
    nome  text NOT NULL
);

CREATE TABLE produtos (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo     text NOT NULL UNIQUE,
    descricao  text NOT NULL,
    unidade    text NOT NULL CHECK (unidade IN ('KG', 'UN', 'M')),
    estoque    numeric(12,3) NOT NULL DEFAULT 0 CHECK (estoque >= 0),
    ativo      boolean NOT NULL DEFAULT true
);
CREATE INDEX produtos_descricao_trgm ON produtos USING gin (lower(descricao) gin_trgm_ops);

-- Como cada cliente chama os nossos produtos. Cresce a cada correção.
CREATE TABLE codigos_cliente (
    id                   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cliente_id           integer NOT NULL REFERENCES clientes,
    codigo_ou_descricao  text NOT NULL,
    produto_id           integer NOT NULL REFERENCES produtos
);
CREATE UNIQUE INDEX codigos_cliente_unico ON codigos_cliente (cliente_id, lower(codigo_ou_descricao));

CREATE TABLE pedidos (
    id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cliente_id      integer REFERENCES clientes,
    numero_cliente  text,
    prazo           date,
    status          text NOT NULL DEFAULT 'recebido' CHECK (status IN
        ('recebido', 'processando', 'em_conferencia', 'aprovado', 'enviado', 'erro', 'recusado')),
    arquivo         text NOT NULL,
    hash_arquivo    char(64) NOT NULL,
    numero_erp      text UNIQUE,
    criado_em       timestamptz NOT NULL DEFAULT now(),
    -- Pedido enviado sempre tem cliente e número do ERP.
    CHECK (status <> 'enviado' OR (cliente_id IS NOT NULL AND numero_erp IS NOT NULL))
);
-- O mesmo pedido pode chegar duas vezes, mas só um pode ser aprovado.
CREATE UNIQUE INDEX pedidos_aprovado_unico ON pedidos (cliente_id, numero_cliente)
    WHERE status IN ('aprovado', 'enviado');
CREATE INDEX pedidos_status ON pedidos (status);

CREATE TABLE pedido_itens (
    id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pedido_id       integer NOT NULL REFERENCES pedidos ON DELETE CASCADE,
    texto_original  text NOT NULL,
    produto_id      integer REFERENCES produtos,
    quantidade      numeric(12,3) CHECK (quantidade > 0),
    unidade         text,
    confianca       numeric(4,3) CHECK (confianca BETWEEN 0 AND 1),
    origem_match    text CHECK (origem_match IN
        ('codigo', 'codigo_cliente', 'descricao', 'ia', 'manual'))
);
CREATE INDEX pedido_itens_pedido ON pedido_itens (pedido_id);

CREATE TABLE alertas (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pedido_id  integer NOT NULL REFERENCES pedidos ON DELETE CASCADE,
    item_id    integer REFERENCES pedido_itens ON DELETE CASCADE,
    tipo       text NOT NULL CHECK (tipo IN
        ('produto_nao_encontrado', 'produto_inativo', 'estoque_insuficiente', 'unidade_diferente',
         'prazo_ausente', 'pedido_duplicado', 'cliente_nao_encontrado', 'texto_suspeito')),
    mensagem   text NOT NULL,
    resolvido  boolean NOT NULL DEFAULT false
);
CREATE INDEX alertas_pedido ON alertas (pedido_id);

CREATE TABLE extracoes (
    id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pedido_id      integer NOT NULL REFERENCES pedidos ON DELETE CASCADE,
    modelo         text NOT NULL,
    resposta_json  jsonb,
    tokens         integer,
    custo          numeric(10,6),
    duracao_ms     integer,
    criado_em      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE historico (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pedido_id  integer NOT NULL REFERENCES pedidos ON DELETE CASCADE,
    acao       text NOT NULL,
    antes      jsonb,
    depois     jsonb,
    criado_em  timestamptz NOT NULL DEFAULT now()
);

COMMIT;
