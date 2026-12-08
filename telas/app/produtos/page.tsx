import { buscar } from "@/lib/servidor";
import type { Produto } from "@/lib/tipos";
import { Produtos } from "./produtos";

export const dynamic = "force-dynamic";

export default async function Pagina() {
  return <Produtos produtos={await buscar<Produto[]>("/produtos")} />;
}
