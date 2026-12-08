import "@fontsource-variable/archivo/wdth.css";
import "./estilo.css";
import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

export const metadata: Metadata = { title: "Entrada de pedidos" };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>
        <header className="topo">
          <Link href="/">Entrada de pedidos</Link>
        </header>
        {children}
      </body>
    </html>
  );
}
