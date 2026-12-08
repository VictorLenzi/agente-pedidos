"use client";

import Link from "next/link";
import { useState } from "react";
import { contem, data, dataHora } from "@/lib/formato";
import type { Resumo } from "@/lib/tipos";
import { Enviar } from "./enviar";
import { Situacao } from "./situacao";

const FILTROS: { nome: string; aceita: (p: Resumo) => boolean }[] = [
  { nome: "Todos", aceita: () => true },
  { nome: "Com alerta", aceita: (p) => p.status === "em_conferencia" && p.alertas > 0 },
  { nome: "Em conferência", aceita: (p) => p.status === "em_conferencia" },
  { nome: "Falta enviar", aceita: (p) => p.status === "aprovado" },
  { nome: "Enviados", aceita: (p) => p.status === "enviado" },
  { nome: "Recusados", aceita: (p) => p.status === "recusado" },
  { nome: "Não lidos", aceita: (p) => p.status === "erro" },
];

export function Lista({ pedidos }: { pedidos: Resumo[] }) {
  const [filtro, setFiltro] = useState(FILTROS[0]);
  const [busca, setBusca] = useState("");
  const visiveis = pedidos.filter(
    (p) => filtro.aceita(p) && contem(`${p.id} ${p.cliente ?? ""} ${p.numero_cliente ?? ""} ${p.numero_erp ?? ""}`, busca),
  );

  return (
    <main className="pagina">
      <div className="barra">
        <h1>Pedidos</h1>
        <Enviar />
      </div>
      <div className="painel">
        <div className="ferramentas">
          <div className="filtros" role="group" aria-label="Filtrar pedidos">
            {FILTROS.map((f) => (
              <button key={f.nome} aria-pressed={f === filtro} onClick={() => setFiltro(f)}>
                {f.nome} <span>{pedidos.filter(f.aceita).length}</span>
              </button>
            ))}
          </div>
          <input
            type="search"
            aria-label="Buscar por cliente, pedido ou registro"
            placeholder="Cliente, pedido ou registro"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
          />
        </div>
        <div className="rolagem">
          <table>
            <thead>
              <tr>
                <th className="num">Registro</th>
                <th>Pedido</th>
                <th>Cliente</th>
                <th>Recebido</th>
                <th>Entrega</th>
                <th>Situação</th>
                <th>Número no ERP</th>
                <th className="num">Alertas</th>
              </tr>
            </thead>
            <tbody>
              {visiveis.map((p) => (
                <tr key={p.id} className="clicavel">
                  <td className="num">{p.id}</td>
                  <td><Link href={`/pedidos/${p.id}`}>{p.numero_cliente ?? "Sem número"}</Link></td>
                  <td className="cresce">{p.cliente ?? "Não identificado"}</td>
                  <td>{dataHora(p.criado_em)}</td>
                  <td>{data(p.prazo)}</td>
                  <td><Situacao status={p.status} /></td>
                  <td>{p.numero_erp}</td>
                  <td className="num">{p.alertas > 0 ? <b className="contagem">{p.alertas}</b> : 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {visiveis.length === 0 && (
          <p className="vazio">
            {pedidos.length === 0 ? "Nenhum pedido ainda. Envie um PDF para começar." : "Nenhum pedido com esse filtro."}
          </p>
        )}
      </div>
    </main>
  );
}
