import { cnpj } from "@/lib/formato";
import { buscar } from "@/lib/servidor";
import type { Cliente } from "@/lib/tipos";

export const dynamic = "force-dynamic";

export default async function Clientes() {
  const clientes = await buscar<Cliente[]>("/clientes");
  return (
    <main className="pagina">
      <div className="barra"><h1>Clientes</h1></div>
      <div className="painel rolagem">
        <table>
          <thead><tr><th>Nome</th><th>CNPJ</th></tr></thead>
          <tbody>
            {clientes.map((c) => (
              <tr key={c.id}><td className="cresce">{c.nome}</td><td>{cnpj(c.cnpj)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}
