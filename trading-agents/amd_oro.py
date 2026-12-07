"""
A.M.D. del ORO — Acumulación · Manipulación · Distribución (Wyckoff / smart money)
en VARIOS timeframes.

Idea (en criollo): el precio no se mueve al azar. El "dinero grande" (bancos,
institucionales) repite un ciclo:

   1) ACUMULACIÓN   -> compran barato en un rango lateral, después de una caída.
   2) MANIPULACIÓN  -> antes de arrancar, barren liquidez: un pinchazo falso que
                        rompe un soporte/resistencia, caza stops, y vuelve (spring
                        hacia arriba / upthrust hacia abajo).
   3) MARKUP        -> el precio sube (la tendencia alcista que vos querés surfear).
   4) DISTRIBUCIÓN  -> venden caro en un rango lateral, después de una subida.
   5) MARKDOWN      -> el precio baja.

Este script baja datos del oro (GC=F) en Semanal, Diario, 4h, 1h y 15m, y en cada
marco detecta, de forma mecánica y sin adivinar:

   • la TENDENCIA de fondo (EMA20 vs EMA50 + estructura de máximos/mínimos),
   • los RANGOS (consolidaciones) y si rompieron para arriba (acumulación) o para
     abajo (distribución),
   • los BARRIDOS de liquidez = manipulación (springs / upthrusts),
   • los CLÍMAX de volumen (posibles suelos/techos),
   • y la FASE ACTUAL del ciclo, con una lectura operativa.

Uso (PowerShell, desde la carpeta trading-agents):
    python amd_oro.py                 # todos los marcos, datos en vivo (yfinance)
    python amd_oro.py --tf diario 1h  # solo algunos marcos
    python amd_oro.py --csv data/gold_sample.csv --nombre "Diario (archivo)"  # offline

NO es una orden de compra/venta: es contexto. Vos tomás la decisión final.
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd


# --------------------------------------------------------------------------
# Indicadores base (inline, para que corra solo sin depender de nada)
# --------------------------------------------------------------------------
def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    h, l, c = df["High"], df["Low"], df["Close"]
    pc = c.shift(1)
    tr = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


# --------------------------------------------------------------------------
# Estructura: swings (fractales), tendencia
# --------------------------------------------------------------------------
def swings(df: pd.DataFrame, k: int = 2):
    """Marca swing highs / lows: un pico/valle con k velas más bajas/altas a cada lado."""
    H, L = df["High"].to_numpy(), df["Low"].to_numpy()
    n = len(df)
    sh, sl = np.zeros(n, bool), np.zeros(n, bool)
    for i in range(k, n - k):
        wh, wl = H[i - k:i + k + 1], L[i - k:i + k + 1]
        if H[i] == wh.max() and (wh == H[i]).sum() == 1:
            sh[i] = True
        if L[i] == wl.min() and (wl == L[i]).sum() == 1:
            sl[i] = True
    return sh, sl


def tendencia(df: pd.DataFrame):
    """Devuelve (texto, signo) de la tendencia de fondo según EMAs y estructura."""
    c = df["Close"]
    e20, e50 = ema(c, 20).iloc[-1], ema(c, 50).iloc[-1]
    if np.isnan(e50):
        return "indefinida (pocos datos)", 0
    sh, sl = swings(df)
    hi = df["High"].to_numpy()[sh][-3:]
    lo = df["Low"].to_numpy()[sl][-3:]
    hh = len(hi) >= 2 and hi[-1] > hi[-2]       # máximos más altos
    hl = len(lo) >= 2 and lo[-1] > lo[-2]       # mínimos más altos
    lh = len(hi) >= 2 and hi[-1] < hi[-2]
    ll = len(lo) >= 2 and lo[-1] < lo[-2]
    if e20 > e50:
        estruct = " · máximos y mínimos más ALTOS" if (hh and hl) else ""
        return f"ALCISTA (EMA20>EMA50){estruct}", 1
    else:
        estruct = " · máximos y mínimos más BAJOS" if (lh and ll) else ""
        return f"BAJISTA (EMA20<EMA50){estruct}", -1


# --------------------------------------------------------------------------
# Rangos (consolidaciones) y hacia dónde rompieron
# --------------------------------------------------------------------------
def detectar_rangos(df: pd.DataFrame, W: int = 20, min_dur: int = 8):
    """
    Detecta consolidaciones: zonas donde la volatilidad se comprime (el precio se
    'aquieta' lateral). Para cada rango informa soporte/resistencia, duración y
    hacia dónde ROMPIÓ (arriba = acumulación, abajo = distribución).
    """
    if len(df) < W * 3:
        return []
    H, L, C = df["High"], df["Low"], df["Close"]
    ancho = (H.rolling(W).max() - L.rolling(W).min()) / C          # ancho relativo
    med = ancho.rolling(W * 4, min_periods=W).median()
    comprim = (ancho < 0.75 * med).to_numpy()                       # zona apretada

    rangos, i, n = [], 0, len(df)
    while i < n:
        if comprim[i]:
            j = i
            while j < n and comprim[j]:
                j += 1
            a, b = max(0, i - W), j - 1                             # ventana del rango
            if b - a >= min_dur:
                sop = float(L.iloc[a:b + 1].min())
                res = float(H.iloc[a:b + 1].max())
                rotura, dir_ = "sigue abierto", 0
                for t in range(b + 1, min(b + 1 + W, n)):
                    if C.iloc[t] > res:
                        rotura, dir_ = "rompió al ALZA → fue ACUMULACIÓN", 1
                        break
                    if C.iloc[t] < sop:
                        rotura, dir_ = "rompió a la BAJA → fue DISTRIBUCIÓN", -1
                        break
                rangos.append({"a": a, "b": b, "sop": sop,
                               "res": res, "rotura": rotura, "dir": dir_})
            i = j
        else:
            i += 1
    return rangos


# --------------------------------------------------------------------------
# Manipulación: barridos de liquidez (springs / upthrusts)
# --------------------------------------------------------------------------
def detectar_barridos(df: pd.DataFrame, W: int = 15):
    """
    Barrido = manipulación. El precio pincha fuera de un extremo reciente (caza
    stops) pero CIERRA de vuelta adentro:
      • spring   = pincha debajo de un mínimo y cierra arriba  -> trampa bajista (alcista)
      • upthrust = pincha arriba de un máximo y cierra abajo   -> trampa alcista (bajista)
    """
    H, L, C = df["High"].to_numpy(), df["Low"].to_numpy(), df["Close"].to_numpy()
    out = []
    for i in range(W, len(df)):
        ref_low = L[i - W:i].min()
        ref_high = H[i - W:i].max()
        if L[i] < ref_low and C[i] > ref_low:
            out.append({"i": i, "tipo": "spring (barrido ABAJO)", "px": float(ref_low), "dir": 1})
        elif H[i] > ref_high and C[i] < ref_high:
            out.append({"i": i, "tipo": "upthrust (barrido ARRIBA)", "px": float(ref_high), "dir": -1})
    return out


# --------------------------------------------------------------------------
# Clímax de volumen (posibles suelos/techos del Wyckoff)
# --------------------------------------------------------------------------
def detectar_climax(df: pd.DataFrame, W: int = 20, k_vol: float = 2.0, k_rng: float = 1.5):
    """Vela con volumen y rango MUY por encima del promedio = clímax (pánico/euforia)."""
    if "Volume" not in df or df["Volume"].fillna(0).sum() <= 0:
        return []
    V = df["Volume"].astype(float)
    rng = (df["High"] - df["Low"])
    vmean = V.rolling(W).mean()
    rmean = rng.rolling(W).mean()
    out = []
    for i in range(W, len(df)):
        if V.iloc[i] > k_vol * vmean.iloc[i] and rng.iloc[i] > k_rng * rmean.iloc[i]:
            subio = df["Close"].iloc[i] >= df["Open"].iloc[i]
            out.append({"i": i, "x": V.iloc[i] / vmean.iloc[i],
                        "tipo": "clímax de COMPRA (posible techo)" if subio
                                else "clímax de VENTA (posible suelo)",
                        "dir": -1 if subio else 1})
    return out


# --------------------------------------------------------------------------
# Fase actual del ciclo
# --------------------------------------------------------------------------
def fase_actual(df, signo_tend, rangos, barridos):
    """Combina tendencia + compresión + barridos recientes para nombrar la fase."""
    c = df["Close"]
    e20, e50 = ema(c, 20).iloc[-1], ema(c, 50).iloc[-1]
    px = c.iloc[-1]
    a = atr(df).iloc[-1]
    recientes = [b for b in barridos if b["i"] >= len(df) - 12]
    springs = sum(1 for b in recientes if b["dir"] == 1)
    upth = sum(1 for b in recientes if b["dir"] == -1)

    # ¿hay un rango activo justo ahora (cerca del final)?
    rango_act = None
    if rangos and rangos[-1]["b"] >= len(df) - 10 and rangos[-1]["dir"] == 0:
        rango_act = rangos[-1]

    if rango_act:
        if signo_tend <= 0 or springs > upth:
            return ("🟢 ACUMULACIÓN", "Rango lateral tras bajar + barridos abajo. El dinero "
                    "grande junta compras. Sesgo: preparate para LARGOS si rompe el techo.")
        if signo_tend >= 0 or upth > springs:
            return ("🔴 DISTRIBUCIÓN", "Rango lateral tras subir + barridos arriba. El dinero "
                    "grande suelta posición. Sesgo: ojo con CORTOS si rompe el piso.")
        return ("🟡 RANGO (indefinido)", "Lateral sin sesgo claro todavía. Esperá la rotura.")

    if signo_tend > 0 and px > e20:
        extra = " (muy estirado, puede venir pullback)" if (px - e20) > 1.5 * a else ""
        return ("🟢 MARKUP (tendencia alcista en curso)",
                f"La subida ya arrancó{extra}. A favor: LARGOS en pullback a la EMA20. No shortear.")
    if signo_tend < 0 and px < e20:
        extra = " (muy estirado, puede venir rebote)" if (e20 - px) > 1.5 * a else ""
        return ("🔴 MARKDOWN (tendencia bajista en curso)",
                f"La caída ya arrancó{extra}. A favor: CORTOS en pullback a la EMA20. No comprar.")
    return ("🟡 TRANSICIÓN", "Ni rango claro ni tendencia limpia. Mejor esperar a que defina.")


# --------------------------------------------------------------------------
# Informe por timeframe
# --------------------------------------------------------------------------
def analizar(df: pd.DataFrame, nombre: str):
    df = df.dropna(subset=["Open", "High", "Low", "Close"]).reset_index(drop=True)
    if len(df) < 60:
        print(f"\n━━━ {nombre} ━━━\n  (pocos datos: {len(df)} velas)")
        return None

    tend_txt, signo = tendencia(df)
    rangos = detectar_rangos(df)
    barridos = detectar_barridos(df)
    climax = detectar_climax(df)
    fase, lectura = fase_actual(df, signo, rangos, barridos)
    px = df["Close"].iloc[-1]
    a = atr(df).iloc[-1]

    fechas = (df["Datetime"].astype(str).tolist() if "Datetime" in df.columns
              else [str(x) for x in range(len(df))])
    def fecha(i):  # noqa: E306
        return fechas[i][:16] if 0 <= i < len(fechas) else str(i)

    print(f"\n━━━ {nombre} ━━━")
    print(f"  Precio: {px:,.1f}   ATR: {a:,.1f}")
    print(f"  Tendencia de fondo: {tend_txt}")
    print(f"  FASE ACTUAL: {fase}")
    print(f"     → {lectura}")

    # rango activo o último
    if rangos:
        r = rangos[-1]
        act = "ACTIVO ahora" if r["dir"] == 0 else "último"
        print(f"  Rango ({act}): {r['sop']:,.0f}–{r['res']:,.0f}  ·  {r['rotura']}")

    # manipulación reciente
    recientes = [b for b in barridos if b["i"] >= len(df) - 15]
    if recientes:
        print("  Manipulación reciente (barridos de liquidez):")
        for b in recientes[-4:]:
            flecha = "↑ alcista" if b["dir"] == 1 else "↓ bajista"
            print(f"     • {fecha(b['i'])}  {b['tipo']} en {b['px']:,.0f}  [{flecha}]")
    else:
        print("  Manipulación reciente: sin barridos claros en las últimas velas.")

    # clímax reciente
    clx_rec = [c for c in climax if c["i"] >= len(df) - 20]
    if clx_rec:
        c0 = clx_rec[-1]
        print(f"  Clímax de volumen reciente: {fecha(c0['i'])}  (vol x{c0['x']:.1f}) → {c0['tipo']}")

    # niveles clave ahora
    sop = df["Low"].iloc[-30:].min()
    res = df["High"].iloc[-30:].max()
    print(f"  Niveles clave: soporte {sop:,.0f}  ·  resistencia {res:,.0f}")

    # historia de fases (acumulación/distribución pasadas)
    cerrados = [r for r in rangos if r["dir"] != 0]
    if cerrados:
        print("  Fases históricas detectadas (rango → qué fue):")
        for r in cerrados[-4:]:
            etiqueta = "ACUMULACIÓN ✅" if r["dir"] == 1 else "DISTRIBUCIÓN ⛔"
            print(f"     • {fecha(r['a'])[:10]}→{fecha(r['b'])[:10]}  "
                  f"{r['sop']:,.0f}–{r['res']:,.0f}  = {etiqueta}")

    return {"nombre": nombre, "fase": fase, "tend": tend_txt.split(" (")[0],
            "px": px, "sop": sop, "res": res}


# --------------------------------------------------------------------------
# Descarga de datos (yfinance) con períodos seguros + resample opcional
# --------------------------------------------------------------------------
TF_CONFIG = {
    "semanal": ("Semanal", "1wk", "10y", None),
    "diario":  ("Diario",  "1d",  "5y",   None),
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
    ap = argparse.ArgumentParser(description="Acumulación/Manipulación/Distribución del oro, multi-timeframe.")
    ap.add_argument("--tf", nargs="+", default=["semanal", "diario", "4h", "1h", "15m"],
                    help="Marcos: semanal diario 4h 1h 15m")
    ap.add_argument("--csv", default=None, help="Analizar un CSV local (offline) en vez de bajar datos.")
    ap.add_argument("--nombre", default="Archivo", help="Nombre del marco al usar --csv.")
    args = ap.parse_args()

    print("=" * 68)
    print(" A.M.D. DEL ORO  ·  Acumulación → Manipulación → Distribución")
    print(" (Wyckoff / smart money)  ·  contexto, NO una orden de compra/venta")
    print("=" * 68)

    if args.csv:
        df = pd.read_csv(args.csv)
        col = "Datetime" if "Datetime" in df.columns else df.columns[0]
        df = df.rename(columns={col: "Datetime"})
        analizar(df, args.nombre)
        return 0

    resumen = []
    for tf in args.tf:
        if tf not in TF_CONFIG:
            print(f"  (marco desconocido: {tf})")
            continue
        nombre, interval, period, rs = TF_CONFIG[tf]
        try:
            df = bajar(interval, period, rs)
            r = analizar(df, nombre)
            if r:
                resumen.append(r)
        except Exception as exc:  # noqa: BLE001
            print(f"\n━━━ {nombre} ━━━\n  ERROR al bajar/analizar: {exc}")

    # tablero final
    if resumen:
        print("\n" + "=" * 68)
        print(" RESUMEN MULTI-TIMEFRAME (de mayor a menor)")
        print("=" * 68)
        for r in resumen:
            print(f"  {r['nombre']:<9} | {r['fase']:<40} | {r['tend']}")
        print("\n  Cómo leerlo: cuando VARIOS marcos coinciden en la misma fase,")
        print("  la señal es más fuerte. Operá a favor del marco grande (semanal/diario),")
        print("  y usá el chico (15m/1h) solo para afinar la entrada.")
    print("\n  ⚠️  Esto es contexto. Vos tomás la decisión final. Stop SIEMPRE.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
