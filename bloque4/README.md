# Bloque 4 · Mundial 2026 — Datos vía API y dashboard

Script: `bloque4_WC26.py` (Streamlit + Plotly). APIs: **football-data.org** (ejercicios 3 y 4) y
**OpenStreetMap** (ejercicio 6).

| Ejercicio | Dónde se resuelve |
|---|---|
| 1 · Git colaborativo | Repositorio (una rama por bloque e integración en `main` con *pull requests*) |
| 2 · Documentación de la API de fútbol | Este README, apartado *Decisiones* |
| 3 · Fecha de nacimiento de los jugadores | Pestaña "Ej. 3" del dashboard |
| 4 · Jugadores en las 5 grandes ligas | Pestaña "Ej. 4" del dashboard |
| 5 · Documentación de la API de OpenStreetMap | Este README, apartado *Decisiones* |
| 6 · Coordenadas de los estadios | Función `cargar_coordenadas_estadios()` → `datos/estadiosWC26_coordenadas.xlsx` |
| 7 · Mapa de estadios con selector de ronda | Pestaña "Ej. 7" del dashboard |

## Ejecución

```bat
pip install -r requirements.txt
set FOOTBALLDATA_TOKEN=tu_token
streamlit run bloque4_WC26.py
```

La primera vez se descargan los datos y se guardan en `datos/` (Excel) y `cache/` (respuestas JSON).
Como los Excel ya están en el repositorio, el dashboard funciona aunque no se tenga token.

## Decisiones

**football-data.org.** Plan gratuito: 10 llamadas por minuto; incluye el Mundial (`WC`) y las 5 grandes
ligas (`PL`, `PD`, `BL1`, `SA`, `FL1`). Autenticación con la cabecera `X-Auth-Token`.
- Ej. 3: `GET /v4/competitions/WC/teams?season=2026` devuelve en **1 llamada** las 48 selecciones con
  sus plantillas y la fecha de nacimiento de cada jugador.
- Ej. 4: `GET /v4/competitions/{liga}/teams?season=2025` devuelve los clubes de cada liga con sus
  plantillas (**5 llamadas**). Un jugador tiene el mismo `id` en toda la API, así que se cruzan las
  plantillas del Mundial y de las ligas por ese `id`.
- Se descartó api-football.com: su plan gratuito solo permite consultar las temporadas 2022-2024 (no la
  del Mundial 2026), 100 llamadas al día y como máximo 3 páginas por consulta.

**OpenStreetMap.** La API v0.6 permite leer un elemento por su id, pero no buscar por nombre. Por eso:
1. Una expresión regular extrae el nombre comercial del estadio ("Mexico City Stadium (Estadio Azteca)"
   → "Estadio Azteca").
2. Nominatim (el buscador de OSM) devuelve el id del estadio, buscando por nombre y ciudad en su país.
3. La API v0.6 (`/way/{id}/full.json`) devuelve los nodos del contorno del estadio y se calcula su centro.

Se respetan los límites de uso (pausas entre llamadas, `User-Agent` para OSM) y todas las respuestas se
guardan en `cache/`, para no repetir llamadas.

## Resultados y conclusiones

### Ej. 3 · Fecha de nacimiento (1.248 jugadores)

| Trimestre | Jugadores | % | % esperado |
|---|---|---|---|
| Enero – marzo | 360 | **28,8 %** | 24,7 % |
| Abril – junio | 329 | 26,4 % | 24,9 % |
| Julio – septiembre | 305 | 24,4 % | 25,2 % |
| Octubre – diciembre | 254 | **20,4 %** | 25,2 % |

Hay un 42 % más de jugadores nacidos en el primer trimestre que en el último. El chi-cuadrado vale 21,6,
por encima del valor límite de 7,81 (3 grados de libertad, 95 %): la diferencia no se explica por azar.
Es el **efecto de la edad relativa**: en las categorías inferiores, organizadas por año natural, los
nacidos a principio de año son más mayores y están más desarrollados que sus compañeros, reciben más
oportunidades y llegan con más frecuencia a la élite.

### Ej. 4 · Las 5 grandes ligas

| Liga | Jugadores del Mundial 2026 |
|---|---|
| Premier League | 159 |
| Bundesliga | 102 |
| LaLiga | 80 |
| Ligue 1 | 78 |
| Serie A | 66 |
| **Total 5 grandes ligas** | **485 de 1.249 (38,8 %)** |

| Mundial | Jugadores | En 5 grandes ligas | % |
|---|---|---|---|
| 2018 | 736 | 385 | 52,3 % |
| 2022 | 831 | 417 | 50,2 % |
| 2026 | 1.249 | 485 | **38,8 %** |

- La Premier League es la liga más representada: aporta más jugadores que LaLiga y la Serie A juntas.
- Alemania, España e Inglaterra (96 %) y Francia (92 %) tienen casi toda la convocatoria en estas ligas;
  Curaçao, Panamá, Irak, Irán y Catar no tienen ningún jugador en ellas.
- Al pasar de 32 a 48 selecciones hay más jugadores de las 5 grandes ligas que nunca (+68 respecto a
  2022), pero su porcentaje baja 11,4 puntos: muchas de las selecciones nuevas tienen a sus jugadores en
  ligas de su propio país o región.
