export const STATUS: Record<string, string> = {
  recebido: "Recebido",
  processando: "Lendo",
  em_conferencia: "Em conferência",
  aprovado: "Falta enviar",
  enviado: "Enviado ao ERP",
  erro: "Não foi lido",
  recusado: "Recusado",
};

/** "2027-01-15" vira "15/01/2027". Sem passar por Date, para o fuso não mudar o dia. */
export const data = (iso: string | null) => (iso ? iso.split("-").reverse().join("/") : "Sem prazo");

export const dataHora = (iso: string) =>
  new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" });

export const numero = (valor: number | null) =>
  valor === null ? "" : valor.toLocaleString("pt-BR", { maximumFractionDigits: 3 });

/** Lê "1.500,5", "1.500" e "35.5". Devolve null se não for um número. */
export function lerNumero(texto: string): number | null {
  let t = texto.trim();
  if (t.includes(",") || /^\d{1,3}(\.\d{3})+$/.test(t)) t = t.replaceAll(".", "").replace(",", ".");
  return /^\d+(\.\d+)?$/.test(t) ? Number(t) : null;
}

export const cnpj = (numeros: string) =>
  numeros.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, "$1.$2.$3/$4-$5");

const simples = (texto: string) => texto.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

/** Verdadeiro se todas as palavras da busca aparecem no texto. Ignora acento e maiúscula. */
export const contem = (texto: string, busca: string) =>
  simples(busca).split(/\s+/).every((palavra) => simples(texto).includes(palavra));

export const segundos = (valor: number) => `${valor.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} s`;

export const dolares = (valor: number) =>
  `US$ ${valor.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 4 })}`;

export const ALERTAS: Record<string, string> = {
  produto_nao_encontrado: "Produto não encontrado",
  produto_inativo: "Fora de linha",
  estoque_insuficiente: "Falta estoque",
  unidade_diferente: "Unidade diferente",
  prazo_ausente: "Sem prazo",
  prazo_vencido: "Prazo vencido",
  pedido_duplicado: "Pedido repetido",
  cliente_nao_encontrado: "Cliente desconhecido",
  texto_suspeito: "Texto suspeito",
  quantidade_ausente: "Sem quantidade",
  numero_ausente: "Sem número",
  pedido_sem_itens: "Sem itens",
};
