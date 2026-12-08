"use client";

export default function Erro() {
  return (
    <main className="pagina">
      <h1>Não deu para carregar</h1>
      <p>Veja se a API está ligada na porta 8010 e tente de novo.</p>
      <button className="principal" onClick={() => location.reload()}>Tentar de novo</button>
    </main>
  );
}
