# APIs utilizadas:
#   - football-data.org  -> ejercicios 3 y 4 (plantillas del Mundial 2026 y de las 5 grandes ligas)
#   - OpenStreetMap      -> ejercicio 6 (coordenadas de los estadios, con Nominatim + API v0.6)
#
# Ejecución (desde la carpeta bloque4):
#   set FOOTBALLDATA_TOKEN=tu_token        (Windows; el token llega por correo al registrarse)
#   streamlit run bloque4_WC26.py
#
# La primera vez el script descarga los datos de las APIs y los guarda en datos/ (Excel) y en
# cache/ (respuestas JSON). Las siguientes veces los lee de ahí, así que no vuelve a llamar a
# las APIs. Por eso, con los Excel de datos/ el dashboard funciona aunque no se tenga el token.
# =====================================================================================

import os
import json
import time
import requests
import pandas as pd
import regex as re
import plotly.express as px
import streamlit as st

# ----------------------------------- CONFIGURACIÓN -----------------------------------

TOKEN = os.getenv("FOOTBALLDATA_TOKEN")
URL_FOOTBALL_DATA = "https://api.football-data.org/v4"
URL_NOMINATIM = "https://nominatim.openstreetmap.org/search"
URL_OSM = "https://api.openstreetmap.org/api/0.6"
CABECERA_OSM = {"User-Agent": "WC26-proyecto-ICAI/1.0 (proyecto universitario)"}  # OSM exige identificarse

# Códigos de football-data.org para las 5 grandes ligas
LIGAS = {"PL": "Premier League", "PD": "LaLiga", "BL1": "Bundesliga", "SA": "Serie A", "FL1": "Ligue 1"}
# Datos de los Mundiales anteriores que da el enunciado: (jugadores totales, jugadores en las 5 grandes ligas)
MUNDIALES_ANTERIORES = {2018: (736, 385), 2022: (831, 417)}

RONDAS = {"Group Stage": "Fase de Grupos", "Round of 32": "Dieciseisavos", "Round of 16": "Octavos",
          "Quarter-finals": "Cuartos", "Semi-finals": "Semifinales", "Third-place match": "Tercer puesto",
          "Final": "Final"}
CODIGOS_PAIS = {"MEX": "mx", "USA": "us", "CAN": "ca"}
MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
DIAS_MES = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]   # 28.25 por los años bisiestos

os.makedirs("datos", exist_ok=True)
os.makedirs("cache", exist_ok=True)


# ----------------------------------- FUNCIÓN COMÚN -----------------------------------

def llamar_api(url, params, fichero_cache, cabeceras=None, pausa=0):
    """Hace una consulta GET a una API y guarda la respuesta en cache/.
    Si la respuesta ya está guardada, la lee del disco y no gasta ninguna llamada."""
    ruta = os.path.join("cache", fichero_cache)
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)

    time.sleep(pausa)   # football-data permite 10 llamadas/minuto y Nominatim 1 por segundo
    respuesta = requests.get(url, params=params, headers=cabeceras, timeout=30)
    respuesta.raise_for_status()   # si la API devuelve un error (clave mal, límite...) se para aquí
    datos = respuesta.json()

    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False)
    return datos


# ============================ EJERCICIO 3: FECHA DE NACIMIENTO ============================
# Con UNA sola llamada (/competitions/WC/teams?season=2026) football-data.org devuelve las 48
# selecciones del Mundial con su plantilla: nombre, posición y fecha de nacimiento de cada jugador.

def cargar_jugadores_mundial():
    excel = "datos/jugadores_mundial_2026.xlsx"
    if os.path.exists(excel):
        return pd.read_excel(excel)

    datos = llamar_api(f"{URL_FOOTBALL_DATA}/competitions/WC/teams", {"season": 2026},
                       "mundial_2026.json", {"X-Auth-Token": TOKEN})
    filas = []
    for seleccion in datos["teams"]:
        for jugador in seleccion["squad"]:
            filas.append({"id_jugador": jugador["id"], "nombre": jugador["name"],
                          "seleccion": seleccion["name"], "posicion": jugador["position"],
                          "fecha_nacimiento": jugador["dateOfBirth"]})
    jugadores = pd.DataFrame(filas)
    jugadores["fecha_nacimiento"] = pd.to_datetime(jugadores["fecha_nacimiento"])
    jugadores.to_excel(excel, index=False)
    return jugadores


def analizar_nacimientos(jugadores):
    """Cuenta los nacimientos por mes y por trimestre y los compara con lo esperado si los
    nacimientos fueran uniformes (proporcional a los días de cada mes)."""
    fechas = jugadores["fecha_nacimiento"].dropna()
    n = len(fechas)
    por_mes = fechas.dt.month.value_counts().reindex(range(1, 13), fill_value=0)
    esperado_mes = [n * d / sum(DIAS_MES) for d in DIAS_MES]

    trimestre = (fechas.dt.month - 1) // 3 + 1
    por_trim = trimestre.value_counts().reindex([1, 2, 3, 4], fill_value=0)
    esperado_trim = [sum(esperado_mes[i:i + 3]) for i in (0, 3, 6, 9)]

    # Test chi-cuadrado hecho "a mano": si el valor supera 7.81 (3 grados de libertad, 95 %),
    # la diferencia con una distribución uniforme no se explica por azar
    chi2 = sum((o - e) ** 2 / e for o, e in zip(por_trim, esperado_trim))
    return n, por_mes, esperado_mes, por_trim, esperado_trim, chi2


# ============================ EJERCICIO 4: LAS 5 GRANDES LIGAS ============================
# 5 llamadas (una por liga) devuelven los clubes de la temporada 2025/26 con sus plantillas.
# Cada jugador tiene el MISMO id en toda la API, así que para saber qué jugadores del Mundial
# juegan en esas ligas basta con cruzar las dos tablas por el id (sin comparar nombres).

def cargar_jugadores_ligas():
    excel = "datos/jugadores_5_grandes_ligas.xlsx"
    if os.path.exists(excel):
        return pd.read_excel(excel)

    filas = []
    for codigo, liga in LIGAS.items():
        datos = llamar_api(f"{URL_FOOTBALL_DATA}/competitions/{codigo}/teams", {"season": 2025},
                           f"liga_{codigo}.json", {"X-Auth-Token": TOKEN}, pausa=6.5)
        for club in datos["teams"]:
            for jugador in club.get("squad", []):
                filas.append({"id_jugador": jugador["id"], "nombre": jugador["name"],
                              "club": club["name"], "liga": liga})
    ligas = pd.DataFrame(filas).drop_duplicates("id_jugador")
    ligas.to_excel(excel, index=False)
    return ligas


def cruzar_mundial_ligas(jugadores, ligas):
    cruce = jugadores.merge(ligas[["id_jugador", "club", "liga"]], on="id_jugador", how="left")
    cruce["liga"] = cruce["liga"].fillna("Otras ligas")
    return cruce


# ============================ EJERCICIO 6: COORDENADAS DE LOS ESTADIOS ============================
# Partimos de un Excel con los estadios. Los nombres son del tipo "Mexico City Stadium (Estadio
# Azteca)": con una expresión regular nos quedamos con el nombre entre paréntesis, que es el que
# aparece en OpenStreetMap. La API v0.6 no permite buscar por nombre, así que primero buscamos el
# estadio con Nominatim (el buscador de OSM) y luego leemos su contorno con la API v0.6.

def nombre_comercial(estadio):
    coincidencia = re.search(r"\((.+)\)", estadio)
    return coincidencia.group(1) if coincidencia else estadio


def coordenadas_estadio(estadio, ciudad, pais):
    nombre = nombre_comercial(estadio)
    clave = re.sub(r"\W+", "_", nombre).lower()

    # 1) Nominatim: buscamos el estadio por nombre y ciudad, solo en su país
    resultados = llamar_api(URL_NOMINATIM, {"q": f"{nombre}, {ciudad}", "format": "jsonv2", "limit": 5,
                                            "countrycodes": CODIGOS_PAIS[pais]},
                            f"nominatim_{clave}.json", CABECERA_OSM, pausa=1)
    if not resultados:
        return None, None
    estadios = [r for r in resultados if r.get("type") == "stadium"]   # preferimos un estadio
    elegido = estadios[0] if estadios else resultados[0]

    # 2) API v0.6: pedimos el elemento con todos sus nodos y calculamos el centro del estadio
    tipo, ident = elegido["osm_type"], elegido["osm_id"]
    if tipo == "node":
        return float(elegido["lat"]), float(elegido["lon"])
    datos = llamar_api(f"{URL_OSM}/{tipo}/{ident}/full.json", {}, f"osm_{tipo}_{ident}.json",
                       CABECERA_OSM, pausa=1)
    nodos = [e for e in datos["elements"] if e["type"] == "node"]
    latitud = sum(nodo["lat"] for nodo in nodos) / len(nodos)
    longitud = sum(nodo["lon"] for nodo in nodos) / len(nodos)
    return round(latitud, 6), round(longitud, 6)


def cargar_partidos():
    partidos = pd.read_excel("datos/partidosWC26.xlsx")
    partidos["ronda"] = partidos["ronda"].str.strip()             # había 'Quarter-finals ' con espacio
    partidos["pais_partido"] = partidos["pais_partido"].str.upper()  # había un 'usa' en minúscula
    return partidos


def cargar_coordenadas_estadios():
    excel_salida = "datos/estadiosWC26_coordenadas.xlsx"
    if os.path.exists(excel_salida):
        return pd.read_excel(excel_salida)

    # Excel de entrada con los nombres de los estadios (lo creamos a partir de partidosWC26.xlsx)
    excel_entrada = "datos/estadiosWC26.xlsx"
    if not os.path.exists(excel_entrada):
        estadios = cargar_partidos()[["estadio", "ciudad_partido", "pais_partido"]].drop_duplicates()
        estadios.to_excel(excel_entrada, index=False)

    estadios = pd.read_excel(excel_entrada)
    latitudes, longitudes = [], []
    for fila in estadios.itertuples():
        lat, lon = coordenadas_estadio(fila.estadio, fila.ciudad_partido, fila.pais_partido)
        latitudes.append(lat)
        longitudes.append(lon)
    estadios["latitud"] = latitudes
    estadios["longitud"] = longitudes
    estadios.to_excel(excel_salida, index=False)
    return estadios


# ======================================= DASHBOARD =======================================

st.set_page_config(page_title="Mundial 2026 · Bloque 4", layout="wide")
st.title("Mundial 2026 · Datos obtenidos vía API")

if TOKEN is None and not os.path.exists("datos/jugadores_mundial_2026.xlsx"):
    st.error("Falta el token de football-data.org. Ejecuta antes: set FOOTBALLDATA_TOKEN=tu_token")
    st.stop()

tab3, tab4, tab7 = st.tabs(["Ej. 3 · Fecha de nacimiento", "Ej. 4 · 5 grandes ligas", "Ej. 7 · Mapa de estadios"])

# ------------------------- PESTAÑA EJERCICIO 3 -------------------------------
with tab3:
    jugadores = cargar_jugadores_mundial()
    n, por_mes, esperado_mes, por_trim, esperado_trim, chi2 = analizar_nacimientos(jugadores)
    pct_trim = [100 * x / n for x in por_trim]
    pct_esperado = [100 * x / n for x in esperado_trim]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Jugadores con fecha", n)
    c2.metric("Nacidos en ene-mar", f"{pct_trim[0]:.1f} %", f"{pct_trim[0] - pct_esperado[0]:+.1f} pp")
    c3.metric("Nacidos en oct-dic", f"{pct_trim[3]:.1f} %", f"{pct_trim[3] - pct_esperado[3]:+.1f} pp")
    c4.metric("Chi-cuadrado (límite 7.81)", f"{chi2:.1f}")

    # GRÁFICO 1: nacimientos por mes frente a lo esperado
    fig1 = px.bar(x=MESES, y=por_mes.values, labels={"x": "Mes de nacimiento", "y": "Nº de jugadores"},
                  title="Mes de nacimiento de los jugadores del Mundial 2026")
    fig1.add_scatter(x=MESES, y=esperado_mes, mode="lines+markers", name="Esperado si fuera uniforme")
    st.plotly_chart(fig1, width="stretch")

    # GRÁFICO 2: porcentaje por trimestre frente al esperado
    trimestres = pd.DataFrame({"Trimestre": ["Ene-Mar", "Abr-Jun", "Jul-Sep", "Oct-Dic"] * 2,
                               "%": pct_trim + pct_esperado,
                               "Serie": ["Observado"] * 4 + ["Esperado"] * 4})
    fig2 = px.bar(trimestres, x="Trimestre", y="%", color="Serie", barmode="group", text_auto=".1f",
                  title="Porcentaje de jugadores por trimestre de nacimiento")
    st.plotly_chart(fig2, width="stretch")

    st.subheader("Conclusiones")
    st.write(f"- El {pct_trim[0]:.1f} % de los jugadores nació entre enero y marzo y solo el {pct_trim[3]:.1f} % "
             f"entre octubre y diciembre, cuando lo esperado sería un 25 % aproximadamente en cada trimestre.")
    if chi2 > 7.81:
        st.write(f"- El chi-cuadrado ({chi2:.1f}) supera el valor límite de 7.81: la diferencia es estadísticamente "
                 "significativa. Se confirma el **efecto de la edad relativa**: en categorías inferiores (que se "
                 "organizan por año natural) los nacidos a principio de año son más mayores y desarrollados que "
                 "sus compañeros, reciben más oportunidades y llegan más a la élite.")
    else:
        st.write(f"- El chi-cuadrado ({chi2:.1f}) no supera 7.81: la diferencia no es estadísticamente significativa.")

# ------------------------------------ PESTAÑA EJERCICIO 4 -------------------------------
with tab4:
    cruce = cruzar_mundial_ligas(jugadores, cargar_jugadores_ligas())
    total, en_ligas = len(cruce), (cruce["liga"] != "Otras ligas").sum()
    pct_2026 = 100 * en_ligas / total
    evolucion = pd.DataFrame({"Mundial": ["2018", "2022", "2026"],
                              "Jugadores totales": [736, 831, total],
                              "En las 5 grandes ligas": [385, 417, en_ligas]})
    evolucion["% en 5 grandes ligas"] = (100 * evolucion["En las 5 grandes ligas"]
                                         / evolucion["Jugadores totales"]).round(1)

    c1, c2, c3 = st.columns(3)
    c1.metric("Jugadores del Mundial 2026", total)
    c2.metric("En las 5 grandes ligas", f"{en_ligas} ({pct_2026:.1f} %)")
    c3.metric("Cambio respecto a 2022", f"{pct_2026 - evolucion['% en 5 grandes ligas'][1]:+.1f} pp")

    # GRÁFICO 3:jugadores por liga
    por_liga = cruce["liga"].value_counts().reset_index()
    por_liga.columns = ["Liga", "Jugadores"]
    fig3 = px.bar(por_liga, x="Liga", y="Jugadores", text="Jugadores", color="Liga",
                  color_discrete_map={"Otras ligas": "lightgrey"},
                  title="Jugadores del Mundial 2026 según la liga en la que juegan")
    st.plotly_chart(fig3, width="stretch")

    # GRÁFICO 4:  reparto de cada selección entre las 5 ligas y el resto (barras al 100 %)
    por_seleccion = cruce.groupby(["seleccion", "liga"]).size().reset_index(name="Jugadores")
    pct_5 = (cruce["liga"] != "Otras ligas").groupby(cruce["seleccion"]).mean().sort_values()
    fig4 = px.bar(por_seleccion, y="seleccion", x="Jugadores", color="liga", orientation="h",
                  category_orders={"seleccion": list(pct_5.index[::-1]),
                                   "liga": list(LIGAS.values()) + ["Otras ligas"]},
                  color_discrete_map={"Otras ligas": "lightgrey"}, height=1100,
                  title="Reparto de los jugadores de cada selección por liga (%)")
    fig4.update_layout(barnorm="percent", xaxis_title="% de la convocatoria", yaxis_title="")
    fig4.update_yaxes(automargin=True)
    st.plotly_chart(fig4, width="stretch")

    # GRÁFICO 5: comparación conn los Mundiales  anteriores
    fig5 = px.bar(evolucion, x="Mundial", y="% en 5 grandes ligas", text="% en 5 grandes ligas",
                  range_y=[0, 100], title="% de jugadores en las 5 grandes ligas por Mundial")
    fig5.update_xaxes(type="category")
    st.plotly_chart(fig5, width="stretch")
    st.dataframe(evolucion, hide_index=True)

    liga_top = por_liga[por_liga["Liga"] != "Otras ligas"].iloc[0]
    st.subheader("Conclusiones")
    st.write(f"- {en_ligas} de los {total} jugadores ({pct_2026:.1f} %) juegan en las 5 grandes ligas. "
             f"La más representada es la {liga_top['Liga']} ({liga_top['Jugadores']} jugadores).")
    st.write(f"- Selecciones con más del 90 % de sus jugadores en estas ligas: "
             f"{', '.join(pct_5[pct_5 >= 0.9].index)}. Sin ninguno: {', '.join(pct_5[pct_5 == 0].index) or 'ninguna'}.")
    st.write(f"- En 2018 y 2022 la mitad de los jugadores jugaba en las 5 grandes ligas (52.3 % y 50.2 %). "
             f"En 2026 el porcentaje baja al {pct_2026:.1f} % porque el Mundial pasó de 32 a 48 selecciones y "
             f"muchas de las nuevas tienen a sus jugadores en ligas de su propio país o región.")

# ------------------------ PESTAÑA EJERCICIO 7 ----------------------------
with tab7:
    partidos = cargar_partidos()
    estadios = cargar_coordenadas_estadios()

    opciones = ["Todas las rondas"] + list(RONDAS.values())
    eleccion = st.selectbox("Ronda", opciones)
    if eleccion != "Todas las rondas":
        ronda_original = [k for k, v in RONDAS.items() if v == eleccion][0]
        partidos = partidos[partidos["ronda"] == ronda_original].copy()

    partidos["goles"] = partidos["marcador_local"] + partidos["marcador_visitante"]
    resumen = partidos.groupby("estadio").agg(partidos=("index_partido", "count"),
                                             goles=("goles", "sum")).reset_index()
    resumen = resumen.merge(estadios, on="estadio")
    resumen["nombre"] = resumen["estadio"].apply(nombre_comercial)

    c1, c2 = st.columns(2)
    c1.metric("Partidos", int(resumen["partidos"].sum()))
    c2.metric("Goles", int(resumen["goles"].sum()))

    # GRÁFICO 6: mapa de Norteamérica. Tamaño de la burbuja = partidos, color = goles
    fig6 = px.scatter_geo(resumen, lat="latitud", lon="longitud", size="partidos", color="goles",
                          hover_name="nombre", hover_data={"ciudad_partido": True, "partidos": True, "goles": True},
                          scope="north america", size_max=40, color_continuous_scale="YlOrRd",
                          title=f"Estadios del Mundial 2026 · {eleccion}")
    fig6.update_layout(height=600)
    st.plotly_chart(fig6, width="stretch")
    st.dataframe(resumen[["nombre", "ciudad_partido", "partidos", "goles"]], hide_index=True)
