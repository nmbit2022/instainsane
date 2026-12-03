"""
Backtest de ENTRADAS intradía (day trading) para el oro (o cualquier activo).

Prueba 4 formas de entrar, con datos de velas intradía (15m, 5m...), y te dice
cuál tiene VENTAJA REAL (esperanza positiva en R), con el spread ya descontado:

  1) quiebre   : el precio rompe el máximo/mínimo de las últimas N barras.
  2) pullback  : en tendencia, el precio retrocede a la EMA20 y la rechaza.
  3) vwap      : el precio vuelve al VWAP del día y lo rechaza (sigue la tendencia).
  4) barrido   : el precio pincha un extremo reciente (caza stops) y se da vuelta.

Uso:
  # 1) Bajá velas de 15 minutos (Yahoo da ~60 días en 5m/15m):
  python fetch_intraday.py --interval 15m --out data/gold_15m.csv

  # 2) Backtest de todas las estrategias:
  python backtest_intradia.py --data data/gold_15m.csv

  # Solo a favor de un sesgo (p. ej. hoy el sistema marca SHORT):
  python backtest_intradia.py --data data/gold_15m.csv --sesgo short

  # ¿Qué entrada hay AHORA mismo (última vela)?
  python backtest_intradia.py --data data/gold_15m.csv --vivo
"""
from __future__ import annotations

import argparse
import os

import numpy as np

from engine.indicators import atr, ema
from engine.intraday import (_trade, _trade_atr, cargar_intradia, metricas,
                             simular, vwap)


# --------------------------------------------------------------------------
# Las 4 estrategias de entrada. Cada una devuelve una lista de señales.
# --------------------------------------------------------------------------
def est_quiebre(df, n=20, k_stop=1.0, rr=1.5):
    """Rompe el máx/mín de las últimas n barras -> entra a favor de la ruptura."""
    hi = df["High"].shift(1).rolling(n, min_periods=n).max()
    lo = df["Low"].shift(1).rolling(n, min_periods=n).min()
    a = atr(df, 14)
    out = []
    for i in range(n + 14, len(df)):
        c = df["Close"].iloc[i]
        ai = a.iloc[i]
        if np.isnan(ai) or np.isnan(hi.iloc[i]) or np.isnan(lo.iloc[i]):
            continue
        if c > hi.iloc[i]:
            t = _trade_atr(i, 1, c, ai, k_stop, rr, "quiebre")
            if t:
                out.append(t)
        elif c < lo.iloc[i]:
            t = _trade_atr(i, -1, c, ai, k_stop, rr, "quiebre")
            if t:
                out.append(t)
    return out


def est_pullback(df, k_stop=1.0, rr=1.5):
    """En tendencia (EMA20 vs EMA50), retroceso a la EMA20 con vela de rechazo."""
    e20 = ema(df["Close"], 20)
    e50 = ema(df["Close"], 50)
    a = atr(df, 14)
    out = []
    for i in range(50 + 14, len(df)):
        if np.isnan(e50.iloc[i]) or np.isnan(a.iloc[i]):
            continue
        o, h, l, c = (df["Open"].iloc[i], df["High"].iloc[i],
                      df["Low"].iloc[i], df["Close"].iloc[i])
        up = e20.iloc[i] > e50.iloc[i]
        dn = e20.iloc[i] < e50.iloc[i]
        # Largo: tendencia arriba, la vela tocó la EMA20 por abajo y cerró verde encima.
        if up and l <= e20.iloc[i] and c > e20.iloc[i] and c > o:
            t = _trade_atr(i, 1, c, a.iloc[i], k_stop, rr, "pullback")
            if t:
                out.append(t)
        # Corto: tendencia abajo, la vela tocó la EMA20 por arriba y cerró roja debajo.
        elif dn and h >= e20.iloc[i] and c < e20.iloc[i] and c < o:
            t = _trade_atr(i, -1, c, a.iloc[i], k_stop, rr, "pullback")
            if t:
                out.append(t)
    return out


def est_vwap(df, k_stop=1.0, rr=1.5):
    """El precio vuelve al VWAP del día y lo rechaza, a favor de la tendencia (EMA50)."""
    v = vwap(df)
    e50 = ema(df["Close"], 50)
    a = atr(df, 14)
    out = []
    for i in range(50 + 14, len(df)):
        if np.isnan(e50.iloc[i]) or np.isnan(a.iloc[i]) or np.isnan(v.iloc[i]):
            continue
        o, h, l, c = (df["Open"].iloc[i], df["High"].iloc[i],
                      df["Low"].iloc[i], df["Close"].iloc[i])
        # Tendencia abajo (precio bajo EMA50): rebota al VWAP y lo rechaza -> corto.
        if c < e50.iloc[i] and h >= v.iloc[i] and c < v.iloc[i] and c < o:
            t = _trade_atr(i, -1, c, a.iloc[i], k_stop, rr, "vwap")
            if t:
                out.append(t)
        # Tendencia arriba: cae al VWAP y lo rechaza -> largo.
        elif c > e50.iloc[i] and l <= v.iloc[i] and c > v.iloc[i] and c > o:
            t = _trade_atr(i, 1, c, a.iloc[i], k_stop, rr, "vwap")
            if t:
                out.append(t)
    return out


def est_barrido(df, n=10, rr=1.5, colchon=0.1):
    """Barrido de liquidez: pincha el extremo de n barras y cierra del otro lado."""
    hh = df["High"].shift(1).rolling(n, min_periods=n).max()
    ll = df["Low"].shift(1).rolling(n, min_periods=n).min()
    a = atr(df, 14)
    out = []
    for i in range(n + 14, len(df)):
        if np.isnan(hh.iloc[i]) or np.isnan(ll.iloc[i]) or np.isnan(a.iloc[i]):
            continue
        h, l, c = df["High"].iloc[i], df["Low"].iloc[i], df["Close"].iloc[i]
        # Pinchó arriba del máximo reciente pero cerró por debajo -> corto (stop sobre el pico).
        if h > hh.iloc[i] and c < hh.iloc[i]:
            stop = h + colchon * a.iloc[i]
            t = _trade(i, -1, c, stop, rr, "barrido")
            if t:
                out.append(t)
        # Pinchó abajo del mínimo reciente pero cerró por encima -> largo (stop bajo el piso).
        elif l < ll.iloc[i] and c > ll.iloc[i]:
            stop = l - colchon * a.iloc[i]
            t = _trade(i, 1, c, stop, rr, "barrido")
            if t:
                out.append(t)
    return out


def est_pullback_suave(df, k_stop=1.0, rr=1.5, cerca=0.6):
    """Pullback MÁS flexible (da MÁS entradas): en tendencia, entra en cuanto una
    vela cierra a favor CERCA de la EMA20 (no exige que la pinche con mecha)."""
    e20 = ema(df["Close"], 20)
    e50 = ema(df["Close"], 50)
    a = atr(df, 14)
    out = []
    for i in range(50 + 14, len(df)):
        if np.isnan(e50.iloc[i]) or np.isnan(a.iloc[i]):
            continue
        o, c = df["Open"].iloc[i], df["Close"].iloc[i]
        up = e20.iloc[i] > e50.iloc[i]
        dn = e20.iloc[i] < e50.iloc[i]
        dist = abs(c - e20.iloc[i])
        if up and c > o and c > e50.iloc[i] and dist <= cerca * a.iloc[i]:
            t = _trade_atr(i, 1, c, a.iloc[i], k_stop, rr, "pullback_suave")
            if t:
                out.append(t)
        elif dn and c < o and c < e50.iloc[i] and dist <= cerca * a.iloc[i]:
            t = _trade_atr(i, -1, c, a.iloc[i], k_stop, rr, "pullback_suave")
            if t:
                out.append(t)
    return out


def est_continuacion(df, n=6, k_stop=1.0, rr=1.5):
    """Continuación de tendencia (da MÁS entradas): en tendencia, entra cuando el
    precio ROMPE el máx/mín de las últimas n velas a favor de la tendencia. Momentum."""
    e20 = ema(df["Close"], 20)
    e50 = ema(df["Close"], 50)
    a = atr(df, 14)
    hi = df["High"].shift(1).rolling(n, min_periods=n).max()
    lo = df["Low"].shift(1).rolling(n, min_periods=n).min()
    out = []
    for i in range(50 + 14, len(df)):
        if np.isnan(e50.iloc[i]) or np.isnan(a.iloc[i]) or np.isnan(hi.iloc[i]):
            continue
        c = df["Close"].iloc[i]
        up = e20.iloc[i] > e50.iloc[i] and c > e20.iloc[i]
        dn = e20.iloc[i] < e50.iloc[i] and c < e20.iloc[i]
        if up and c > hi.iloc[i]:
            t = _trade_atr(i, 1, c, a.iloc[i], k_stop, rr, "continuacion")
            if t:
                out.append(t)
        elif dn and c < lo.iloc[i]:
            t = _trade_atr(i, -1, c, a.iloc[i], k_stop, rr, "continuacion")
            if t:
                out.append(t)
    return out


ESTRATEGIAS = {
    "quiebre": est_quiebre,
    "pullback": est_pullback,
    "pullback_suave": est_pullback_suave,
    "continuacion": est_continuacion,
    "vwap": est_vwap,
    "barrido": est_barrido,
}


# --------------------------------------------------------------------------
# Informe
# --------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description="Backtest de entradas intradía.")
    ap.add_argument("--data", default="data/gold_15m.csv")
    ap.add_argument("--spread", type=float, default=0.30,
                    help="Costo por operación en dólares de precio (oro ~0.20-0.40).")
    ap.add_argument("--rr", type=float, default=1.5, help="Relación objetivo/stop.")
    ap.add_argument("--max-barras", type=int, default=48,
                    help="Máx. de velas que se mantiene abierta antes de salir a mercado.")
    ap.add_argument("--sesgo", choices=["long", "short", "ambos"], default="ambos",
                    help="Filtrar entradas a favor de un sesgo (p. ej. el de senal.py).")
    ap.add_argument("--vivo", action="store_true",
                    help="En vez de backtest, muestra qué entrada hay en la última vela.")
    args = ap.parse_args()

    if not os.path.exists(args.data):
        raise SystemExit(f"No existe {args.data}.\n"
                         f"Bajá datos con: python fetch_intraday.py --interval 15m "
                         f"--out {args.data}")

    df = cargar_intradia(args.data)
    sesgo_n = {"long": 1, "short": -1, "ambos": 0}[args.sesgo]
    ndias = df["Datetime"].dt.date.nunique()

    if args.vivo:
        _modo_vivo(df, args.rr)
        return

    print("=" * 74)
    print(f"  BACKTEST DE ENTRADAS INTRADÍA · {args.data}")
    print(f"  {len(df)} velas · {ndias} días · spread {args.spread} · R:R 1:{args.rr}"
          f" · sesgo {args.sesgo}")
    print("=" * 74)
    print(f"{'Estrategia':>10} | {'Trades':>6} | {'% acierto':>9} | "
          f"{'Esperanza':>10} | {'Prof.Factor':>11} | {'Total':>8}")
    print("-" * 74)

    resumen = []
    for nombre, fn in ESTRATEGIAS.items():
        señales = fn(df)
        trades = simular(df, señales, spread=args.spread,
                         max_barras=args.max_barras, sesgo=sesgo_n)
        m = metricas(trades)
        if m["n"] == 0:
            print(f"{nombre:>10} | {'(sin operaciones en el período/sesgo)':>50}")
            continue
        pf = "∞" if m["pf"] == float("inf") else f"{m['pf']:.2f}"
        print(f"{nombre:>10} | {m['n']:>6} | {m['wr']:>8.1f}% | "
              f"{m['esperanza']:>+9.2f}R | {pf:>11} | {m['total_r']:>+7.1f}R")
        resumen.append((nombre, m))

    print("=" * 74)
    print("\nLectura honesta:")
    print("  · Esperanza = cuánto ganás, en promedio, por operación, medido en R")
    print("    (1R = tu riesgo). Positiva = ventaja; negativa = perdés con el tiempo.")
    print("  · Profit Factor = dólares ganados / dólares perdidos. >1 gana; >1.5 es bueno.")
    print("  · % acierto alto NO alcanza si las pérdidas son grandes: mirá la esperanza.")
    if resumen:
        mejor = max(resumen, key=lambda x: x[1]["esperanza"])
        m = mejor[1]
        if m["esperanza"] > 0:
            print(f"\n  → La de mejor ventaja acá: '{mejor[0]}' "
                  f"({m['esperanza']:+.2f}R por trade, {m['wr']:.0f}% acierto).")
        else:
            print("\n  → Ninguna muestra ventaja clara en este período. "
                  "NO es para descartarlas: probá otro intervalo/sesgo o más datos.")
    print("\n  Ojo: 60 días de 15m es una muestra chica. Es un indicio, no una verdad.")


def _modo_vivo(df, rr):
    """¿Qué entrada dispara la ÚLTIMA vela? Para decidir en el momento."""
    i = len(df) - 1
    precio = df["Close"].iloc[i]
    hora = df["Datetime"].iloc[i]
    print("=" * 66)
    print(f"  ENTRADA AHORA  ·  {df.get('Datetime').iloc[i]}  ·  precio {precio:,.2f}")
    print("  (hora en UTC — restá 3h para hora de Argentina)")
    print("=" * 66)

    disparos = []
    for nombre, fn in ESTRATEGIAS.items():
        for s in fn(df):
            if s["i"] == i:
                disparos.append((nombre, s))

    if not disparos:
        print("  Ninguna estrategia dispara en la última vela.")
        print("  = no hay entrada de calidad en ESTE momento. Esperá la próxima vela.")
        print("\n  (Esto es bueno: evita que entres por ansiedad. El 'no' también opera.)")
        return

    for nombre, s in disparos:
        lado = "🟢 LONG" if s["dir"] == 1 else "🔴 SHORT"
        print(f"\n  {lado}  por '{nombre}'")
        print(f"     entrada ~{s['entrada']:,.2f} · stop {s['stop']:,.2f} "
              f"· objetivo {s['target']:,.2f}")
        print(f"     riesgo {abs(s['entrada']-s['stop']):,.2f} pts · "
              f"objetivo {abs(s['target']-s['entrada']):,.2f} pts (R:R 1:{rr})")
    print("\n  Confirmá con el sesgo del día (python senal.py). Operá solo si coinciden.")


if __name__ == "__main__":
    main()
