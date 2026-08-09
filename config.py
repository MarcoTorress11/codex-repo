"""
config.py
---------
Configuracion central de la app: coordenadas de las regiones de interes (ROI)
usadas para recortar cada campo de la imagen antes de pasarlo a Tesseract.

Las coordenadas estan expresadas como FRACCIONES del ancho/alto de la imagen
(0.0 a 1.0), calibradas sobre una captura de referencia del reporte de
batalla de Kingshot. Como el layout del juego es siempre el mismo, estas
fracciones funcionan sin importar la resolucion real de la imagen que suba
el usuario (siempre que sea el mismo recorte/pantalla de "Resumen de la
batalla").

Si el juego cambia su interfaz o tienes capturas con un layout distinto,
ajusta unicamente los valores de este archivo; el resto de la app no
necesita tocarse.

Cada region es una tupla (x0, y0, x1, y1) en fracciones de (ancho, alto).
"""

# ---------------------------------------------------------------------------
# Lado de la imagen que corresponde a cada rol.
# En el reporte de referencia: el bloque IZQUIERDO tiene el icono de escudo
# (defensor) y el bloque DERECHO tiene el icono de espadas cruzadas
# (atacante). Si en tus capturas es al reves, simplemente intercambia estos
# dos valores.
# ---------------------------------------------------------------------------
LADO_ATACANTE = "right"   # "left" o "right"
LADO_DEFENSOR = "left"    # "left" o "right"

# ---------------------------------------------------------------------------
# Region del nombre del jugador (fila de nombres, arriba de "X:Y")
# ---------------------------------------------------------------------------
ROI_NOMBRE = {
    "left":  (0.1857, 0.3881, 0.4974, 0.4139),
    "right": (0.5504, 0.3881, 0.8621, 0.4139),
}

# ---------------------------------------------------------------------------
# Region del "Total de poder perdido" (fila con el icono de puno y el numero
# en rojo, ej. "-1.060")
# ---------------------------------------------------------------------------
ROI_PODER_PERDIDO = {
    "left":  (0.2918, 0.4398, 0.4642, 0.4704),
    "right": (0.6366, 0.4398, 0.8289, 0.4704),
}

# ---------------------------------------------------------------------------
# Filas de la tabla de estadisticas. Cada fila tiene el mismo alto y se leen
# dos columnas (izquierda / derecha); la columna central (la etiqueta, ej.
# "Escuadron") no se procesa porque es texto fijo del juego.
# ---------------------------------------------------------------------------
FILAS_TABLA = ["escuadron", "perdidas", "heridos", "heridos_leves", "supervivientes"]

_COL_IZQ = (0.2321, 0.4111)   # x approx 350-620 px @ 1508 de ancho
_COL_DER = (0.5968, 0.7958)   # x approx 900-1200 px @ 1508 de ancho

ROI_TABLA = {
    "escuadron":       {"left": (_COL_IZQ[0], 0.4765, _COL_IZQ[1], 0.5141), "right": (_COL_DER[0], 0.4765, _COL_DER[1], 0.5141)},
    "perdidas":        {"left": (_COL_IZQ[0], 0.5151, _COL_IZQ[1], 0.5527), "right": (_COL_DER[0], 0.5151, _COL_DER[1], 0.5527)},
    "heridos":         {"left": (_COL_IZQ[0], 0.5560, _COL_IZQ[1], 0.5936), "right": (_COL_DER[0], 0.5560, _COL_DER[1], 0.5936)},
    "heridos_leves":   {"left": (_COL_IZQ[0], 0.5955, _COL_IZQ[1], 0.6331), "right": (_COL_DER[0], 0.5955, _COL_DER[1], 0.6331)},
    "supervivientes":  {"left": (_COL_IZQ[0], 0.6350, _COL_IZQ[1], 0.6726), "right": (_COL_DER[0], 0.6350, _COL_DER[1], 0.6726)},
}

# ---------------------------------------------------------------------------
# Etiquetas legibles para la UI / tabla de resultados
# ---------------------------------------------------------------------------
ETIQUETAS_CAMPOS = {
    "nombre": "Nombre del jugador",
    "poder_perdido": "Total de poder perdido",
    "escuadron": "Escuadron",
    "perdidas": "Perdidas",
    "heridos": "Heridos",
    "heridos_leves": "Heridos leves",
    "supervivientes": "Supervivientes",
}

ORDEN_CAMPOS = [
    "nombre",
    "poder_perdido",
    "escuadron",
    "perdidas",
    "heridos",
    "heridos_leves",
    "supervivientes",
]

# Factor de escalado aplicado a cada recorte antes de pasarlo a Tesseract
# (mejora notablemente la precision del OCR en textos pequenos)
ESCALA_OCR = 3
