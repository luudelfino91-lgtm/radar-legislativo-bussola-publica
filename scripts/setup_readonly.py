"""Cria o usuario somente leitura (radar_leitura) no banco de DATABASE_URL e prova: SELECT funciona, escrita e negada.
A senha e gerada localmente e guardada so no .env (RADAR_LEITURA_PASSWORD); nunca e impressa nem commitada."""
import os
import secrets
import sys
from pathlib import Path

import psycopg2
from psycopg2 import sql
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import config  # noqa: E402

env_path = ROOT / ".env"
pwd = os.getenv("RADAR_LEITURA_PASSWORD", "")
if not pwd:
    pwd = secrets.token_urlsafe(18).replace("-", "a").replace("_", "b")
    with open(env_path, "a", encoding="utf-8") as f:
        f.write(f"\nRADAR_LEITURA_PASSWORD={pwd}\n")

u = make_url(config.DATABASE_URL.replace("postgres://", "postgresql://", 1))
admin = psycopg2.connect(host=u.host, port=u.port, dbname=u.database, user=u.username, password=u.password, connect_timeout=15)
admin.autocommit = True
cur = admin.cursor()
role = sql.Identifier("radar_leitura")
cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'radar_leitura'")
if cur.fetchone():
    cur.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(role, sql.Literal(pwd)))
else:
    cur.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(role, sql.Literal(pwd)))
cur.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
cur.execute(sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA public TO {}").format(role))
cur.execute(sql.SQL("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO {}").format(role))
admin.close()

# usuario no pooler do Supabase leva o sufixo .<ref> (ex.: postgres.<ref>)
suffix = u.username.split(".", 1)[1] if "." in u.username else None
ro_user = f"radar_leitura.{suffix}" if suffix else "radar_leitura"
ro = psycopg2.connect(host=u.host, port=u.port, dbname=u.database, user=ro_user, password=pwd, connect_timeout=15)
ro.autocommit = True
c = ro.cursor()
c.execute("SELECT count(*) FROM fact_proposicoes")
print("SELECT ok: fact_proposicoes =", c.fetchone()[0])
c.execute("SELECT count(*) FROM vw_radar_executivo")
print("SELECT ok: vw_radar_executivo =", c.fetchone()[0])
for stmt in ["INSERT INTO dim_partidos (id_partido, sigla) VALUES (999999, 'TESTE')",
             "DELETE FROM dim_partidos WHERE id_partido = 1",
             "DROP TABLE dim_partidos"]:
    try:
        c.execute(stmt)
        print("FALHA DE SEGURANCA: executou ->", stmt.split()[0])
    except psycopg2.errors.InsufficientPrivilege:
        print("negado (esperado):", stmt.split()[0])
ro.close()
print("usuario de leitura:", ro_user, "(senha em .env: RADAR_LEITURA_PASSWORD)")
