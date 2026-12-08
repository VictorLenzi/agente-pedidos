import type { NextConfig } from "next";

const API = process.env.API_URL ?? "http://127.0.0.1:8010";

const config: NextConfig = {
  agentRules: false, // não cria o AGENTS.md
  allowedDevOrigins: ["127.0.0.1", "localhost"],
  // O navegador chama /api e o Next repassa para a API em Python.
  rewrites: async () => [{ source: "/api/:caminho*", destination: `${API}/:caminho*` }],
  // A leitura com IA pode passar dos 30 segundos padrão.
  experimental: { proxyTimeout: 180_000, agentUpgrade: false },
};

export default config;
