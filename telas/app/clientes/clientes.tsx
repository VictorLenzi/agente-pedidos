"use client";

import { useState } from "react";
import { cnpj } from "@/lib/formato";
import { chamar } from "@/lib/navegador";
import type { Apelido, Cliente } from "@/lib/tipos";

export function Clientes({ clientes, iniciais }: { clientes: Cliente[]; iniciais: Apelido[] }) {
  const [apelidos, setApelidos] = useState(iniciais);
  const [erro, setErro] = useState("");

  async function esquecer(apelido: Apelido) {
    if (!confirm(`Esquecer "${apelido.texto}"? No próximo pedido, a IA vai sugerir o produto de novo.`)) return;
    try {
      setApelidos(await chamar<Apelido[]>(`/apelidos/${apelido.id}`, { method: "DELETE" }));
      setErro("");
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <main className="pagina">
      <div className="barra">
        <h1>Clientes</h1>
        <p role="alert" className="erro">{erro}</p>
      </div>
      <div className="clientes">
        {clientes.map((c) => {
          const dele = apelidos.filter((a) => a.cliente_id === c.id);
          return (
            <section key={c.id} className="painel">
              <h2>{c.nome} <small>{cnpj(c.cnpj)}</small></h2>
              {dele.length === 0 ? (
                <p className="vazio">O sistema ainda não aprendeu como este cliente chama os produtos.</p>
              ) : (
                <div className="rolagem">
                  <table>
                    <thead>
                      <tr><th>Como o cliente escreve</th><th>Produto</th><th><span className="oculto">Ações</span></th></tr>
                    </thead>
                    <tbody>
                      {dele.map((a) => (
                        <tr key={a.id}>
                          <td><mark>{a.texto}</mark></td>
                          <td className="cresce">{a.produto_descricao} <small>{a.produto_codigo}</small></td>
                          <td><button onClick={() => esquecer(a)}>Esquecer</button></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          );
        })}
      </div>
    </main>
  );
}
