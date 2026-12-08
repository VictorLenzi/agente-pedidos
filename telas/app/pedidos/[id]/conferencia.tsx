"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { Situacao } from "@/app/situacao";
import { cnpj, dataHora, dolares, numero, segundos } from "@/lib/formato";
import { chamar, mandar } from "@/lib/navegador";
import type { Alerta, Cliente, Item, Pedido } from "@/lib/tipos";
import { Campo } from "./campo";
import { Andamento, Decisao } from "./decisao";
import { DocumentoGrifado, Ligacao } from "./documento";
import { Etapas } from "./etapas";
import { ItemDoPedido } from "./item";

/** Grava uma correção. O caminho é relativo ao pedido: "" é o próprio pedido. */
export type Salvar = (caminho: string, corpo: object) => Promise<void>;

export function Conferencia({ inicial, clientes }: { inicial: Pedido; clientes: Cliente[] }) {
  const [pedido, setPedido] = useState(inicial);
  const [aviso, setAviso] = useState<{ texto: string; erro?: boolean }>({ texto: "" });
  const [original, setOriginal] = useState(true);
  const [ocupado, setOcupado] = useState(false);
  const [ativo, setAtivo] = useState<number | null>(inicial.itens[0]?.id ?? null);
  const tela = useRef<HTMLElement>(null);
  const fila = useRef(Promise.resolve());

  // Uma correção por vez, na ordem em que foram feitas.
  const salvar: Salvar = (caminho, corpo) => {
    fila.current = fila.current.then(async () => {
      setAviso({ texto: "Salvando…" });
      try {
        setPedido(await mandar<Pedido>("PATCH", `/pedidos/${inicial.id}${caminho}`, corpo));
        setAviso({ texto: "Salvo" });
      } catch (e) {
        setAviso({ texto: `Não foi salvo. ${(e as Error).message}`, erro: true });
      }
    });
    return fila.current;
  };

  // Entra na mesma fila, para só aprovar depois que as correções forem salvas.
  function decidir(acao: string, corpo?: object) {
    setOcupado(true);
    fila.current = fila.current.then(async () => {
      setAviso({ texto: "" });
      try {
        setPedido(await mandar<Pedido>("POST", `/pedidos/${inicial.id}/${acao}`, corpo));
      } catch (e) {
        // A situação pode ter mudado mesmo com a falha, como em um pedido aprovado que não chegou ao ERP.
        const atual = await chamar<Pedido>(`/pedidos/${inicial.id}`).catch(() => null);
        if (atual) setPedido(atual);
        // Nesse caso a faixa da página já explica o que houve.
        if (atual?.status !== "aprovado") setAviso({ texto: (e as Error).message, erro: true });
      }
      setOcupado(false);
    });
  }

  function camposProntos() {
    const campo = tela.current?.querySelector<HTMLInputElement>('[aria-invalid="true"], input:invalid');
    if (!campo) return true;
    campo.focus();
    setAviso({ texto: "Corrija o campo que não foi salvo.", erro: true });
    return false;
  }

  function irParaItem(id: number) {
    setAtivo(id);
    document.querySelector(`[data-item="${id}"]`)?.scrollIntoView({ block: "center", behavior: "smooth" });
  }

  const editavel = pedido.status === "em_conferencia" && !ocupado;
  const cliente = clientes.find((c) => c.id === pedido.cliente_id);

  return (
    <main className="conferencia" ref={tela}>
      <div className="barra">
        <div>
          <Link href="/">Pedidos</Link>
          <h1>Pedido {pedido.numero_cliente ?? "sem número"} <Situacao status={pedido.status} /></h1>
        </div>
        <Etapas pedido={pedido} />
        <div className="acoes">
          <p role="status" className={aviso.erro ? "erro" : undefined}>{aviso.texto}</p>
          <button onClick={() => setOriginal(!original)}>
            {original ? "Ocultar PDF" : "Mostrar PDF"}
          </button>
          <Decisao
            pedido={pedido}
            total={totais(pedido.itens)}
            ocupado={ocupado}
            camposProntos={camposProntos}
            decidir={decidir}
          />
        </div>
      </div>

      <div className={original ? "colunas" : undefined}>
        {original && (
          <section className="original">
            <div className="lado">
              <h2>PDF enviado pelo cliente</h2>
              <a href={`/api/pedidos/${pedido.id}/arquivo`} target="_blank" rel="noreferrer">Abrir original</a>
            </div>
            <DocumentoGrifado pedido={pedido} ativo={ativo} aoEscolher={irParaItem} />
          </section>
        )}
        <section>
          <div className="lado">
            <h2>Pedido</h2>
          </div>
          <div className="dados">
            <Andamento pedido={pedido} />
            <Alertas alertas={pedido.alertas.filter((a) => a.item_id === null)} salvar={salvar} editavel={editavel} />

            <section className="painel">
              <h2>Dados do pedido</h2>
              <fieldset disabled={!editavel} className="formulario">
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
                  CNPJ
                  <input readOnly value={cliente ? cnpj(cliente.cnpj) : ""} />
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
                <label>
                  Recebido
                  <input readOnly value={dataHora(pedido.criado_em)} />
                </label>
              </fieldset>
            </section>

            <section className="painel">
              <h2>Itens</h2>
              <div className="rolagem">
                <table className="itens">
                  <thead>
                    <tr>
                      <th className="num">Nº</th>
                      <th>Produto</th>
                      <th>Quantidade</th>
                      <th>Un.</th>
                      <th className="num">Estoque</th>
                      <th><span className="oculto">Ações</span></th>
                    </tr>
                  </thead>
                  {pedido.itens.map((item, n) => {
                    const alertas = pedido.alertas.filter((a) => a.item_id === item.id);
                    return (
                      <ItemDoPedido
                        key={item.id}
                        ordem={n + 1}
                        ativo={ativo === item.id}
                        aoApontar={() => setAtivo(item.id)}
                        item={item}
                        salvar={salvar}
                        editavel={editavel}
                        faltaEstoque={alertas.some((a) => a.tipo === "estoque_insuficiente")}
                      >
                        {alertas.length > 0 && <Alertas alertas={alertas} salvar={salvar} editavel={editavel} />}
                      </ItemDoPedido>
                    );
                  })}
                </table>
              </div>
              {pedido.itens.length === 0 && <p className="vazio">Nenhum item foi lido neste pedido.</p>}
              <Rodape pedido={pedido} />
            </section>
          </div>
        </section>
      </div>
      {original && <Ligacao item={ativo} />}
    </main>
  );
}

function Rodape({ pedido }: { pedido: Pedido }) {
  const abertos = pedido.alertas.filter((a) => !a.resolvido).length;
  const semProduto = pedido.itens.filter((i) => !i.produto_codigo).length;
  const sugestoes = pedido.itens.filter((i) => i.origem_match === "ia").length;
  return (
    <dl className="rodape">
      <div><dt>Itens</dt><dd>{pedido.itens.length}</dd></div>
      <div><dt>Total</dt><dd>{totais(pedido.itens) || "0"}</dd></div>
      <div><dt>Sem produto</dt><dd className={semProduto ? "erro" : undefined}>{semProduto}</dd></div>
      <div><dt>Sugestões da IA</dt><dd>{sugestoes}</dd></div>
      <div><dt>Alertas em aberto</dt><dd className={abertos ? "erro" : undefined}>{abertos}</dd></div>
      {pedido.extracao && <div><dt>Tempo da IA</dt><dd>{segundos(pedido.extracao.duracao_ms / 1000)}</dd></div>}
      {pedido.extracao?.custo != null && <div><dt>Custo da IA</dt><dd>{dolares(pedido.extracao.custo)}</dd></div>}
    </dl>
  );
}

/** Soma separada por unidade: não dá para somar quilo com peça. */
function totais(itens: Item[]) {
  const soma = new Map<string, number>();
  for (const { quantidade, unidade } of itens) {
    if (quantidade !== null) soma.set(unidade ?? "sem unidade", (soma.get(unidade ?? "sem unidade") ?? 0) + quantidade);
  }
  return [...soma].map(([unidade, total]) => `${numero(total)} ${unidade}`).join(" + ");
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
