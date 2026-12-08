import { notFound } from "next/navigation";

const API = process.env.API_URL ?? "http://127.0.0.1:8010";

/** Busca na API a partir do servidor do Next, antes de mostrar a página. */
export async function buscar<T>(caminho: string): Promise<T> {
  const r = await fetch(API + caminho, { cache: "no-store" });
  if (r.status === 404 || r.status === 422) notFound();
  if (!r.ok) throw new Error(`A API respondeu ${r.status}.`);
  return r.json();
}
