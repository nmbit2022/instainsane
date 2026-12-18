"""
EXPONENTE DE HURST del ORO — ¿tendencia o rango?

Idea (en criollo): antes de operar conviene saber en qué "modo" está el oro.
El exponente de Hurst (H) mide si los movimientos se ENVIONAN (tendencia) o se
DEVUELVEN (reversión), con estadística pura — sin humo cuántico.

Cómo se lee H:
  • H > 0.55  → TENDENCIA 🏃  (persistente: lo que sube tiende a seguir subiendo)
                → operá A FAVOR del movimiento; fadear ciego los extremos PIERDE.
  • H ≈ 0.50  → AZAR 🎲       (camino aleatorio: sin ventaja de dirección)
                → solo setups muy claros; no fuerces nada.
  • H < 0.45  → RANGO ↔️      (anti-persistente: los extremos vuelven a la media)
                → fadear los bordes de vuelta a la media tiene respaldo.

Cómo lo mide (método de la "función de estructura"):
  Para varios desfases τ (2, 3, 4, … velas) calcula el RMS de los cambios de
  precio (en log) a ese desfase. En una serie con exponente H se cumple
        RMS(τ)  ∝  τ^H
  así que H es la pendiente de log(RMS) contra log(τ). Para un camino aleatorio
  esa pendiente da 0.5; arriba = tendencia, abajo = reversión.

Además compara la HISTORIA COMPLETA con las ÚLTIMAS velas (--reciente) para ver
si el oro cambió de modo (p.ej. pasó de rango a tendencia).

Uso (PowerShell, desde la carpeta trading-agents):
    python hurst_oro.py                        # todos los marcos, datos en vivo
    python hurst_oro.py --tf diario 1h         # solo algunos marcos
    python hurst_oro.py --reciente 200         # ventana reciente de 200 velas
    python hurst_oro.py --csv data/gold_sample.csv --nombre "Diario (archivo)"

NO es una orden de compra/venta: es contexto. Vos decidís.
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd


# --------------------------------------------------------------------------
# Núcleo: exponente de Hurst por el método de la función de estructura
# --------------------------------------------------------------------------
def hurst(precios: np.ndarray, max_lag: int = 50) -> float:
    """
    Estima el exponente de Hurst sobre una serie de precios.
    Devuelve NaN si no hay datos suficientes o la serie es degenerada.
    """
    p = np.asarray(precios, dtype=float)
    p = p[np.isfinite(p)]
    n = len(p)
    if n < 60 or np.any(p <= 0):
        # si hay precios no positivos no podemos usar log; probamos sin log
        serie = p
    else:
        serie = np.log(p)
    if n < 60:
        return float("nan")

    top = min(max_lag, n // 4)
    if top < 4:
        return float("nan")

    lags = np.arange(2, top + 1)
    rms = []
    buenos = []
    for lag in lags:
        dif = serie[lag:] - serie[:-lag]
        val = np.sqrt(np.mean(dif * dif))
        if np.isfinite(val) and val > 0:
            rms.append(val)
            buenos.append(lag)
    if len(buenos) < 4:
        return float("nan")

    pend = np.polyfit(np.log(buenos), np.log(rms), 1)[0]
    return float(pend)


def modo(h: float) -> tuple[str, str]:
    """Devuelve (etiqueta, emoji) según el valor de Hurst."""
    if not np.isfinite(h):
        return ("sin dato", "—")
    if h >= 0.60:
        return ("TENDENCIA fuerte", "🏃🏃")
    if h > 0.55:
        return ("TENDENCIA", "🏃")
    if h >= 0.45:
        return ("AZAR (rango flojo)", "🎲")
    if h > 0.40:
        return ("REVERSIÓN", "↔️")
    return ("REVERSIÓN fuerte", "↔️↔️")


# --------------------------------------------------------------------------
# Informe por timeframe
# --------------------------------------------------------------------------
def analizar(df: pd.DataFrame, nombre: str, max_lag: int, reciente: int):
    df = df.dropna(subset=["Close"]).reset_index(drop=True)
    n = len(df)
    print(f"\n━━━ {nombre} ━━━")
    if n < 120:
        print(f"  (pocos datos: {n} velas · se necesitan ~120+ para una estimación decente)")
        return None

    precios = df["Close"].to_numpy(float)
    px = precios[-1]
    h_full = hurst(precios, max_lag)
    h_rec = hurst(precios[-reciente:], max_lag) if n >= reciente else float("nan")

    et_full, em_full = modo(h_full)
    print(f"  Precio: {px:,.1f}   velas: {n}")
    print(f"  Hurst (toda la historia, {n} velas):  {h_full:.3f}  → {et_full} {em_full}")
    if np.isfinite(h_rec):
        et_rec, em_rec = modo(h_rec)
        print(f"  Hurst (últimas {reciente} velas):        {h_rec:.3f}  → {et_rec} {em_rec}")
        if np.isfinite(h_full):
            dif = h_rec - h_full
            if dif >= 0.05:
                print(f"    ↑ se volvió MÁS tendencial que su historia (Δ{dif:+.3f}).")
            elif dif <= -0.05:
                print(f"    ↓ se volvió MÁS reversivo/lateral que su historia (Δ{dif:+.3f}).")
            else:
                print(f"    ≈ mismo modo que su historia (Δ{dif:+.3f}).")
    else:
        print(f"  Hurst (últimas {reciente} velas):        — (pocos datos)")

    # Lectura en criollo (usa la ventana reciente si está, si no la completa)
    h_ref = h_rec if np.isfinite(h_rec) else h_full
    print("  Lectura:", _lectura(h_ref))
    return {"nombre": nombre, "h_full": h_full, "h_rec": h_rec}


def _lectura(h: float) -> str:
    if not np.isfinite(h):
        return "sin datos suficientes."
    if h > 0.55:
        return ("el oro está en MODO CORREDOR. Operá A FAVOR de la tendencia "
                "(EMA20 vs EMA50). Fadear ciego los extremos pierde: en el borde, "
                "exigí vela de rechazo clara + stop corto.")
    if h >= 0.45:
        return ("modo AZAR: sin ventaja clara de dirección. Operá solo bordes "
                "muy limpios o quedate afuera.")
    return ("modo RANGO: los extremos tienden a volver a la media. Fadear los "
            "bordes (soporte/resistencia) de vuelta al medio tiene respaldo.")


def resumen_final(resultados: list):
    vals = [r for r in resultados if r and np.isfinite(r.get("h_rec", float("nan")))]
    if not vals:
        vals = [r for r in resultados if r and np.isfinite(r.get("h_full", float("nan")))]
    if not vals:
        print("\n  (sin estimaciones para resumir)")
        return
    print("\n  ── Veredicto multi-marco ──")
    def h_de(r):
        return r.get("h_rec") if np.isfinite(r.get("h_rec", float("nan"))) else r["h_full"]
    tend = sum(1 for r in vals if h_de(r) > 0.55)
    rev = sum(1 for r in vals if h_de(r) < 0.45)
    azar = sum(1 for r in vals if 0.45 <= h_de(r) <= 0.55)
    tot = len(vals)
    if tend > rev and tend > azar:
        print(f"  • Mayoría de marcos en TENDENCIA ({tend}/{tot}). El oro envión manda:")
        print("    seguí la dirección, no faddees de una. En el borde: rechazo claro + stop corto.")
    elif rev > tend and rev > azar:
        print(f"  • Mayoría de marcos en REVERSIÓN/RANGO ({rev}/{tot}).")
        print("    Fadear los bordes de vuelta a la media tiene respaldo; cuidado con perseguir.")
    elif azar >= tot - azar:
        print(f"  • Mayoría en AZAR / casi camino aleatorio ({azar}/{tot}): el oro NO tiene")
        print("    una ventaja direccional fuerte. Tu edge NO viene de una deriva, viene de los")
        print("    BORDES y la vela de rechazo. Sin un borde claro → no operar.")
    else:
        print(f"  • Marcos mezclados (tendencia {tend}, azar {azar}, rango {rev}, de {tot}).")
        print("    Manda el intradía: mirá el modo del marco en el que operás.")


# --------------------------------------------------------------------------
# Descarga de datos (yfinance) — mismo esquema que amd_oro.py / mapa_reversion.py
# --------------------------------------------------------------------------
TF_CONFIG = {
    "semanal": ("Semanal", "1wk", "10y", None),
    "diario":  ("Diario",  "1d",  "10y",  None),
    "4h":      ("4 horas", "60m", "720d", "4h"),
    "1h":      ("1 hora",  "60m", "720d", None),
    "15m":     ("15 min",  "15m", "59d",  None),
}


def resample_ohlc(df: pd.DataFrame, regla: str) -> pd.DataFrame:
    g = df.set_index("Datetime").resample(regla).agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
    return g.dropna(subset=["Open"]).reset_index()


def bajar(interval: str, period: str, resample: str | None):
    import yfinance as yf
    df = yf.download("GC=F", period=period, interval=interval,
                     progress=False, auto_adjust=False)
    if df is None or df.empty:
        raise RuntimeError("yfinance no devolvió datos")
    if hasattr(df.columns, "nlevels") and df.columns.nlevels > 1:
        df.columns = df.columns.get_level_values(0)
    df = df.reset_index()
    df = df.rename(columns={df.columns[0]: "Datetime"})
    if "Volume" not in df.columns:
        df["Volume"] = 0.0
    df = df[["Datetime", "Open", "High", "Low", "Close", "Volume"]]
    if resample:
        df = resample_ohlc(df, resample)
    return df


def main() -> int:
    ap = argparse.ArgumentParser(description="Exponente de Hurst del oro (tendencia vs rango).")
    ap.add_argument("--tf", nargs="+", default=["semanal", "diario", "4h", "1h", "15m"],
                    help="Marcos: semanal diario 4h 1h 15m")
    ap.add_argument("--reciente", type=int, default=250,
                    help="Tamaño de la ventana reciente a comparar (default 250 velas).")
    ap.add_argument("--max-lag", type=int, default=50, dest="max_lag",
                    help="Desfase máximo para la regresión de Hurst (default 50).")
    ap.add_argument("--csv", default=None, help="Analizar un CSV local (offline).")
    ap.add_argument("--nombre", default="Archivo", help="Nombre del marco al usar --csv.")
    args = ap.parse_args()

    print("=" * 70)
    print(" EXPONENTE DE HURST DEL ORO  ·  ¿tendencia o rango?")
    print(" H>0.55 tendencia 🏃 · H≈0.50 azar 🎲 · H<0.45 rango ↔️ · contexto, NO una orden")
    print("=" * 70)

    if args.csv:
        df = pd.read_csv(args.csv)
        col = "Datetime" if "Datetime" in df.columns else df.columns[0]
        df = df.rename(columns={col: "Datetime"})
        r = analizar(df, args.nombre, args.max_lag, args.reciente)
        resumen_final([r])
        return 0

    resultados = []
    for tf in args.tf:
        if tf not in TF_CONFIG:
            print(f"  (marco desconocido: {tf})")
            continue
        nombre, interval, period, rs = TF_CONFIG[tf]
        try:
            df = bajar(interval, period, rs)
            resultados.append(analizar(df, nombre, args.max_lag, args.reciente))
        except Exception as exc:  # noqa: BLE001
            print(f"\n━━━ {nombre} ━━━\n  ERROR al bajar/analizar: {exc}")

    resumen_final(resultados)

    print("\n" + "=" * 70)
    print("  Cómo usarlo:")
    print("  1) Mirá el Hurst RECIENTE del marco en el que operás.")
    print("  2) H>0.55 → modo tendencia: andá a favor del envión, no faddees ciego.")
    print("  3) H<0.45 → modo rango: fadear los bordes de vuelta a la media tiene respaldo.")
    print("  4) H≈0.50 → azar: solo setups muy limpios, o afuera.")
    print("  ⚠️  Es contexto estadístico. Necesitás igual tu vela de rechazo y tu stop.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
