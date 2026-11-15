"""Sobe um PostgreSQL 16 + pgvector LOCAL (pacote pgserver) para desenvolvimento/testes sem Supabase.
Uso: python scripts/local_pg.py  -> imprime a DATABASE_URL e fica rodando (Ctrl+C encerra)."""
import sys
import time
from pathlib import Path

import pgserver

d = Path(__file__).resolve().parent.parent / "data" / "pgdata"
srv = pgserver.get_server(d)
print("DATABASE_URL=" + srv.get_uri(), flush=True)
try:
    while True:
        time.sleep(3600)
except KeyboardInterrupt:
    sys.exit(0)
