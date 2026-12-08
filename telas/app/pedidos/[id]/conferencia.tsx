"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { STATUS } from "@/lib/formato";
import { corrigir } from "@/lib/navegador";
import type { Alerta, Cliente, Pedido } from "@/lib/tipos";
import { Campo } from "./campo";
import { ItemDoPedido } from "./item";

/** Grava uma correção. O caminho é relativo ao pedido: "" é o próprio pedido. */
export type Salvar = (caminho: string, corpo: object) => Promise<void>;

export function Conferencia({ inicial, clientes }: { inicial: Pedido; clientes: Cliente[] }) {
  const [pedido, setPedido] = useState(inicial);
  const [aviso, setAviso] = useState<{ texto: string; erro?: boolean }>({ texto: "" });
  const fila = useRef(Promise.resolve());

  // Uma correção por vez, na ordem em que foram feitas.
  const salvar: Salvar = (caminho, corpo) => {
    fila.current = fila.current.then(async () => {
      setAviso({ texto: "Salvando…" });
      try {
        setPedido(await corrigir<Pedido>(`/pedidos/${inicial.id}${caminho}`, corpo));
        setAviso({ texto: "Salvo" });
      } catch (e) {
        setAviso({ texto: `Não foi salvo. ${(e as Error).message}`, erro: true });
      }
    });
    return fila.current;
  };

  const abertos = pedido.alertas.filter((a) => !a.resolvido).length;
  const semProduto = pedido.itens.filter((i) => !i.produto_codigo).length;
  const editavel = pedido.status === "em_conferencia";

  return (
    <main className="conferencia">
      <iframe
        className="original"
        src={`/api/pedidos/${pedido.id}/arquivo#toolbar=0&navpanes=0&view=FitH`}
        title="Pedido original em PDF"
      />
      <section className="dados">
        <div className="titulo">
          <div>
            <Link href="/" className="voltar">Todos os pedidos</Link>
            <h1>Pedido {pedido.numero_cliente ?? "sem número"}</h1>
            <p className="situacao">
              {STATUS[pedido.status] ?? pedido.status}
              {editavel && `, ${resumo(abertos, semProduto)}`}
            </p>
          </div>
          <p role="status" className={aviso.erro ? "erro" : "aviso"}>{aviso.texto}</p>
        </div>

        <Alertas alertas={pedido.alertas.filter((a) => a.item_id === null)} salvar={salvar} editavel={editavel} />

        <fieldset disabled={!editavel} className="cabecalho">
          <label className="largo">
            Cliente
            <select
              value={pedido.cliente_id ?? ""}
              onChange={(e) => salvar("", { cliente_id: Number(e.target.value) })}
            >
              {pedido.cliente_id === null && <option value="">Escolha o cliente</option>}
              {clientes.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
            </select>
          </label>
          <label>
            Pedido do cliente
            <Campo
              valor={pedido.numero_cliente ?? ""}
              maxLength={60}
              gravar={async (texto) => {
                const novo = texto.trim() || null;
                if (novo !== pedido.numero_cliente) await salvar("", { numero_cliente: novo });
              }}
            />
          </label>
          <label>
            Entrega
            <Campo
              type="date"
              valor={pedido.prazo ?? ""}
              gravar={async (texto) => {
                const novo = texto || null;
                if (novo !== pedido.prazo) await salvar("", { prazo: novo });
              }}
            />
          </label>
        </fieldset>

        <h2>Itens</h2>
        {pedido.itens.length === 0 && <p>Nenhum item foi lido neste pedido.</p>}
        <ol className="itens">
          {pedido.itens.map((item) => (
            <ItemDoPedido key={item.id} item={item} salvar={salvar} editavel={editavel}>
              <Alertas
                alertas={pedido.alertas.filter((a) => a.item_id === item.id)}
                salvar={salvar}
                editavel={editavel}
              />
            </ItemDoPedido>
          ))}
        </ol>
      </section>
    </main>
  );
}

function resumo(abertos: number, semProduto: number) {
  if (abertos > 0) return abertos === 1 ? "1 alerta em aberto" : `${abertos} alertas em aberto`;
  if (semProduto > 0) return semProduto === 1 ? "1 item sem produto" : `${semProduto} itens sem produto`;
  return "nenhum alerta em aberto";
}

function Alertas({ alertas, salvar, editavel }: { alertas: Alerta[]; salvar: Salvar; editavel: boolean }) {
  if (alertas.length === 0) return null;
  return (
    <ul className="alertas">
      {alertas.map((a) => (
        <li key={a.id} className={a.resolvido ? "resolvido" : undefined}>
          <span>{a.resolvido && "Conferido: "}{a.mensagem}</span>
          {editavel && (
            <button onClick={() => salvar(`/alertas/${a.id}`, { resolvido: !a.resolvido })}>
              {a.resolvido ? "Reabrir" : "Já conferi"}
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}
