"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { chamar } from "@/lib/navegador";
import type { Pedido } from "@/lib/tipos";

export function Enviar() {
  const router = useRouter();
  const campo = useRef<HTMLInputElement>(null);
  const [lendo, setLendo] = useState(false);
  const [erro, setErro] = useState("");

  async function enviar(arquivo: File) {
    setLendo(true);
    setErro("");
    const corpo = new FormData();
    corpo.append("arquivo", arquivo);
    try {
      const pedido = await chamar<Pedido>("/pedidos", { method: "POST", body: corpo });
      router.push(`/pedidos/${pedido.id}`);
    } catch (e) {
      setErro((e as Error).message);
      setLendo(false);
      router.refresh();
    }
  }

  return (
    <div className="enviar">
      <input
        ref={campo}
        type="file"
        accept="application/pdf"
        hidden
        onChange={(e) => {
          const arquivo = e.target.files?.[0];
          e.target.value = ""; // permite escolher o mesmo arquivo de novo
          if (arquivo) enviar(arquivo);
        }}
      />
      <button className="principal" disabled={lendo} onClick={() => campo.current?.click()}>
        {lendo ? "Lendo o pedido…" : "Enviar pedido em PDF"}
      </button>
      <p role="alert" className="erro">{erro}</p>
    </div>
  );
}
