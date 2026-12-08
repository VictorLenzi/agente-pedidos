"use client";

import Link from "next/link";
import { useState } from "react";
import { ALERTAS, contem, data, dataHora, dolares, segundos } from "@/lib/formato";
import type { Numeros, Resumo } from "@/lib/tipos";
import { Enviar } from "./enviar";
import { Situacao } from "./situacao";

const FILTROS: { nome: string; aceita: (p: Resumo) => boolean }[] = [
  { nome: "Todos", aceita: () => true },
  { nome: "Com alerta", aceita: (p) => p.status === "em_conferencia" && p.alertas.length > 0 },
  { nome: "Em conferência", aceita: (p) => p.status === "em_conferencia" },
  { nome: "Falta enviar", aceita: (p) => p.status === "aprovado" },
  { nome: "Enviados", aceita: (p) => p.status === "enviado" },
  { nome: "Recusados", aceita: (p) => p.status === "recusado" },
  { nome: "Não lidos", aceita: (p) => p.status === "erro" },
];

export function Lista({ pedidos, numeros }: { pedidos: Resumo[]; numeros: Numeros }) {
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
      <dl className="numeros">
        <div><dt>Para conferir</dt><dd>{numeros.para_conferir}</dd></div>
        <div><dt>Enviados ao ERP</dt><dd>{numeros.enviados}</dd></div>
        <div>
          <dt>Tempo médio da IA por pedido</dt>
          <dd>{numeros.segundos_por_leitura === null ? "Sem dados" : segundos(numeros.segundos_por_leitura)}</dd>
        </div>
        <div>
          <dt>Custo médio da IA por pedido</dt>
          <dd>{numeros.custo_por_leitura === null ? "Sem dados" : dolares(numeros.custo_por_leitura)}</dd>
        </div>
      </dl>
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
                <th>Pedido</th>
                <th>Cliente</th>
                <th className="num">Itens</th>
                <th>Entrega</th>
                <th>Situação</th>
                <th>O que conferir</th>
                <th>Recebido</th>
              </tr>
            </thead>
            <tbody>
              {visiveis.map((p) => (
                <tr key={p.id} className="clicavel">
                  <td>
                    <Link href={`/pedidos/${p.id}`}>{p.numero_cliente ?? "Sem número"}</Link>
                    <small>Registro {p.id}</small>
                  </td>
                  <td className="cresce">{p.cliente ?? "Não identificado"}</td>
                  <td className="num">{p.itens}</td>
                  <td>{data(p.prazo)}</td>
                  <td>
                    <Situacao status={p.status} />
                    {p.numero_erp && <small>{p.numero_erp}</small>}
                  </td>
                  <td>
                    {p.status === "em_conferencia" && (
                      <div className="pilha">
                        {p.alertas.map((tipo, n) => <span key={n} className="etiqueta erro">{ALERTAS[tipo] ?? tipo}</span>)}
                      </div>
                    )}
                  </td>
                  <td>{dataHora(p.criado_em)}</td>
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
