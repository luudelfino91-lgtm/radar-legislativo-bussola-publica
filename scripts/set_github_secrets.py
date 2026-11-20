"""Cadastra DATABASE_URL e OPENAI_API_KEY como segredos do GitHub Actions a partir do .env LOCAL.
Le o .env com o mesmo parser do pipeline (python-dotenv), valida o formato e envia por stdin ao `gh secret set`.
Nenhum valor e impresso. Uso:  python scripts/set_github_secrets.py"""
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parent.parent
vals = dotenv_values(ROOT / ".env")
repo = subprocess.run(["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"], cwd=ROOT,
                      capture_output=True, text=True, check=True).stdout.strip()

ok = True
for name in ("DATABASE_URL", "OPENAI_API_KEY"):
    v = (vals.get(name) or "").strip()
    if not v:
        print(f"{name}: vazio no .env - nada enviado")
        ok = False
        continue
    if name == "DATABASE_URL":
        try:
            u = make_url(v.replace("postgres://", "postgresql://", 1))
            assert u.host and u.username and u.password and u.database
        except Exception:  # noqa: BLE001
            print("DATABASE_URL: formato invalido no .env (esperado postgresql://usuario:senha@host:porta/banco)")
            ok = False
            continue
    r = subprocess.run(["gh", "secret", "set", name, "--repo", repo], input=v.encode("utf-8"), capture_output=True)
    if r.returncode == 0:
        print(f"segredo {name} cadastrado em {repo} (tamanho {len(v)})")
    else:
        print(f"{name}: falha ao cadastrar:", r.stderr.decode(errors="replace").strip()[:200])
        ok = False
sys.exit(0 if ok else 1)
