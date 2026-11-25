"""Configuracao central. Segredos vem SEMPRE de variaveis de ambiente (.env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

API_BASE = "https://dadosabertos.camara.leg.br/api/v2"
RAW_DIR = ROOT / "data" / "raw"
QUARANTINE_DIR = ROOT / "data" / "quarantine"
SIGLAS_TIPO = "PL,PLP,PEC,MPV"
TIMEOUT = 15
PAGE_SIZE = 100
TZ_LOCAL = "America/Sao_Paulo"

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()  # segredo colado com quebra de linha quebrava o cabecalho HTTP
EMBED_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
DAYS_BACK = int(os.getenv("DAYS_BACK", "7"))
RELEVANCE_THRESHOLD = float(os.getenv("RELEVANCE_THRESHOLD", "0.30"))
PRICE_EMBED_PER_M = float(os.getenv("PRICE_EMBED_PER_M", "0.02"))
PRICE_CHAT_IN_PER_M = float(os.getenv("PRICE_CHAT_IN_PER_M", "0.15"))
PRICE_CHAT_OUT_PER_M = float(os.getenv("PRICE_CHAT_OUT_PER_M", "0.60"))

# 10 temas oficiais: (nome, descricao usada para gerar o vetor do tema)
TEMAS = [
    ("Tributário & Fiscal", "Impostos, tributos, reforma tributária, isenções fiscais, contribuições, orçamento público, responsabilidade fiscal, dívida e arrecadação."),
    ("Tecnologia & IA", "Inteligência artificial, tecnologia da informação, internet, proteção de dados, plataformas digitais, telecomunicações, cibersegurança e inovação."),
    ("Trabalhista", "Relações de trabalho, CLT, emprego, salário, previdência, aposentadoria, sindicatos, jornada de trabalho e direitos do trabalhador."),
    ("Saúde", "Saúde pública, SUS, medicamentos, planos de saúde, hospitais, vigilância sanitária, doenças e profissionais de saúde."),
    ("Meio Ambiente & Saneamento", "Meio ambiente, clima, licenciamento ambiental, resíduos sólidos, saneamento básico, recursos hídricos, desmatamento e biodiversidade."),
    ("Energia", "Energia elétrica, petróleo e gás, combustíveis, energias renováveis, tarifas de energia, biocombustíveis, mineração e hidrelétricas."),
    ("Agronegócio", "Agricultura, pecuária, agrotóxicos, crédito rural, terras rurais, exportações do agro, defesa agropecuária e produtores rurais."),
    ("Segurança Pública", "Crimes, penas, código penal, polícia, armas, sistema prisional, violência, segurança pública e processo penal."),
    ("Educação", "Educação básica e superior, escolas, universidades, professores, ensino, financiamento educacional e currículo."),
    ("Administração Pública", "Servidores públicos, concursos, organização do Estado, licitações e contratos, eleições, partidos políticos e gestão pública."),
]
TEMAS_CRITICOS = ["Tributário & Fiscal", "Tecnologia & IA", "Trabalhista", "Energia"]
