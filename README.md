# Extractor de Reportes de Batalla (OCR local)

Aplicación de escritorio 100% local que extrae datos de capturas de pantalla
de reportes de batalla del videojuego (probado con **Kingshot**) usando
**Python + OpenCV + Tesseract OCR**. No se conecta a internet ni guarda las
imágenes originales: cada imagen se procesa y se descarta de inmediato.

## Requisitos

1. **Python 3.10 o superior** (ver nota importante para macOS abajo)
2. **Tesseract OCR** instalado en el sistema (esto es un binario aparte, no
   solo una librería de Python):
   - **Windows:** descarga el instalador desde
     https://github.com/UB-Mannheim/tesseract/wiki y agrégalo al PATH.
   - **macOS:** `brew install tesseract`
   - **Linux (Debian/Ubuntu):** `sudo apt install tesseract-ocr`

### ⚠️ Importante para usuarios de macOS

**No uses el Python que viene preinstalado en macOS** (normalmente
`/usr/bin/python3`, versión 3.9.x). Ese Python trae una versión muy antigua
de Tcl/Tk (8.5, de ~2009) que tiene bugs conocidos de congelamiento y
pantallas en blanco/gris con Tkinter — no es un problema de esta app, es
una limitación de esa instalación de Python en particular.

Instala una versión moderna con Homebrew antes de crear el entorno virtual:

```bash
brew install python@3.12
```

Y usa explícitamente esa versión al crear el entorno virtual:

```bash
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 main.py
```

Puedes confirmar qué Tcl/Tk está usando tu entorno con:

```bash
python3 -c "import tkinter; print(tkinter.TkVersion)"
```

Si el resultado es `8.6` o mayor, estás bien. Si es `8.5`, ese Python no es
adecuado para correr esta app.

## Instalación

```bash
# 1. Crea un entorno virtual (opcional pero recomendado)
python3 -m venv venv
source venv/bin/activate        # En Windows: venv\Scripts\activate

# 2. Instala las dependencias de Python
pip install -r requirements.txt
```

## Uso

```bash
python3 main.py
```

1. Al abrir, verás una gráfica vacía y cuadros de información sin datos.
2. Presiona **"+ Agregar imagen(es)"** (abajo a la derecha) y selecciona una
   o varias capturas de pantalla del resumen de batalla.
3. Cada imagen se procesa individualmente; sus datos aparecen como dos filas
   en la tabla inferior (una para el **Atacante**, otra para el **Defensor**)
   y la gráfica se actualiza mostrando la evolución del poder perdido.
4. Selecciona cualquier fila de la tabla para ver su detalle completo en los
   cuadros de información de la derecha.
5. Si el OCR se equivoca en algún dato (esto puede pasar ocasionalmente con
   el **nombre del jugador**, ya que usa una fuente muy estilizada), puedes
   **hacer doble clic sobre la celda** en la tabla y corregirlo manualmente.

## Cómo funciona (resumen técnico)

- `config.py` — coordenadas (en fracciones del ancho/alto de la imagen) de
  cada campo a extraer, calibradas sobre una captura de referencia del
  juego. Como el layout del juego es siempre el mismo, estas coordenadas
  funcionan para cualquier resolución de imagen que mantenga ese mismo
  diseño.
- `ocr_processor.py` — recorta cada región, la preprocesa con OpenCV
  (escala de grises, reescalado, umbralización) y la pasa a Tesseract para
  obtener el texto.
- `main.py` — la interfaz gráfica (Tkinter + Matplotlib embebido).

## Si el juego cambia su interfaz o usas otro juego

Todas las coordenadas viven en `config.py`. Si tus capturas tienen un
layout distinto (otra resolución de aspecto, otro idioma, otro juego),
solo necesitas volver a calibrar los valores de ese archivo — el resto de
la app no requiere cambios.

También puedes ajustar cuál lado de la imagen corresponde a "atacante" y
cuál a "defensor" cambiando `LADO_ATACANTE` / `LADO_DEFENSOR` en
`config.py`, en caso de que tus reportes los muestren al revés.

## Persistencia de datos

Los registros procesados se guardan automáticamente en tu propia máquina en:

```
~/.extractor_batallas/registros.json
```

No se envían a internet ni se comparten con nadie — es un archivo de texto
plano local. Se guardan cada vez que procesas una imagen nueva o editas un
campo manualmente, y se recargan automáticamente la próxima vez que abras
la app.

## Precisión del OCR

Los campos numéricos (poder perdido, escuadrón, pérdidas, heridos, heridos
leves, supervivientes) se extraen con muy alta precisión, ya que están
sobre fondo claro y con una tipografía simple.

El **nombre del jugador** va sobre un degradado de color con una fuente
más estilizada, por lo que ocasionalmente el OCR puede confundir alguna
letra. Por eso la tabla permite edición manual (doble clic) para corregir
cualquier campo si hace falta.
