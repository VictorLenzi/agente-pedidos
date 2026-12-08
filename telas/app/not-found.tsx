import Link from "next/link";

export default function NaoEncontrado() {
  return (
    <main className="pagina">
      <h1>Pedido não encontrado</h1>
      <p><Link href="/">Voltar para a lista</Link></p>
    </main>
  );
}
