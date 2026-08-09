"""
comparar_ocr_nombres.py
------------------------
Script INDEPENDIENTE (no modifica la app principal) para comparar 3 motores
de OCR sobre el campo mas problematico de la app: el NOMBRE DEL JUGADOR,
que va sobre un degradado de color con una fuente muy estilizada.

Motores comparados:
    1. Tesseract       - el que usa la app actualmente (via pytesseract)
    2. EasyOCR         - red neuronal (PyTorch), mas pesada pero generalmente
                         mas robusta con fuentes estilizadas y fondos de color
    3. RapidOCR         - red neuronal (ONNX Runtime), mucho mas liviana que
                         EasyOCR (no requiere PyTorch) y tambien basada en
                         deep learning

Los tres corren 100% localmente (sin nube) una vez descargados sus modelos.
Nota importante: EasyOCR y RapidOCR descargan un modelo pre-entrenado la
PRIMERA vez que se usan (unos MB, una sola vez). Despues de esa descarga
inicial, el reconocimiento ya no requiere internet.

COMO USAR:
    1. Instala las dependencias necesarias (ve requirements-experimentos.txt
       en esta misma carpeta).
    2. Ejecuta: python3 comparar_ocr_nombres.py ruta/a/tu/captura.png
       (si no pasas una ruta, usa la imagen de referencia incluida si existe)
    3. Revisa la tabla comparativa que imprime: texto reconocido, tiempo
       tomado, y si logro conservar los corchetes "[ ]" de la alianza.

Este script es solo para EVALUAR cual biblioteca conviene mas; no reemplaza
ocr_processor.py de la app principal a menos que tu decidas migrar despues
de ver los resultados.
"""

import sys
import time
import os

import cv2
import numpy as np

# Aseguramos poder importar config.py y ocr_processor.py de la app principal
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import config  # noqa: E402


def recortar_region_nombre(ruta_imagen, lado):
    """Recorta la region del nombre (sin ningun preprocesamiento) usando las
    mismas coordenadas que ya usa la app principal en config.py."""
    imagen = cv2.imread(ruta_imagen)
    if imagen is None:
        raise FileNotFoundError(f"No se pudo abrir la imagen: {ruta_imagen}")
    h, w = imagen.shape[:2]
    x0f, y0f, x1f, y1f = config.ROI_NOMBRE[lado]
    x0, y0, x1, y1 = int(x0f * w), int(y0f * h), int(x1f * w), int(y1f * h)
    return imagen[y0:y1, x0:x1]


# ---------------------------------------------------------------------------
# Motor 1: Tesseract (el que ya usa la app, con su preprocesamiento actual)
# ---------------------------------------------------------------------------
def reconocer_con_tesseract(recorte_bgr):
    import pytesseract

    gris = cv2.cvtColor(recorte_bgr, cv2.COLOR_BGR2GRAY)
    gris = cv2.resize(gris, None, fx=5, fy=5, interpolation=cv2.INTER_CUBIC)
    _, umbral = cv2.threshold(gris, 195, 255, cv2.THRESH_BINARY_INV)
    umbral = cv2.copyMakeBorder(umbral, 15, 15, 15, 15, cv2.BORDER_CONSTANT, value=255)

    whitelist = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz[]_."
    inicio = time.time()
    texto = pytesseract.image_to_string(
        umbral, config=f"--psm 7 -c tessedit_char_whitelist={whitelist}"
    ).strip()
    duracion = time.time() - inicio
    return texto, duracion


# ---------------------------------------------------------------------------
# Motor 2: EasyOCR (deep learning, PyTorch)
# ---------------------------------------------------------------------------
_lector_easyocr = None


def reconocer_con_easyocr(recorte_bgr):
    global _lector_easyocr
    import easyocr

    if _lector_easyocr is None:
        # gpu=False para forzar CPU (no todas las maquinas tienen GPU);
        # esto es mas lento pero funciona en cualquier laptop.
        _lector_easyocr = easyocr.Reader(["en"], gpu=False, verbose=False)

    recorte_rgb = cv2.cvtColor(recorte_bgr, cv2.COLOR_BGR2RGB)
    inicio = time.time()
    resultados = _lector_easyocr.readtext(recorte_rgb, detail=1)
    duracion = time.time() - inicio
    if not resultados:
        return "", duracion, 0.0
    # Igual que con RapidOCR: nos quedamos con la deteccion de mayor
    # confianza para evitar que se cuele ruido de la fila de coordenadas.
    mejor = max(resultados, key=lambda r: r[2])
    return mejor[1].strip(), duracion, mejor[2]


# ---------------------------------------------------------------------------
# Motor 3: RapidOCR (deep learning, ONNX Runtime - sin PyTorch)
# ---------------------------------------------------------------------------
_lector_rapidocr = None


def reconocer_con_rapidocr(recorte_bgr):
    global _lector_rapidocr
    from rapidocr_onnxruntime import RapidOCR

    if _lector_rapidocr is None:
        _lector_rapidocr = RapidOCR()

    inicio = time.time()
    resultados, _ = _lector_rapidocr(recorte_bgr)
    duracion = time.time() - inicio
    if not resultados:
        return "", duracion, 0.0

    # El recorte de "nombre" a veces alcanza a incluir el borde de la fila de
    # coordenadas (X:.. Y:..) debajo del nombre. RapidOCR detecta cada linea
    # de texto por separado (a diferencia de Tesseract, que las mezcla), asi
    # que nos quedamos solo con la deteccion de MAYOR CONFIANZA -> en la
    # practica, resulta ser siempre el nombre real y no el ruido de abajo.
    mejor = max(resultados, key=lambda r: r[2])
    texto, confianza = mejor[1], mejor[2]
    return texto.strip(), duracion, confianza


def comparar(ruta_imagen):
    print(f"\n{'='*70}\nComparando OCR sobre: {ruta_imagen}\n{'='*70}")

    for lado, etiqueta_lado in (("left", "IZQUIERDA (defensor en la referencia)"),
                                 ("right", "DERECHA (atacante en la referencia)")):
        recorte = recortar_region_nombre(ruta_imagen, lado)
        print(f"\n--- Nombre del lado {etiqueta_lado} ---")

        texto_tess, t_tess = reconocer_con_tesseract(recorte)
        print(f"  Tesseract  ({t_tess:.2f}s): {texto_tess!r}")

        try:
            texto_easy, t_easy, conf_easy = reconocer_con_easyocr(recorte)
            print(f"  EasyOCR    ({t_easy:.2f}s, confianza {conf_easy:.0%}): {texto_easy!r}")
        except Exception as e:
            print(f"  EasyOCR    -> ERROR: {e}")

        try:
            texto_rapid, t_rapid, conf_rapid = reconocer_con_rapidocr(recorte)
            print(f"  RapidOCR   ({t_rapid:.2f}s, confianza {conf_rapid:.0%}): {texto_rapid!r}")
        except Exception as e:
            print(f"  RapidOCR   -> ERROR: {e}")

    print(f"\n{'='*70}")
    print("Nota: compara cual texto se parece mas al nombre real que tu ves")
    print("en la imagen (incluyendo los corchetes [ ] de la alianza).")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ruta = sys.argv[1]
    else:
        # Imagen de referencia usada durante el desarrollo de la app
        ruta = os.path.join(os.path.dirname(__file__), "..", "test_ref.png")
        if not os.path.exists(ruta):
            print("Uso: python3 comparar_ocr_nombres.py ruta/a/tu/captura.png")
            sys.exit(1)

    comparar(ruta)
