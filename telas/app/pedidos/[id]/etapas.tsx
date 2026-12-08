import { dataHora } from "@/lib/formato";
import type { Pedido } from "@/lib/tipos";

/** Caminho do pedido, do PDF até o ERP. */
export function Etapas({ pedido }: { pedido: Pedido }) {
  const { status, etapas, criado_em } = pedido;
  const aprovado = status === "aprovado" || status === "enviado";
  const passos = [
    { nome: "Recebido", feito: true, quando: criado_em },
    { nome: "Lido pela IA", feito: Boolean(etapas.extraido), quando: etapas.extraido },
    status === "recusado"
      ? { nome: "Recusado", feito: true, quando: etapas.recusado }
      : { nome: "Aprovado", feito: aprovado, quando: etapas.aprovado },
    { nome: "No ERP", feito: status === "enviado", quando: etapas.enviado },
  ];
  const atual = status === "recusado" || status === "erro" ? -1 : passos.findIndex((p) => !p.feito);
  return (
    <ol className="etapas" aria-label="Andamento do pedido">
      {passos.map((p, n) => (
        <li key={p.nome} className={p.feito ? "feito" : undefined} aria-current={n === atual ? "step" : undefined}>
          <b>{p.nome}</b>
          <small>{p.feito && p.quando ? dataHora(p.quando) : n === atual ? "Próximo passo" : "Pendente"}</small>
        </li>
      ))}
    </ol>
  );
}
