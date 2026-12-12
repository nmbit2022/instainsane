"""
MAPA DE REVERSIÓN del ORO — ¿dónde se da vuelta el precio?

Idea (en criollo): tu modelo ganador dice "operá los BORDES, no el medio".
Este script le pone NÚMEROS a esa intuición con estadística pura (econofísica
de andar por casa, sin humo cuántico).

Cómo lo mide:
  1) En cada vela calcula a cuántos ATR está el Close de la EMA20.
        distancia = (Close − EMA20) / ATR      (en "cuántos ATR")
     • distancia POSITIVA = precio ARRIBA de la media (estirado al alza).
     • distancia NEGATIVA = precio ABAJO de la media (estirado a la baja).
  2) Agrupa todas las velas de la historia en "cajones" por esa distancia
        (0–0.5 ATR, 0.5–1, 1–1.5, 1.5–2, 2–2.5, 2.5–3, 3+).
  3) Para cada cajón mira QUÉ PASÓ en las próximas H velas:
        • % de veces que VOLVIÓ a la media (reversión),
        • cuánto se movió A FAVOR de un "fade" (volver a la media), en ATR,
        • cuánto se movió EN CONTRA (siguió estirándose), en ATR,
        • la "ventaja" = a favor − en contra.

Cómo se lee:
  • Si en los cajones LEJOS (≥2 ATR) la reversión es alta y la ventaja positiva,
    tenés respaldo estadístico para FADEAR los extremos = operar el borde de
    vuelta a la media (tu patrón).
  • Si en el cajón del MEDIO (0–0.5 ATR) la ventaja es ~0, es la prueba de por
    qué NO se opera en el medio del rango.

Uso (PowerShell, desde la carpeta trading-agents):
    python mapa_reversion.py                       # todos los marcos, datos en vivo
    python mapa_reversion.py --tf diario 1h        # solo algunos marcos
    python mapa_reversion.py --horizonte 12        # mirar 12 velas hacia adelante
    python mapa_reversion.py --csv data/gold_sample.csv --nombre "Diario (archivo)"

NO es una orden de compra/venta: es contexto estadístico. Vos decidís.
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd


# --------------------------------------------------------------------------
# Indicadores base (inline, para que corra solo)
# --------------------------------------------------------------------------
def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    h, l, c = df["High"], df["Low"], df["Close"]
    pc = c.shift(1)
    tr = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


# --------------------------------------------------------------------------
# Cajones de distancia (en ATR)
# --------------------------------------------------------------------------
BORDES = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, np.inf]


def etiqueta_cajon(k: int) -> str:
    lo, hi = BORDES[k], BORDES[k + 1]
    return f"{lo:.1f}–{hi:.1f} ATR" if np.isfinite(hi) else f"{lo:.1f}+ ATR"


def cajon_de(mag: float) -> int:
    for k in range(len(BORDES) - 1):
        if BORDES[k] <= mag < BORDES[k + 1]:
            return k
    return len(BORDES) - 2


# --------------------------------------------------------------------------
# Núcleo: medir reversión por cajón, separando arriba / abajo de la media
# --------------------------------------------------------------------------
def mapa(df: pd.DataFrame, ema_n: int = 20, atr_n: int = 14,
         horizonte: int = 10, umbral_toque: float = 0.25):
    """
    Devuelve, por lado ('arriba'/'abajo') y por cajón, las estadísticas de qué
    pasó en las próximas `horizonte` velas. 'arriba' = precio sobre la EMA
    (un fade sería CORTO); 'abajo' = precio bajo la EMA (un fade sería LARGO).
    """
    c = df["Close"].to_numpy(float)
    h = df["High"].to_numpy(float)
    l = df["Low"].to_numpy(float)
    e = ema(df["Close"], ema_n).to_numpy(float)
    a = atr(df, atr_n).to_numpy(float)
    n = len(df)

    dist = (c - e) / a                      # distancia firmada, en ATR
    nc = len(BORDES) - 1

    def nuevo():
        return {"n": 0, "rev": 0, "fav": [], "adv": []}

    lados = {"arriba": [nuevo() for _ in range(nc)],
             "abajo": [nuevo() for _ in range(nc)]}

    for i in range(max(ema_n, atr_n), n - horizonte):
        d = dist[i]
        if not np.isfinite(d) or a[i] <= 0:
            continue
        lado = "arriba" if d > 0 else "abajo"
        mag = abs(d)
        k = cajon_de(mag)
        est = lados[lado][k]
        est["n"] += 1

        win_h = h[i + 1:i + 1 + horizonte]
        win_l = l[i + 1:i + 1 + horizonte]
        fut_d = dist[i + 1:i + 1 + horizonte]

        # ¿retrocedió al menos la MITAD del camino a la media? (medida justa,
        # comparable entre cajones: no castiga a los lejanos por tener más camino)
        objetivo = max(d / 2.0, umbral_toque) if d > 0 else min(d / 2.0, -umbral_toque)
        if lado == "arriba":
            revirtio = np.any((fut_d <= objetivo))
            fav = (c[i] - win_l.min()) / a[i]       # a favor del fade = bajar hacia la media
            adv = (win_h.max() - c[i]) / a[i]       # en contra = seguir subiendo
        else:
            revirtio = np.any((fut_d >= objetivo))
            fav = (win_h.max() - c[i]) / a[i]       # a favor del fade = subir hacia la media
            adv = (c[i] - win_l.min()) / a[i]       # en contra = seguir bajando

        est["rev"] += int(bool(revirtio))
        est["fav"].append(fav)
        est["adv"].append(adv)

    return lados


def _fmt_fila(etq: str, est: dict) -> str:
    n = est["n"]
    if n == 0:
        return f"     {etq:<12} |     0 |    —   |    —   |    —   |    —"
    rev = 100.0 * est["rev"] / n
    fav = float(np.mean(est["fav"]))
    adv = float(np.mean(est["adv"]))
    edge = fav - adv
    flag = "  ⬅ fuerte" if (n >= 25 and rev >= 55 and edge >= 0.2) else ""
    return (f"     {etq:<12} | {n:>5} | {rev:>5.0f}% | {fav:>5.2f} | {adv:>5.2f} | "
            f"{edge:>+5.2f}{flag}")


def imprimir_lado(titulo: str, cajones: list, fade: str):
    print(f"\n  {titulo}  (un fade = {fade})")
    print("     cajón        |     n | retro | favor | contra | ventaja")
    print("     (retro = % que retrocedió ≥½ hacia la media · favor/contra/ventaja en ATR)")
    print("     " + "-" * 60)
    for k in range(len(cajones)):
        print(_fmt_fila(etiqueta_cajon(k), cajones[k]))


def veredicto(lados: dict, horizonte: int):
    """Mensaje en criollo a partir de los cajones lejanos vs el del medio."""
    print("\n  ── Lectura ──")
    for lado, fade in (("arriba", "CORTO que vuelve a la media"),
                       ("abajo", "LARGO que vuelve a la media")):
        caj = lados[lado]
        # cajón "extremo": junta 2.0+ (índices 4,5,6)
        n_ext = sum(caj[k]["n"] for k in (4, 5, 6))
        rev_ext = sum(caj[k]["rev"] for k in (4, 5, 6))
        fav_ext = [x for k in (4, 5, 6) for x in caj[k]["fav"]]
        adv_ext = [x for k in (4, 5, 6) for x in caj[k]["adv"]]
        medio = caj[0]  # 0–0.5 ATR
        lado_txt = "ARRIBA de la EMA20 (estirado al alza)" if lado == "arriba" \
            else "ABAJO de la EMA20 (estirado a la baja)"
        if n_ext >= 20:
            rev = 100.0 * rev_ext / n_ext
            edge = float(np.mean(fav_ext)) - float(np.mean(adv_ext))
            print(f"  • Cuando el oro quedó ≥2 ATR {lado_txt}:")
            print(f"      retrocedió ≥½ hacia la media el {rev:.0f}% de las veces en "
                  f"{horizonte} velas (n={n_ext}); ventaja del fade = {edge:+.2f} ATR.")
            if edge >= 0.2 and rev >= 55:
                print(f"      → respaldo para FADEAR el extremo ({fade}). Es tu patrón del borde.")
            elif edge <= -0.15:
                print(f"      → TRAMPA: aunque casi siempre retrocede un poco, el fade PIERDE "
                      f"({edge:+.2f} ATR). Cuando NO vuelve, se va MUY lejos en contra (cola gorda del")
                print("        momentum). Lección: no fadees de una un extremo del oro. O vas a FAVOR del")
                print("        envión, o exigís vela de rechazo MUY clara + stop corto para cortar la cola.")
            else:
                print("      → señal mixta: a veces vuelve, a veces sigue. Pedí confirmación (vela de rechazo).")
        else:
            print(f"  • {lado_txt}: pocos casos extremos (n={n_ext}) para concluir.")
        if medio["n"] >= 20:
            edge_m = float(np.mean(medio["fav"])) - float(np.mean(medio["adv"]))
            print(f"  • En el MEDIO (0–0.5 ATR de la EMA): ventaja ≈ {edge_m:+.2f} ATR "
                  f"(n={medio['n']}) → por esto NO se opera el medio.")


# --------------------------------------------------------------------------
# Informe por timeframe
# --------------------------------------------------------------------------
def analizar(df: pd.DataFrame, nombre: str, ema_n: int, atr_n: int,
             horizonte: int):
    df = df.dropna(subset=["Open", "High", "Low", "Close"]).reset_index(drop=True)
    if len(df) < max(ema_n, atr_n) + horizonte + 30:
        print(f"\n━━━ {nombre} ━━━\n  (pocos datos: {len(df)} velas)")
        return None

    lados = mapa(df, ema_n, atr_n, horizonte)
    px = df["Close"].iloc[-1]
    e_now = ema(df["Close"], ema_n).iloc[-1]
    a_now = atr(df, atr_n).iloc[-1]
    d_now = (px - e_now) / a_now if a_now else float("nan")

    print(f"\n━━━ {nombre} ━━━")
    print(f"  Precio: {px:,.1f}   EMA{ema_n}: {e_now:,.1f}   ATR: {a_now:,.1f}")
    if np.isfinite(d_now):
        donde = "ARRIBA" if d_now > 0 else "ABAJO"
        print(f"  AHORA: el precio está a {abs(d_now):.2f} ATR {donde} de la EMA{ema_n} "
              f"→ cajón {etiqueta_cajon(cajon_de(abs(d_now)))}")
    print(f"  (horizonte: próximas {horizonte} velas · favor/contra en ATR · "
          f"ventaja = favor − contra)")

    imprimir_lado("PRECIO ARRIBA de la media", lados["arriba"],
                  "CORTO de vuelta a la media")
    imprimir_lado("PRECIO ABAJO de la media", lados["abajo"],
                  "LARGO de vuelta a la media")
    veredicto(lados, horizonte)

    return {"nombre": nombre, "d_now": d_now}


# --------------------------------------------------------------------------
# Descarga de datos (yfinance) — mismo esquema que amd_oro.py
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
    ap = argparse.ArgumentParser(description="Mapa de reversión del oro (dónde se da vuelta el precio).")
    ap.add_argument("--tf", nargs="+", default=["semanal", "diario", "4h", "1h", "15m"],
                    help="Marcos: semanal diario 4h 1h 15m")
    ap.add_argument("--horizonte", type=int, default=10, help="Velas hacia adelante a mirar (default 10).")
    ap.add_argument("--ema", type=int, default=20, help="Período de la EMA (default 20).")
    ap.add_argument("--atr", type=int, default=14, help="Período del ATR (default 14).")
    ap.add_argument("--csv", default=None, help="Analizar un CSV local (offline).")
    ap.add_argument("--nombre", default="Archivo", help="Nombre del marco al usar --csv.")
    args = ap.parse_args()

    print("=" * 70)
    print(" MAPA DE REVERSIÓN DEL ORO  ·  ¿dónde se da vuelta el precio?")
    print(" Estadística sobre la distancia a la EMA (en ATR) · contexto, NO una orden")
    print("=" * 70)

    if args.csv:
        df = pd.read_csv(args.csv)
        col = "Datetime" if "Datetime" in df.columns else df.columns[0]
        df = df.rename(columns={col: "Datetime"})
        analizar(df, args.nombre, args.ema, args.atr, args.horizonte)
        return 0

    for tf in args.tf:
        if tf not in TF_CONFIG:
            print(f"  (marco desconocido: {tf})")
            continue
        nombre, interval, period, rs = TF_CONFIG[tf]
        try:
            df = bajar(interval, period, rs)
            analizar(df, nombre, args.ema, args.atr, args.horizonte)
        except Exception as exc:  # noqa: BLE001
            print(f"\n━━━ {nombre} ━━━\n  ERROR al bajar/analizar: {exc}")

    print("\n" + "=" * 70)
    print("  Cómo usarlo en vivo:")
    print("  1) Mirá el 'AHORA' de cada marco: ¿en qué cajón está el precio?")
    print("  2) Si está en un cajón LEJANO (≥2 ATR) con reversión alta y ventaja +,")
    print("     es un borde estadístico: buscá tu vela de rechazo para el fade.")
    print("  3) Si está en el MEDIO (0–0.5 ATR), la estadística dice: no operes.")
    print("  ⚠️  Es contexto. Necesitás igual tu vela de rechazo y tu stop. Vos decidís.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
