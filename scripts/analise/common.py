import pathlib, sys
import numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30); pd.set_option("display.max_rows", 200)
DB = pathlib.Path(__file__).resolve().parents[2] / "data" / "raw" / "analise"
def t(name): return pd.read_pickle(DB / f"{name}.pkl")
