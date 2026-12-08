import { buscar } from "@/lib/servidor";
import type { Resumo } from "@/lib/tipos";
import { Lista } from "./lista";

export const dynamic = "force-dynamic";

export default async function Pedidos() {
  return <Lista pedidos={await buscar<Resumo[]>("/pedidos")} />;
}
