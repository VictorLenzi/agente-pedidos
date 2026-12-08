import "@fontsource-variable/archivo/wdth.css";
import "./estilo.css";
import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Menu } from "./menu";

export const metadata: Metadata = { title: "Entrada de pedidos" };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>
        <Menu />
        {children}
      </body>
    </html>
  );
}
