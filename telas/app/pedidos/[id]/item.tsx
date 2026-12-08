"use client";

import { type ReactNode, useEffect, useState } from "react";
import { lerNumero, numero } from "@/lib/formato";
import { chamar } from "@/lib/navegador";
import type { Item, Produto } from "@/lib/tipos";
import { Campo } from "./campo";
import type { Salvar } from "./conferencia";

const UNIDADES = ["KG", "UN", "M"];

const ORIGEM = {
  codigo: "Código igual ao cadastro",
  codigo_cliente: "Código que este cliente já usa",
  descricao: "Descrição igual ao cadastro",
  manual: "Confirmado por uma pessoa",
};

type Props = { item: Item; salvar: Salvar; editavel: boolean; children: ReactNode };

export function ItemDoPedido({ item, salvar, editavel, children }: Props) {
  const [buscando, setBuscando] = useState(false);
  const [invalido, setInvalido] = useState(false);
  const caminho = `/itens/${item.id}`;
  const sugestao = item.origem_match === "ia";

  function escolher(codigo: string) {
    setBuscando(false);
    salvar(caminho, { produto_codigo: codigo });
  }

  return (
    <li className="item">
      <p className="escrito">
        <span>No pedido</span> {item.texto_original}
      </p>

      <div className="linha">
        <div className="produto">
          {item.produto_codigo ? (
            <>
              <strong>{item.produto_descricao}</strong>
              <p>
                {item.produto_codigo}, {numero(item.estoque)} {item.produto_unidade} em estoque
              </p>
            </>
          ) : (
            <strong className="falta">Produto não identificado</strong>
          )}
          {item.origem_match && (
            <p className={sugestao ? "sugestao" : undefined}>
              {item.origem_match === "ia"
                ? (item.confianca ?? 0) < 0.5 ? "Sugestão da IA, com dúvida" : "Sugestão da IA"
                : ORIGEM[item.origem_match]}
            </p>
          )}
        </div>

        <fieldset disabled={!editavel} className="quantidade">
          <label>
            Quantidade
            <Campo
              valor={numero(item.quantidade)}
              inputMode="decimal"
              aria-invalid={invalido}
              gravar={(texto) => {
                const novo = lerNumero(texto);
                const igual = texto.trim() === numero(item.quantidade);
                setInvalido(!igual && !novo);
                if (igual) return Promise.resolve();
                if (novo) return salvar(caminho, { quantidade: novo });
              }}
            />
          </label>
          <label>
            Unidade
            <select value={item.unidade ?? ""} onChange={(e) => salvar(caminho, { unidade: e.target.value })}>
              {!UNIDADES.includes(item.unidade ?? "") && <option value={item.unidade ?? ""}>{item.unidade ?? "?"}</option>}
              {UNIDADES.map((u) => <option key={u}>{u}</option>)}
            </select>
          </label>
        </fieldset>
      </div>
      {invalido && <p role="alert" className="erro">Digite uma quantidade maior que zero. Ela ainda não foi salva.</p>}

      {editavel && !buscando && (
        <div className="acoes">
          {sugestao && <button onClick={() => escolher(item.produto_codigo!)}>Confirmar produto</button>}
          <button onClick={() => setBuscando(true)}>{item.produto_codigo ? "Trocar produto" : "Escolher produto"}</button>
        </div>
      )}
      {buscando && <Busca inicial={item.texto_original} escolher={escolher} fechar={() => setBuscando(false)} />}
      {children}
    </li>
  );
}

type BuscaProps = { inicial: string; escolher: (codigo: string) => void; fechar: () => void };

function Busca({ inicial, escolher, fechar }: BuscaProps) {
  const [texto, setTexto] = useState("");
  const [produtos, setProdutos] = useState<Produto[]>([]);
  const [erro, setErro] = useState("");
  // Antes de a pessoa digitar, mostra os mais parecidos com o que o cliente escreveu.
  const termo = (texto.trim().length >= 2 ? texto.trim() : inicial).slice(0, 100);

  useEffect(() => {
    const controle = new AbortController();
    const espera = setTimeout(async () => {
      try {
        setProdutos(await chamar<Produto[]>(`/produtos?busca=${encodeURIComponent(termo)}`, { signal: controle.signal }));
        setErro("");
      } catch (e) {
        if (!controle.signal.aborted) setErro((e as Error).message);
      }
    }, 200);
    return () => {
      clearTimeout(espera);
      controle.abort();
    };
  }, [termo]);

  return (
    <div className="busca" onKeyDown={(e) => e.key === "Escape" && fechar()}>
      <div className="linha">
        <label>
          Buscar por código ou descrição
          <input autoFocus value={texto} maxLength={100} onChange={(e) => setTexto(e.target.value)} />
        </label>
        <button onClick={fechar}>Cancelar</button>
      </div>
      {erro && <p role="alert" className="erro">{erro}</p>}
      <ul>
        {produtos.map((p) => (
          <li key={p.codigo}>
            <button onClick={() => escolher(p.codigo)}>
              <strong>{p.descricao}</strong>
              <span>
                {p.codigo}, {numero(p.estoque)} {p.unidade} em estoque{!p.ativo && ", fora de linha"}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
