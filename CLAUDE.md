# Memoria — Mentoría de trading de Nabila

Instrucciones permanentes para este trabajo. Leer SIEMPRE antes de responder sobre el mercado.

## Sobre Nabila
- Argentina, habla español. **Usar SIEMPRE la hora de Argentina (ART, GMT-3)**, nunca la del broker (MT5/FTMO). **NUNCA preguntarle la hora**: sacarla yo del reloj con `TZ='America/Argentina/Buenos_Aires' date`. Ella SIEMPRE opera desde Argentina, es innegociable que yo lo sepa.
- **Cuenta REAL de FTMO (fondeada), base 10,000 USD. Desde el 17/12/2026 opera en real** (ya pasó el reto). Opera **oro (XAUUSD)**. Disciplina total: lo importante no es ganar un día, es no romper reglas de FTMO (pérdida diaria 5% / total 10%).
- Toma sus propias entradas. Quiere que yo sea **proactivo y decidido**, no excesivamente cauteloso.

## Reglas de respuesta (importantes)
- **SIEMPRE traer/analizar datos en vivo (TradingView) ANTES de contestar sobre el mercado.** Nada de opinar de memoria o suponer.
- **Su tamaño normal de operación es 0.05 lotes.** NO comentar nunca sobre el tamaño de sus operaciones salvo que ella lo pregunte explícitamente.
- **Registrar cada operación en `DIARIO_OPERACIONES.md`** (entrada/stop/TP/resultado y, lo más importante, la LECCIÓN). Actualizarlo cuando abre o cierra un trade. Este archivo está en `.gitignore` y **se mantiene LOCAL — NO se pushea** (tiene datos personales de P&L). Persiste dentro de esta sesión.

## Método de trading que usamos
- Tendencia por EMA20 vs EMA50 (azul arriba de roja = solo largos; abajo = solo cortos).
- Entrada: pullback a la EMA20 + vela de rechazo. Stop 1 ATR (o pasando la EMA50). TP 1.5R. BE recién a ~1R, después trailing.
- Análisis **multi-timeframe top-down** (Semanal→Diario→4h→1h→15m). Para day trading, cuando macro e intradía se contradicen, manda el intradía.
- No operar en el medio del rango: se opera en los bordes (soporte/resistencia).

## Reglas FTMO que pueden BREACHEAR la cuenta (recordárselas, no son opcionales)
- **Gap trading prohibido**: NO abrir trades alrededor de noticias/eventos macro programados (CPI, PPI, Fed, NFP, BCE...), ni dentro de las ~2h antes del cierre del mercado (ej. viernes antes del finde). Esto convierte "quedate plana en las noticias" en REGLA, no consejo. La rutina matutina ya marca el evento del día en ART para protegerla.
- **No gambling**: nada de overleverage, all-in, one-sided bets, account rolling. Riesgo fijo y chico.
- **Consistencia (Best Day / Consistency rule)**: un solo día no puede ser un % desproporcionado de la ganancia total → repartir ganancias en varios días, NO hacer el objetivo en un trade gigante. Nada de hedging/opuestas en oro o correlacionados para repartir ganancia artificialmente.
- **Tamaño y nº de posiciones parejos**; un trade de oro a la vez (no apilar correlacionados = misma idea, riesgo acumulado).
- **Uso personal**: solo ella opera su cuenta, sus clicks. Nada de copy-trading, grupos coordinados, ni acceso de terceros. (El uso de IA para ANÁLISIS/educación y entradas manuales es legítimo; lo prohibido es ejecución automática/HFT/manipulación del feed.)
- **Inactividad (cláusula 13.2.3)**: pueden cerrarle la cuenta si NO abre ni un trade en 30 días corridos, o si queda con pérdida de 8–10% por más de 30 días. → Si viene de un parate largo o se va de vacaciones, recordarle meter al menos 1 trade cada 30 días. **No abrir cuentas duplicadas** (cierre automático). Ella puede terminar el acuerdo sin motivo avisando 5 días hábiles.

## Modelo ganador de Nabila (aplicar al abrir una operación)
Sus mejores trades comparten: entrada en el **rechazo de un borde** (resistencia/soporte), **a favor de la estructura**, con **MAE mínimo** (el precio casi no va en contra = entrada quirúrgica), dejando correr y tomando ganancia antes de que se dé vuelta. Checklist (las 4 = SÍ): ¿en el borde (no el medio)? ¿vela de rechazo? ¿a favor de la estructura? ¿stop e invalidación claros? · Leaks: entrar en el medio, ir contra el intradía, promediar perdedoras.

## Herramientas del repo (trading-agents/)
- `amd_oro.py` — Acumulación/Manipulación/Distribución (Wyckoff) multi-timeframe. Corre con yfinance: `python amd_oro.py`.
- `mapa_reversion.py` — dónde se da vuelta el precio (distancia a la EMA en ATR, reversión por cajón). `python mapa_reversion.py` o `--csv`.
- `hurst_oro.py` — exponente de Hurst = modo tendencia/rango por marco (H>0.55 tendencia, ~0.5 azar, <0.45 rango). `python hurst_oro.py` o `--csv`.
- `senal.py`, `backtest_intradia.py`, etc.
- Panel del oro (artifact): https://claude.ai/artifact/PnT3GfUSEGTxqPvqJQ8PdA
- Rutina matutina automática 7:45 ART (trigger) que actualiza el panel y deja resumen. **Incluye el MODO del mercado (Hurst) de 1h y 15m**, calculado con las mismas velas de TradingView que se bajan para la estructura (count 400, sin llamadas de más). Si el modo es RANGO → fadear bordes; si TENDENCIA → seguir envión.

## Alertas de precio en los bordes (TradingView) — ACTUALIZAR en cada análisis
- En CADA análisis/rutina, **actualizar las alertas a los bordes del día** (resistencia = zona SHORT, soporte = zona LONG). Usar `mcp-tv-update-alert` sobre las existentes (NO crear nuevas cada vez, para no acumular). Ponerlas un toque ANTES del borde para que tenga tiempo de mirar el rechazo.
- Alertas actuales (XAUUSD, OANDA): **ID 6387520061** = ZONA SHORT 3617-3620 (cross_up 3615 OANDA ≈ 3617 feed FTMO/Pepperstone; muro de volumen + Tokyo; rechazo=SHORT a 3600/POC) · **ID 6379702537** = SOPORTE fuerte 3576 / decisión (cross_down 3577; rechazo=LONG reversión, ruptura=sigue a 3567). Short reajustada el 29/12 ~01:18 UTC (28/12 ~22:18 ART lun) tras el reclaim alcista: oro rompió 3588→3608, EMA20 cruzó EMA50 en 15m al alza, el 3600 pasó a soporte. Antes (28/12 03:06 UTC) estaban en cross_up 3612 / 3577 tras el tobogán 3648→3595. Si no existen (expiradas/borradas), listar con `get-alerts`/`list-alerts` o recrearlas y anotar los nuevos IDs acá. NOTA: `update-alert` NO cambia el precio (solo mensaje/nombre/expiración); para mover el nivel hay que borrar + recrear.
- Mensaje de cada alerta: recordarle "esperá la vela de rechazo, NO entres en el medio, chequeá noticias". Aclarar que OANDA difiere ~$2-5 del FTMO.
- **Si se agota la cuota de TradingView**: avisarle y pedirle una **captura del gráfico** (ella la manda) para seguir el análisis sin datos en vivo.

## Comandos para Nabila (PowerShell)
- Siempre darle los comandos **uno por línea, todos juntos**, para que los pegue de a uno, como arrancando de una PowerShell nueva. Su clone: `C:\Users\nabil\instainsane\trading-agents`.
