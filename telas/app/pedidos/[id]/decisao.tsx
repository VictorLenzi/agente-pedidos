"use client";

import { type ReactNode, useRef, useState } from "react";
import type { Pedido } from "@/lib/tipos";

type Props = {
  pedido: Pedido;
  total: string;
  ocupado: boolean;
  /** Falso se algum campo da tela tem um valor que não foi salvo. */
  camposProntos: () => boolean;
  decidir: (acao: "aprovar" | "enviar" | "recusar", corpo?: object) => void;
};

export function Decisao({ pedido, total, ocupado, camposProntos, decidir }: Props) {
  const aprovar = useRef<HTMLDialogElement>(null);
  const recusar = useRef<HTMLDialogElement>(null);
  const [motivo, setMotivo] = useState("");
  const pendente = pedido.impedimentos.length > 0;

  if (pedido.status === "aprovado") {
    return (
      <button className="principal" disabled={ocupado} onClick={() => decidir("enviar")}>
        {ocupado ? "Enviando…" : "Enviar de novo ao ERP"}
      </button>
    );
  }
  if (pedido.status !== "em_conferencia") return null;

  return (
    <>
      <button disabled={ocupado} onClick={() => recusar.current?.showModal()}>Recusar</button>
      <button
        className="principal"
        disabled={ocupado || pendente}
        aria-describedby={pendente ? "impedimentos" : undefined}
        onClick={() => camposProntos() && aprovar.current?.showModal()}
      >
        {ocupado ? "Enviando…" : "Aprovar e enviar"}
      </button>

      <Janela referencia={aprovar} titulo="Aprovar e enviar ao ERP?">
        <p>
          {pedido.cliente}, pedido {pedido.numero_cliente ?? "sem número"}: {pedido.itens.length}{" "}
          {pedido.itens.length === 1 ? "item" : "itens"}, {total}.
        </p>
        <p>Depois de enviado, ele não pode mais ser corrigido aqui.</p>
        <div className="acoes">
          <button type="submit">Voltar</button>
          <button type="submit" className="principal" disabled={pendente} onClick={() => decidir("aprovar")}>
            Aprovar e enviar
          </button>
        </div>
      </Janela>

      <Janela referencia={recusar} titulo="Recusar este pedido?">
        <p>Ele não vai para o ERP e não pode ser reaberto. Para usar de novo, envie o PDF outra vez.</p>
        <label>
          Motivo
          <textarea rows={3} maxLength={500} value={motivo} onChange={(e) => setMotivo(e.target.value)} />
        </label>
        <div className="acoes">
          <button type="submit">Voltar</button>
          <button
            type="submit"
            className="perigo"
            disabled={motivo.trim().length < 3}
            onClick={() => decidir("recusar", { motivo: motivo.trim() })}
          >
            Recusar pedido
          </button>
        </div>
      </Janela>
    </>
  );
}

type JanelaProps = { referencia: React.RefObject<HTMLDialogElement | null>; titulo: string; children: ReactNode };

/** Qualquer botão do formulário fecha a janela. */
function Janela({ referencia, titulo, children }: JanelaProps) {
  return (
    <dialog ref={referencia} aria-label={titulo}>
      <form method="dialog">
        <h2>{titulo}</h2>
        {children}
      </form>
    </dialog>
  );
}

/** Explica em que ponto o pedido está e o que falta. */
export function Andamento({ pedido }: { pedido: Pedido }) {
  if (pedido.status === "enviado") {
    return <p className="faixa certo">Enviado ao ERP com o número <b>{pedido.numero_erp}</b>.</p>;
  }
  if (pedido.status === "aprovado") {
    return <p className="faixa atencao">Aprovado, mas ainda não chegou ao ERP. {pedido.motivo} Enviar de novo não duplica o pedido.</p>;
  }
  if (pedido.status === "recusado") return <p className="faixa">Recusado. Motivo: {pedido.motivo}</p>;
  if (pedido.status === "erro") return <p className="faixa atencao">O pedido não foi lido. {pedido.motivo}</p>;
  if (pedido.impedimentos.length === 0) return null;
  return (
    <div className="faixa" id="impedimentos">
      <b>Falta para aprovar</b>
      <ul>{pedido.impedimentos.map((i) => <li key={i}>{i}</li>)}</ul>
    </div>
  );
}
