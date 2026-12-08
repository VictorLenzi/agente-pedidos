export const STATUS: Record<string, string> = {
  recebido: "Recebido",
  processando: "Lendo",
  em_conferencia: "Em conferência",
  aprovado: "Aprovado",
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
