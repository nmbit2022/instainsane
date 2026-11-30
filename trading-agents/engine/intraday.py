"""
Motor de backtest INTRADÍA (orientado a day trading).

A diferencia de engine/backtester.py (que trabaja con una posición continua
-1/0/+1 sobre velas diarias), acá cada ENTRADA es una operación con su precio
de entrada, su stop y su objetivo, igual que cuando operás en MetaTrader:
se abre, y se cierra cuando toca el stop (pérdida), el objetivo (ganancia) o
se agota el tiempo (salida a mercado).

Mide todo en "R" (múltiplos de riesgo): 1R = lo que arriesgás por operación
(la distancia de la entrada al stop). Así el resultado no depende del tamaño
del lote: una estrategia con esperanza +0.3R te hace ganar, en promedio, 0.3
veces tu riesgo por trade, operés 0.03 o 0.10 lotes.

Cobra el SPREAD en cada operación (ida y vuelta), porque sin costos cualquier
estrategia parece buena y después en vivo te la comen los costos.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from engine.indicators import atr, ema


# --------------------------------------------------------------------------
# Carga e indicadores intradía
# --------------------------------------------------------------------------
def cargar_intradia(path: str) -> pd.DataFrame:
    """Lee un CSV intradía (Datetime, OHLCV) y lo deja listo y ordenado."""
    df = pd.read_csv(path)
    df["Datetime"] = pd.to_datetime(df["Datetime"], utc=True, errors="coerce")
    df = df.dropna(subset=["Datetime", "Open", "High", "Low", "Close"])
    df = df.sort_values("Datetime").reset_index(drop=True)
    if "Volume" not in df.columns:
        df["Volume"] = 0.0
    return df


def vwap(df: pd.DataFrame) -> pd.Series:
    """
    VWAP: precio promedio ponderado por volumen, que se REINICIA cada día.
    Es la línea que miran los institucionales como 'precio justo' del día.
    Si no hay volumen (Yahoo a veces da 0), se degrada a un promedio simple
    del precio típico del día (sigue siendo una referencia intradía válida).
    """
    tp = (df["High"] + df["Low"] + df["Close"]) / 3.0
    vol = df["Volume"].astype(float)
    if vol.fillna(0).sum() <= 0:
        vol = pd.Series(1.0, index=df.index)
    else:
        vol = vol.replace(0, np.nan).ffill().fillna(1.0)
    dia = df["Datetime"].dt.date
    tmp = pd.DataFrame({"pv": tp * vol, "v": vol, "dia": dia})
    acum = tmp.groupby("dia")[["pv", "v"]].cumsum()
    return acum["pv"] / acum["v"]


# --------------------------------------------------------------------------
# Construcción de señales (cada una es una operación potencial)
# --------------------------------------------------------------------------
def _trade(i, direc, entrada, stop, rr, tag):
    """Arma una operación: a partir del stop, el objetivo sale por relación R:R."""
    riesgo = abs(entrada - stop)
    if riesgo <= 0:
        return None
    target = entrada + direc * rr * riesgo
    return {"i": i, "dir": direc, "entrada": entrada, "stop": stop,
            "target": target, "tag": tag}


def _trade_atr(i, direc, entrada, a, k_stop, rr, tag):
    """Operación con stop a k_stop*ATR de la entrada."""
    stop = entrada - direc * k_stop * a
    return _trade(i, direc, entrada, stop, rr, tag)


# --------------------------------------------------------------------------
# Simulador: resuelve cada operación barra por barra (sin mirar el futuro)
# --------------------------------------------------------------------------
def simular(df: pd.DataFrame, señales: list[dict], spread: float = 0.30,
            max_barras: int = 48, sesgo: int = 0) -> pd.DataFrame:
    """
    Recorre las señales en orden y resuelve cada una con las barras siguientes.
    - No abre una operación nueva mientras otra sigue abierta (1 a la vez).
    - Si en la misma barra se tocan stop y objetivo, asume stop (conservador).
    - `sesgo`: 0 = ambos lados; +1 = solo largos; -1 = solo cortos.
    - El spread se descuenta una vez por operación (ida y vuelta).
    """
    trades = []
    ocupado_hasta = -1
    n = len(df)
    high = df["High"].to_numpy()
    low = df["Low"].to_numpy()
    close = df["Close"].to_numpy()

    for s in señales:
        i = s["i"]
        if i <= ocupado_hasta or i >= n - 1:
            continue
        if sesgo != 0 and s["dir"] != sesgo:
            continue
        direc, entrada, stop, target = s["dir"], s["entrada"], s["stop"], s["target"]
        riesgo = abs(entrada - stop)
        if riesgo <= 0:
            continue

        salida = None
        fin = min(i + 1 + max_barras, n)
        j = i
        for j in range(i + 1, fin):
            if direc == 1:
                if low[j] <= stop:
                    salida = stop
                    break
                if high[j] >= target:
                    salida = target
                    break
            else:
                if high[j] >= stop:
                    salida = stop
                    break
                if low[j] <= target:
                    salida = target
                    break
        if salida is None:                       # se agotó el tiempo
            j = fin - 1
            salida = close[j]
        ocupado_hasta = j

        bruto = (salida - entrada) if direc == 1 else (entrada - salida)
        neto = bruto - spread                    # costo de spread (ida y vuelta)
        r = neto / riesgo
        trades.append({"i": i, "tag": s["tag"], "dir": direc,
                       "entrada": entrada, "salida": salida,
                       "r": r, "ganada": r > 0, "barras": j - i})
    return pd.DataFrame(trades)


# --------------------------------------------------------------------------
# Métricas honestas de un conjunto de operaciones
# --------------------------------------------------------------------------
def metricas(trades: pd.DataFrame) -> dict:
    if trades is None or trades.empty:
        return {"n": 0}
    r = trades["r"]
    ganadas = r[r > 0]
    perdidas = r[r <= 0]
    wr = len(ganadas) / len(r) * 100
    avg_g = ganadas.mean() if len(ganadas) else 0.0
    avg_p = perdidas.mean() if len(perdidas) else 0.0
    esperanza = r.mean()                         # R promedio por operación
    bruto_g = ganadas.sum()
    bruto_p = -perdidas.sum()
    pf = (bruto_g / bruto_p) if bruto_p > 0 else float("inf")
    return {"n": len(r), "wr": wr, "avg_g": avg_g, "avg_p": avg_p,
            "esperanza": esperanza, "pf": pf, "total_r": r.sum()}
