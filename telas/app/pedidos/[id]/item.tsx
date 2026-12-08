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
  codigo_cliente: "Nome que este cliente já usa",
  descricao: "Descrição igual ao cadastro",
  manual: "Confirmado por uma pessoa",
};

type Props = {
  ordem: number;
  item: Item;
  salvar: Salvar;
  editavel: boolean;
  faltaEstoque: boolean;
  ativo: boolean;
  aoApontar: () => void;
  children: ReactNode;
};

export function ItemDoPedido({ ordem, item, salvar, editavel, faltaEstoque, ativo, aoApontar, children }: Props) {
  const [buscando, setBuscando] = useState(false);
  const [invalido, setInvalido] = useState(false);
  const caminho = `/itens/${item.id}`;

  function escolher(codigo: string) {
    setBuscando(false);
    salvar(caminho, { produto_codigo: codigo });
  }

  return (
    <tbody className={ativo ? "ativo" : undefined} onMouseEnter={aoApontar} onFocus={aoApontar}>
      <tr>
        <td className="ordem"><span data-item={item.id}>{ordem}</span></td>
        <td className="cresce">
          <mark><span className="oculto">O cliente escreveu: </span>{item.texto_original}</mark>
          {item.produto_codigo ? (
            <p className="produto">{item.produto_descricao} <small>{item.produto_codigo}</small></p>
          ) : (
            <p className="produto erro">Produto não identificado</p>
          )}
          <Origem item={item} />
        </td>
        <td>
          <Campo
            className="quantidade"
            aria-label={`Quantidade do item ${ordem}`}
            valor={numero(item.quantidade)}
            inputMode="decimal"
            disabled={!editavel}
            aria-invalid={invalido}
            gravar={(texto) => {
              const novo = lerNumero(texto);
              const igual = texto.trim() === numero(item.quantidade);
              setInvalido(!igual && !novo);
              if (igual) return Promise.resolve();
              if (novo) return salvar(caminho, { quantidade: novo });
            }}
          />
        </td>
        <td>
          <select
            className="unidade"
            aria-label={`Unidade do item ${ordem}`}
            disabled={!editavel}
            value={item.unidade ?? ""}
            onChange={(e) => salvar(caminho, { unidade: e.target.value })}
          >
            {!UNIDADES.includes(item.unidade ?? "") && <option value={item.unidade ?? ""}>{item.unidade ?? "?"}</option>}
            {UNIDADES.map((u) => <option key={u}>{u}</option>)}
          </select>
        </td>
        <td className={faltaEstoque ? "num erro" : "num"}>
          {item.produto_codigo && `${numero(item.estoque)} ${item.produto_unidade}`}
          <Uso item={item} falta={faltaEstoque} />
        </td>
        <td className="botoes">
          {editavel && item.origem_match === "ia" && (
            <button onClick={() => escolher(item.produto_codigo!)}>Confirmar</button>
          )}
          {editavel && (
            <button aria-expanded={buscando} onClick={() => setBuscando(!buscando)}>
              {item.produto_codigo ? "Trocar" : "Escolher"}
            </button>
          )}
        </td>
      </tr>
      {(invalido || buscando || children) && (
        <tr className="detalhe">
          <td />
          <td colSpan={5}>
            {invalido && <p role="alert" className="erro">Digite uma quantidade maior que zero. Ela ainda não foi salva.</p>}
            {buscando && <Busca inicial={item.texto_original} escolher={escolher} fechar={() => setBuscando(false)} />}
            {children}
          </td>
        </tr>
      )}
    </tbody>
  );
}

function Origem({ item }: { item: Item }) {
  if (!item.origem_match) return null;
  if (item.origem_match !== "ia") return <small>{ORIGEM[item.origem_match]}</small>;
  return (
    <p className="ia">
      <span className="etiqueta">{(item.confianca ?? 0) < 0.5 ? "IA em dúvida" : "Sugestão da IA"}</span>
      {item.interpretacao && <small>Entendeu: {item.interpretacao}</small>}
    </p>
  );
}

/** Quanto do estoque este item usa. Só compara quando a unidade é a mesma. */
function Uso({ item, falta }: { item: Item; falta: boolean }) {
  if (!item.estoque || item.quantidade === null || item.unidade !== item.produto_unidade) return null;
  const parte = item.quantidade / item.estoque;
  const texto = `O item usa ${numero(Math.round(parte * 100))}% do estoque`;
  return (
    <span className={falta ? "uso falta" : "uso"} role="img" aria-label={texto} title={texto}>
      <span style={{ width: `${Math.min(1, parte) * 100}%` }} />
    </span>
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
      <div className="pergunta">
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
