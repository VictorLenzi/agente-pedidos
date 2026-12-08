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
      <div className="marca">
        <svg viewBox="0 0 44 44" role="img" aria-label="Entrada de pedidos">
          <path d="M9 5h19l8 8v26H9z" fill="#fff" />
          <path d="M14 15h12M14 31h16" stroke="#10211d" strokeWidth="2.5" />
          <path d="M11 20h23v6H11z" fill="#ffe45c" />
          <path d="M14 23h17" stroke="#10211d" strokeWidth="2.5" />
        </svg>
      </div>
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
