import { buscar } from "@/lib/servidor";
import type { Cliente, Pedido } from "@/lib/tipos";
import { Conferencia } from "./conferencia";

export default async function Pagina({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const [pedido, clientes] = await Promise.all([
    buscar<Pedido>(`/pedidos/${encodeURIComponent(id)}`),
    buscar<Cliente[]>("/clientes"),
  ]);
  return <Conferencia key={pedido.id} inicial={pedido} clientes={clientes} />;
}
