"use client";

import { useEffect, useState } from "react";
import { chamar } from "@/lib/navegador";
import type { Documento, Pedido } from "@/lib/tipos";

type Props = { pedido: Pedido; ativo: number | null; aoEscolher: (item: number) => void };

/** Mostra o PDF com cada item grifado. A cor acompanha a situação do item. */
export function DocumentoGrifado({ pedido, ativo, aoEscolher }: Props) {
  const [documento, setDocumento] = useState<Documento | null>(null);
  const [erro, setErro] = useState("");

  useEffect(() => {
    chamar<Documento>(`/pedidos/${pedido.id}/documento`).then(setDocumento, (e: Error) => setErro(e.message));
  }, [pedido.id]);

  if (erro) return <p className="vazio">{erro}</p>;
  return (
    <div className="folhas">
      {documento?.paginas.map((pagina, n) => {
        // Corta parte da margem em branco para a letra ficar maior, sem cortar texto.
        const escala = Math.max(1, Math.min(1.6, 1 / (pagina.texto_x1 - pagina.texto_x0 + 0.1)));
        const corte = Math.min(Math.max(0, pagina.texto_x0 - 0.05), 1 - 1 / escala);
        const marcas = documento.marcas.filter((m) => m.pagina === n);
        return (
          <div key={n} className="folha">
            <div
              style={{
                position: "relative",
                width: `${escala * 100}%`,
                marginLeft: `${-corte * escala * 100}%`,
                aspectRatio: `${pagina.largura} / ${pagina.altura}`,
              }}
            >
              <img src={`/api/pedidos/${pedido.id}/paginas/${n}`} alt={`Página ${n + 1} do PDF enviado pelo cliente`} />
              {marcas.map((m, i) => {
                const posicao = {
                  left: `${m.x * 100}%`,
                  top: `${m.y * 100}%`,
                  width: `${m.largura * 100}%`,
                  height: `${m.altura * 100}%`,
                  animationDelay: `${i * 120}ms`,
                };
                const id = m.item_id;
                if (id === null) return <span key={i} className="grifo suspeito" style={posicao} />;
                const ordem = pedido.itens.findIndex((item) => item.id === id) + 1;
                const alerta = pedido.alertas.some((a) => a.item_id === id && !a.resolvido);
                const primeira = documento.marcas.find((outra) => outra.item_id === id) === m;
                return (
                  <button
                    key={i}
                    className={`grifo${alerta ? " alerta" : ""}${ativo === id ? " ativo" : ""}`}
                    style={posicao}
                    data-grifo={primeira ? id : undefined}
                    tabIndex={primeira ? 0 : -1}
                    aria-label={`Ir para o item ${ordem}`}
                    onClick={() => aoEscolher(id)}
                  />
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}

/** Linha que liga o grifo no PDF à linha do pedido. */
export function Ligacao({ item }: { item: number | null }) {
  const [tracado, setTracado] = useState("");

  useEffect(() => {
    let quadro = 0;
    function medir() {
      setTracado(item === null ? "" : calcular(item));
      quadro = requestAnimationFrame(medir); // acompanha rolagem, imagem carregando e troca de tamanho
    }
    medir();
    return () => cancelAnimationFrame(quadro);
  }, [item]);

  if (!tracado) return null;
  return <svg className="ligacao" aria-hidden="true"><path d={tracado} /></svg>;
}

function calcular(item: number): string {
  const grifo = document.querySelector(`[data-grifo="${item}"]`)?.getBoundingClientRect();
  const numero = document.querySelector(`[data-item="${item}"]`)?.getBoundingClientRect();
  const folhas = document.querySelector(".folhas")?.getBoundingClientRect();
  if (!grifo || !numero || !folhas || numero.left < folhas.right) return ""; // um lado embaixo do outro
  const y1 = grifo.top + grifo.height / 2;
  const y2 = numero.top + numero.height / 2;
  if (y1 < folhas.top || y1 > folhas.bottom || y2 < folhas.top || y2 > innerHeight) return "";
  const x1 = Math.min(grifo.right + 2, folhas.right);
  const x2 = numero.left;
  const curva = Math.max(30, (x2 - x1) * 0.5);
  return `M${x1} ${y1} C${x1 + curva} ${y1} ${x2 - curva} ${y2} ${x2} ${y2}`;
}
