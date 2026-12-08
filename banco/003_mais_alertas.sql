-- Acrescenta quatro tipos de alerta. Pode rodar mais de uma vez sem problema.
BEGIN;
ALTER TABLE alertas DROP CONSTRAINT IF EXISTS alertas_tipo_check;
ALTER TABLE alertas ADD CONSTRAINT alertas_tipo_check CHECK (tipo IN
    ('produto_nao_encontrado', 'produto_inativo', 'estoque_insuficiente', 'unidade_diferente',
     'prazo_ausente', 'pedido_duplicado', 'cliente_nao_encontrado', 'texto_suspeito',
     'prazo_vencido', 'quantidade_ausente', 'numero_ausente', 'pedido_sem_itens'));
COMMIT;
