import Link from "next/link";
import { data, dataHora, STATUS } from "@/lib/formato";
import { buscar } from "@/lib/servidor";
import type { Resumo } from "@/lib/tipos";
import { Enviar } from "./enviar";

export const dynamic = "force-dynamic";

export default async function Pedidos() {
  const pedidos = await buscar<Resumo[]>("/pedidos");
  return (
    <main className="lista">
      <div className="titulo">
        <h1>Pedidos</h1>
        <Enviar />
      </div>
      {pedidos.length === 0 ? (
        <p className="vazio">Nenhum pedido ainda. Envie um PDF para começar.</p>
      ) : (
        <div className="rolagem">
          <table>
            <thead>
              <tr>
                <th>Cliente</th>
                <th>Pedido do cliente</th>
                <th>Entrega</th>
                <th>Recebido</th>
                <th>Situação</th>
                <th>Alertas</th>
              </tr>
            </thead>
            <tbody>
              {pedidos.map((p) => (
                <tr key={p.id}>
                  <td>
                    <Link href={`/pedidos/${p.id}`}>{p.cliente ?? "Cliente não identificado"}</Link>
                    <small>Registro {p.id}</small>
                  </td>
                  <td>{p.numero_cliente ?? "Sem número"}</td>
                  <td>{data(p.prazo)}</td>
                  <td>{dataHora(p.criado_em)}</td>
                  <td>{STATUS[p.status] ?? p.status}</td>
                  <td>{p.alertas > 0 ? <span className="contagem">{p.alertas}</span> : "0"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}
