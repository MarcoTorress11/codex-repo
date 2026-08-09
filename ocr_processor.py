"""
ocr_processor.py
----------------
Toda la logica de vision por computadora y OCR vive aqui, separada de la
interfaz grafica. Recibe una ruta de imagen y devuelve un diccionario con
los datos ya extraidos para atacante y defensor.

Flujo por cada campo:
    1. Recortar la region de interes (ROI) segun config.py
    2. Preprocesar el recorte (escala de grises, reescalado, umbral)
    3. Pasar el recorte a Tesseract con el whitelist de caracteres adecuado
    4. Limpiar el texto resultante (quitar simbolos de iconos, espacios, etc.)
"""

import re
import hashlib
import cv2
import numpy as np
import pytesseract

import config


class ErrorProcesamiento(Exception):
    """Se lanza cuando una imagen no se puede procesar correctamente."""
    pass


# El nombre del jugador usa una fuente mas estilizada que los campos
# numericos; un factor de escala mayor mejora ligeramente su reconocimiento
# (verificado empiricamente contra capturas de referencia).
ESCALA_OCR_NOMBRE = 5

# Campos que representan conteos de tropas/poder y que el juego NUNCA
# muestra en negativo. Si Tesseract detecta un "-" en estos campos es un
# falso positivo (un trazo o icono cercano confundido con un guion), asi que
# se elimina. "poder_perdido" es el UNICO campo que si puede ser negativo.
CAMPOS_NUNCA_NEGATIVOS = {"escuadron", "perdidas", "heridos", "heridos_leves", "supervivientes"}


def calcular_hash_imagen(ruta_imagen):
    """Calcula un hash SHA-256 del contenido del archivo, usado para detectar
    imagenes duplicadas antes de procesarlas (no se guarda la imagen, solo
    este hash corto)."""
    sha256 = hashlib.sha256()
    with open(ruta_imagen, "rb") as f:
        for bloque in iter(lambda: f.read(65536), b""):
            sha256.update(bloque)
    return sha256.hexdigest()


def _recorte_fraccional(imagen, roi_fraccional):
    """Convierte una ROI en fracciones (0-1) a pixeles y recorta la imagen."""
    h, w = imagen.shape[:2]
    x0f, y0f, x1f, y1f = roi_fraccional
    x0, y0, x1, y1 = int(x0f * w), int(y0f * h), int(x1f * w), int(y1f * h)
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, w), min(y1, h)
    if x1 <= x0 or y1 <= y0:
        raise ErrorProcesamiento("Region de interes invalida para esta imagen.")
    return imagen[y0:y1, x0:x1]


def _preprocesar_fondo_claro(recorte):
    """
    Para campos sobre fondo claro/crema con texto oscuro (los campos numericos
    de la tabla): escala de grises + umbral Otsu funciona muy bien.
    """
    gris = cv2.cvtColor(recorte, cv2.COLOR_BGR2GRAY)
    gris = cv2.resize(
        gris, None,
        fx=config.ESCALA_OCR, fy=config.ESCALA_OCR,
        interpolation=cv2.INTER_CUBIC,
    )
    gris = cv2.bilateralFilter(gris, 7, 50, 50)
    _, umbral = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return umbral


def _preprocesar_fondo_color(recorte, umbral_fijo=195, escala=None):
    """
    Para el nombre del jugador, que va sobre un degradado de color (azul/rojo)
    con texto blanco. Un umbral Otsu falla aqui porque el fondo varia de tono
    dentro del mismo recorte; en cambio usamos un umbral fijo sobre el brillo
    para aislar el texto blanco y lo invertimos (texto oscuro sobre fondo
    blanco, que es lo que Tesseract espera).
    """
    escala = escala or config.ESCALA_OCR
    gris = cv2.cvtColor(recorte, cv2.COLOR_BGR2GRAY)
    gris = cv2.resize(
        gris, None,
        fx=escala, fy=escala,
        interpolation=cv2.INTER_CUBIC,
    )
    _, umbral = cv2.threshold(gris, umbral_fijo, 255, cv2.THRESH_BINARY_INV)
    umbral = cv2.copyMakeBorder(umbral, 15, 15, 15, 15, cv2.BORDER_CONSTANT, value=255)
    return umbral


def _ocr_texto(recorte, whitelist=None, psm=7):
    """Ejecuta Tesseract sobre un recorte ya preprocesado."""
    config_tess = f"--psm {psm}"
    if whitelist:
        config_tess += f" -c tessedit_char_whitelist={whitelist}"
    texto = pytesseract.image_to_string(recorte, config=config_tess)
    return texto.strip()


def _limpiar_numero(texto):
    """Deja solo digitos, puntos y signo negativo; normaliza separadores de miles."""
    texto = texto.replace(" ", "")
    match = re.search(r"-?[\d.,]+", texto)
    if not match:
        return texto.strip()
    return match.group(0)


def _limpiar_nombre(texto):
    """Limpia saltos de linea y espacios extra del nombre del jugador."""
    return " ".join(texto.split())


WHITELIST_NUMERICO = "0123456789.,-"
WHITELIST_NOMBRE = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz[]_."


def _extraer_lado(imagen, lado):
    """Extrae los 7 campos de un lado (atacante o defensor) de la imagen."""
    datos = {}

    recorte_nombre = _preprocesar_fondo_color(
        _recorte_fraccional(imagen, config.ROI_NOMBRE[lado]), escala=ESCALA_OCR_NOMBRE
    )
    datos["nombre"] = _limpiar_nombre(_ocr_texto(recorte_nombre, WHITELIST_NOMBRE, psm=7))

    recorte_poder = _preprocesar_fondo_claro(_recorte_fraccional(imagen, config.ROI_PODER_PERDIDO[lado]))
    datos["poder_perdido"] = _limpiar_numero(_ocr_texto(recorte_poder, WHITELIST_NUMERICO))

    for campo in config.FILAS_TABLA:
        roi = config.ROI_TABLA[campo][lado]
        recorte = _preprocesar_fondo_claro(_recorte_fraccional(imagen, roi))
        valor = _limpiar_numero(_ocr_texto(recorte, WHITELIST_NUMERICO))
        if campo in CAMPOS_NUNCA_NEGATIVOS:
            valor = valor.lstrip("-")
        datos[campo] = valor

    return datos


def procesar_imagen(ruta_imagen):
    """
    Procesa una imagen de reporte de batalla y devuelve:
        {
            "atacante": {nombre, poder_perdido, escuadron, perdidas,
                         heridos, heridos_leves, supervivientes},
            "defensor": {...mismos campos...}
        }
    No guarda ni conserva la imagen; solo la lee para extraer los datos.
    """
    imagen = cv2.imread(ruta_imagen)
    if imagen is None:
        raise ErrorProcesamiento(f"No se pudo abrir la imagen: {ruta_imagen}")

    atacante = _extraer_lado(imagen, config.LADO_ATACANTE)
    defensor = _extraer_lado(imagen, config.LADO_DEFENSOR)

    return {"atacante": atacante, "defensor": defensor}
