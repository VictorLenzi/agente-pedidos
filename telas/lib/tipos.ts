export type Resumo = {
  id: number;
  cliente: string | null;
  numero_cliente: string | null;
  prazo: string | null;
  status: string;
  numero_erp: string | null;
  criado_em: string;
  itens: number;
  /** Tipos dos alertas em aberto. */
  alertas: string[];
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
  /** Como a IA entendeu o texto do cliente. */
  interpretacao: string | null;
  origem_match: "codigo" | "codigo_cliente" | "descricao" | "ia" | "manual" | null;
};

export type Alerta = { id: number; item_id: number | null; tipo: string; mensagem: string; resolvido: boolean };

export type Pedido = Omit<Resumo, "alertas" | "itens"> & {
  cliente_id: number | null;
  itens: Item[];
  alertas: Alerta[];
  /** O que falta para aprovar. Vazio quer dizer que pode. */
  impedimentos: string[];
  /** Por que foi recusado, não foi lido ou não foi enviado. */
  motivo: string | null;
  /** Nomes usados pelo cliente que podem ser lembrados ao aprovar. */
  aprendizado: { item_id: number; texto: string; produto_codigo: string; produto_descricao: string; troca: boolean }[];
  etapas: Partial<Record<"extraido" | "aprovado" | "enviado" | "recusado", string>>;
  extracao: { modelo: string; custo: number | null; duracao_ms: number } | null;
};

export type Documento = {
  paginas: { largura: number; altura: number; texto_x0: number; texto_x1: number }[];
  /** Posições de 0 a 1. Sem item_id, é um trecho que tenta dar ordens ao sistema. */
  marcas: { item_id: number | null; pagina: number; x: number; y: number; largura: number; altura: number }[];
};

export type Numeros = {
  para_conferir: number;
  enviados: number;
  segundos_por_leitura: number | null;
  custo_por_leitura: number | null;
};

export type Apelido = { id: number; cliente_id: number; texto: string; produto_codigo: string; produto_descricao: string };

export type Cliente = { id: number; nome: string; cnpj: string };

export type Produto = { codigo: string; descricao: string; unidade: string; estoque: number; ativo: boolean };
