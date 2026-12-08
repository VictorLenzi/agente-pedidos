"use client";

import { useState } from "react";
import { contem, numero } from "@/lib/formato";
import type { Produto } from "@/lib/tipos";

export function Produtos({ produtos }: { produtos: Produto[] }) {
  const [busca, setBusca] = useState("");
  const visiveis = produtos.filter((p) => contem(`${p.codigo} ${p.descricao}`, busca));
  return (
    <main className="pagina">
      <div className="barra"><h1>Produtos</h1></div>
      <div className="painel">
        <div className="ferramentas">
          <p>{visiveis.length} de {produtos.length} produtos</p>
          <input
            type="search"
            aria-label="Buscar por código ou descrição"
            placeholder="Código ou descrição"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
        </div>
        <div className="rolagem">
          <table>
            <thead>
              <tr><th>Código</th><th>Descrição</th><th className="num">Estoque</th><th>Un.</th><th>Situação</th></tr>
            </thead>
            <tbody>
              {visiveis.map((p) => (
                <tr key={p.codigo}>
                  <td>{p.codigo}</td>
                  <td className="cresce">{p.descricao}</td>
                  <td className="num">{numero(p.estoque)}</td>
                  <td>{p.unidade}</td>
                  <td><span className={`etiqueta ${p.ativo ? "enviado" : "recusado"}`}>{p.ativo ? "Ativo" : "Fora de linha"}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {visiveis.length === 0 && <p className="vazio">Nenhum produto com essa busca.</p>}
      </div>
    </main>
  );
}
