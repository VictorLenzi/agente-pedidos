export type Resumo = {
  id: number;
  cliente: string | null;
  numero_cliente: string | null;
  prazo: string | null;
  status: string;
  criado_em: string;
  alertas: number;
};

export type Item = {
  id: number;
  texto_original: string;
  quantidade: number | null;
  unidade: string | null;
  produto_codigo: string | null;
  produto_descricao: string | null;
  produto_unidade: string | null;
  estoque: number | null;
  confianca: number | null;
  origem_match: "codigo" | "codigo_cliente" | "descricao" | "ia" | "manual" | null;
};

export type Alerta = { id: number; item_id: number | null; tipo: string; mensagem: string; resolvido: boolean };

export type Pedido = Omit<Resumo, "alertas"> & { cliente_id: number | null; itens: Item[]; alertas: Alerta[] };

export type Cliente = { id: number; nome: string; cnpj: string };

export type Produto = { codigo: string; descricao: string; unidade: string; estoque: number; ativo: boolean };
