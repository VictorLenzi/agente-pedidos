/** Chama a API a partir do navegador. Em caso de falha, o erro já vem com o texto para mostrar. */
export async function chamar<T>(caminho: string, opcoes?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch("/api" + caminho, opcoes);
  } catch (erro) {
    if (erro instanceof DOMException && erro.name === "AbortError") throw erro;
    throw new Error("Sem conexão com o sistema. Tente de novo.");
  }
  if (r.ok) return r.json();
  const detalhe = (await r.json().catch(() => null))?.detail;
  if (typeof detalhe === "string") throw new Error(detalhe);
  if (detalhe?.motivo) throw new Error(`O pedido foi guardado, mas não deu para ler: ${detalhe.motivo}`);
  throw new Error(r.status === 422 ? "Valor inválido." : "O sistema não respondeu. Veja se a API está ligada.");
}

export const mandar = <T>(metodo: "PATCH" | "POST", caminho: string, corpo: object = {}) =>
  chamar<T>(caminho, {
    method: metodo,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(corpo),
  });
