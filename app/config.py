"""Configurações lidas do arquivo .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "")
MODELO_IA = os.getenv("MODELO_IA", "claude-opus-5-5")
PASTA_ARQUIVOS = RAIZ / "arquivos"
TAMANHO_MAXIMO = 10 * 1024 * 1024  # 10 MB
