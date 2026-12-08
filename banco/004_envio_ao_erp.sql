-- Chave que identifica cada pedido no envio ao ERP. Pode rodar mais de uma vez sem problema.
ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS chave_erp uuid NOT NULL UNIQUE DEFAULT gen_random_uuid();
