"""Copia o banco para pickles locais usando o usuario SOMENTE LEITURA."""
import pathlib, sys, io, urllib.parse as up
import pandas as pd, psycopg2

RAIZ = pathlib.Path(__file__).resolve().parents[2]
OUT = RAIZ / "data" / "raw" / "analise"; OUT.mkdir(parents=True, exist_ok=True)
ENV = next(p / ".env" for p in [RAIZ, *RAIZ.parents] if (p / ".env").exists())
env = {}
for line in ENV.read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1); env[k.strip()] = v.strip().strip('"').strip("'")
u = up.urlsplit(env["DATABASE_URL"])
user = up.unquote(u.username)
ref = user.split(".", 1)[1] if "." in user else None
ro = f"radar_leitura.{ref}" if ref else "radar_leitura"
con = psycopg2.connect(host=u.hostname, port=u.port or 5432, dbname=u.path.lstrip("/") or "postgres",
                       user=ro, password=env["RADAR_LEITURA_PASSWORD"], sslmode="require")
con.set_session(readonly=True)
cur = con.cursor()
cur.execute("select table_name, table_type from information_schema.tables where table_schema='public' order by 1")
tables = cur.fetchall()
for name, kind in tables:
    if kind != "BASE TABLE" and name != "vw_votos_orientados" and name != "vw_auditoria_ceap_deputados":
        print("view (nao copiada):", name); continue
    buf = io.StringIO()
    try:
        cur.copy_expert(f"COPY (SELECT * FROM public.{name}) TO STDOUT WITH CSV HEADER", buf)
    except Exception as e:
        con.rollback(); print("ERRO", name, str(e).splitlines()[0]); continue
    buf.seek(0)
    df = pd.read_csv(buf, low_memory=False)
    df.to_pickle(OUT / f"{name}.pkl")
    print(f"{name}: {len(df)} linhas | {list(df.columns)}")
con.close()
