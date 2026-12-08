"use client";

import { type ComponentProps, useState } from "react";

type Props = Omit<ComponentProps<"input">, "value" | "onChange" | "onBlur"> & {
  valor: string;
  /** Chamado ao sair do campo. Sem devolver nada, o texto digitado fica na tela para a pessoa corrigir. */
  gravar: (texto: string) => Promise<void> | undefined;
};

/** Campo que salva ao sair. Enquanto a pessoa digita, o que está gravado não passa por cima. */
export function Campo({ valor, gravar, ...resto }: Props) {
  const [rascunho, setRascunho] = useState<string | null>(null);
  return (
    <input
      {...resto}
      value={rascunho ?? valor}
      onChange={(e) => setRascunho(e.target.value)}
      onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
      onBlur={async (e) => {
        // Data pela metade chega vazia. Não é o mesmo que apagar o prazo.
        if (rascunho === null || e.target.validity.badInput) return;
        const gravando = gravar(rascunho);
        if (!gravando) return;
        await gravando;
        // Volta a mostrar o que está gravado, a não ser que já tenham digitado outra coisa.
        setRascunho((atual) => (atual === rascunho ? null : atual));
      }}
    />
  );
}
