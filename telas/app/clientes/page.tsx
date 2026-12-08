import { buscar } from "@/lib/servidor";
import type { Apelido, Cliente } from "@/lib/tipos";
import { Clientes } from "./clientes";

export const dynamic = "force-dynamic";

export default async function Pagina() {
  const [clientes, apelidos] = await Promise.all([buscar<Cliente[]>("/clientes"), buscar<Apelido[]>("/apelidos")]);
  return <Clientes clientes={clientes} iniciais={apelidos} />;
}
