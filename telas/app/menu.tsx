"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGINAS = [
  { href: "/", nome: "Pedidos", icone: "M5 3h10l4 4v14H5zM8 11h8M8 15h8" },
  { href: "/produtos", nome: "Produtos", icone: "M3 8l9-5 9 5v8l-9 5-9-5zM3 8l9 5 9-5M12 13v8" },
  { href: "/clientes", nome: "Clientes", icone: "M4 21V5h10v16M14 10h6v11M2 21h20M7 9h4M7 13h4M7 17h4" },
];

export function Menu() {
  const atual = usePathname();
  return (
    <nav className="menu" aria-label="Principal">
      <p className="marca">Entrada de pedidos</p>
      {PAGINAS.map(({ href, nome, icone }) => {
        const ativa = href === "/" ? atual === "/" || atual.startsWith("/pedidos") : atual.startsWith(href);
        return (
          <Link key={href} href={href} aria-current={ativa ? "page" : undefined}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d={icone} /></svg>
            {nome}
          </Link>
        );
      })}
    </nav>
  );
}
