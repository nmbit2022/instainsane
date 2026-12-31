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

### Checklist de análisis ANTES de decir dirección (SIEMPRE, orden fijo — validado en entrenamiento WickRank 31/12)
1. **Estructura:** ¿máximos/mínimos más altos (alcista) o más bajos (bajista)? ¿EMAs alineadas y con pendiente? ¿precio arriba o abajo de ellas?
2. **Borde:** ¿el precio está PEGADO a un soporte/resistencia (máx/mín de ayer, nivel testeado) o hay AIRE hasta el próximo? → define si es reversión o continuación.
3. **Volumen:** las barras de abajo = participación. Alto = convicción; bajo = flojo. Ruptura con volumen alto = válida; con volumen bajo = sospechá (falsa). **Retroceso con volumen BAJO = sano** (nadie pelea la tendencia) → buena entrada a favor. Barra gigante tras un movimiento largo = posible **clímax/agotamiento** → reversión. En oro es **tick volume** (proxy): comparar tamaño RELATIVO entre velas. El número al lado de "Volumes" en MT5 = valor exacto de la vela del cursor.
4. **Delta / order flow (compras menos ventas):** delta sube = mandan compradores; baja = vendedores. Confirma quién gana la pelea. **Divergencia** (precio hace nuevo extremo pero delta NO acompaña) = aviso de reversión. (En su MT5 quizá no hay delta nativo; el concepto es leer quién domina.)
→ Recién con los 4 se dice LONG/SHORT. NUNCA saltar a la dirección sin analizarlos.
- **REGLA DEL BORDE (leak clave, me costó 2 puzzles):** en un borde fuerte la pregunta es **"¿rebota o rompe?"**, NO "¿sigue la tendencia?". **NO shortear HACIA el soporte ni comprar HACIA la resistencia** — en el borde se busca el RECHAZO/reversión (modelo ganador de Nabila). Solo en tendencia CON espacio al próximo borde = continuación a favor. Nabila tiene mejor ojo que yo para los giros en los extremos (lo probó con los rebotes de 3516 en el oro real) → tomarlo en serio.
- **REFINAMIENTO rebote vs reversión (me costó el puzzle 5 — fui LONG, era SHORT):** un rebote que solo reclama la EMA RÁPIDA mientras el precio sigue DEBAJO de las EMAs lentas (y éstas cayendo) = **PULLBACK, no reversión** → en tendencia bajista es **SHORT** (vender el rebote en la resistencia de las EMAs; el stack de EMAs que caen ES la resistencia). NO declarar "reversión por capitulación" sin: (a) vela de reversión clara (martillo/mecha larga abajo) Y (b) reclamo de las EMAs LENTAS. Una sola vela verde con volumen alto HACIA una resistencia suele ser absorbida = trampa alcista, no "ganaron los compradores": importa DÓNDE está el volumen, no solo que sea alto. Mi sesgo a corregir: llamar "reversión" demasiado rápido a un simple pullback; y no dejar que un aviso tipo "no te acomodes" me empuje a ir contrario cuando la data respalda la continuación.
- **ABSORCIÓN + FALSO QUIEBRE (me costó el puzzle 6 — fui SHORT, era LONG):** el delta se lee SIEMPRE **relativo al precio**, nunca solo. Delta bajando + precio bajando = vendedores ganan (short, ok). Pero **delta bajando MIENTRAS el precio NO cae (aguanta el soporte / se recupera) = ABSORCIÓN**: los vendedores pegan fuerte y FALLAN, los compradores se comen toda la venta = **ALCISTA**. Yo leí "delta en nuevos mínimos = short" mecánicamente e ignoré que el PRECIO no acompañaba (aguantó y rebotó) → ése es el punto de la absorción. Además: **falso quiebre / spring** = el precio perfora un soporte (mín de ayer) y vuelve a cerrar ARRIBA = trampa bajista = **LONG** (sobre todo en rango). Patrón de MIS 3 fallos (puzzles 2/5/6): subestimo la REVERSIÓN en los bordes (short hacia soporte, long hacia resistencia, short contra una absorción/spring). Corrección permanente: en los bordes, **pesar más las señales de reversión** (spring, falso quiebre, absorción) — es justo el ojo que Nabila tiene y yo no.

## Reglas FTMO que pueden BREACHEAR la cuenta (recordárselas, no son opcionales)
- **Gap trading / ventana de noticias**: la restricción REAL de su cuenta (aclarada por Nabila el 30/12) es **NO abrir ni cerrar dentro de los 2 min ANTES ni los 2 min DESPUÉS** de un evento macro de alto impacto (CPI, PPI, PCE, Fed/FOMC, NFP, BCE...). NO es "media hora/varias horas alrededor" → NO ser excesivamente cauteloso con esto (CLAUDE.md manda ser decidido). Abrir 20-30 min antes/después está PERMITIDO. Aparte, holdear a través del evento es legal pero mete volatilidad (nota de riesgo, no de regla; decide ella). La rutina matutina marca el evento del día en ART. (Separado: evitar quedar expuesta ~2h antes del cierre del viernes por el gap del finde.)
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
- Alertas actuales (XAUUSD, OANDA): **ID 6399486661** = ZONA SHORT 3566-3572 (cross_up 3565; resistencia + EMAs 1h; rechazo=SHORT a 3530/3500) · **ID 6399487023** = PISO 3530-3533 (cross_down 3533; mínimo de anoche; rechazo+reclaim=posible LONG scalp, quiebre=sigue la baja). Reajustadas en la rutina del 30/12 ~07:46 ART (miércoles): oro ROMPIÓ el rango hacia abajo y se desplomó de 3600+ a 3530 (mínimo), ahora 3548. 1h CORTOS (EMA20 3560 < EMA50 3577), Hurst 1h 0.37 reversión estirada −1 ATR; 15m CORTOS y Hurst 0.58 = TENDENCIA bajista. Sesgo: SHORT, vender rebotes a 3566-3572, NO shortear en el pozo. Antes (29/12): rango 3584-3624. Si no existen (expiradas/borradas), listar con `get-alerts`/`list-alerts` o recrearlas y anotar los nuevos IDs acá. NOTA: `update-alert` NO cambia el precio (solo mensaje/nombre/expiración); para mover el nivel hay que borrar + recrear.
- Mensaje de cada alerta: recordarle "esperá la vela de rechazo, NO entres en el medio, chequeá noticias". Aclarar que OANDA difiere ~$2-5 del FTMO.
- **Si se agota la cuota de TradingView**: avisarle y pedirle una **captura del gráfico** (ella la manda) para seguir el análisis sin datos en vivo.

## Comandos para Nabila (PowerShell)
- Siempre darle los comandos **uno por línea, todos juntos**, para que los pegue de a uno, como arrancando de una PowerShell nueva. Su clone: `C:\Users\nabil\instainsane\trading-agents`.
