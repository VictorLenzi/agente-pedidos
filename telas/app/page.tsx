import { buscar } from "@/lib/servidor";
import type { Numeros, Resumo } from "@/lib/tipos";
import { Lista } from "./lista";

export const dynamic = "force-dynamic";

export default async function Pedidos() {
  const [pedidos, numeros] = await Promise.all([buscar<Resumo[]>("/pedidos"), buscar<Numeros>("/resumo")]);
  return <Lista pedidos={pedidos} numeros={numeros} />;
}
