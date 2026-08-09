"""
main.py
-------
Interfaz grafica de la aplicacion "Extractor de Reportes de Batalla".

Estructura de la ventana:
    - Barra superior con tarjetas de resumen (KPIs).
    - Panel de grafica (con selector de metrica) + cuadros de detalle a la
      derecha, vacios hasta que el usuario selecciona un registro.
    - Barra de filtros (fecha, nombre de jugador, rol).
    - Tabla con un registro por imagen procesada (atacante y defensor en la
      misma fila).
    - Boton "Agregar imagen(es)" abajo a la derecha.

La aplicacion no guarda las imagenes originales; solo se leen en memoria el
tiempo necesario para extraer los datos y luego se descartan.
"""

import os
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import config
from ocr_processor import procesar_imagen, calcular_hash_imagen, ErrorProcesamiento

try:
    from openpyxl import Workbook
    OPENPYXL_DISPONIBLE = True
except ImportError:
    OPENPYXL_DISPONIBLE = False

try:
    from tkcalendar import DateEntry
    TKCALENDAR_DISPONIBLE = True
except ImportError:
    TKCALENDAR_DISPONIBLE = False

# ---------------------------------------------------------------------------
# Persistencia local: los registros (y los hashes de imagenes ya procesadas,
# para detectar duplicados) se guardan en un archivo JSON en el directorio
# del usuario, para que no se pierdan al cerrar la app. Nunca se envian a
# internet; es un archivo de texto plano en tu propia maquina.
# ---------------------------------------------------------------------------
RUTA_DATOS_DIR = os.path.join(os.path.expanduser("~"), ".extractor_batallas")
RUTA_DATOS = os.path.join(RUTA_DATOS_DIR, "registros.json")


# ---------------------------------------------------------------------------
# Paleta de colores (tema oscuro)
# ---------------------------------------------------------------------------
COLOR_FONDO = "#0f1621"
COLOR_TARJETA = "#161f2e"
COLOR_BORDE = "#232d3f"
COLOR_TEXTO = "#e5e7eb"
COLOR_TEXTO_TENUE = "#8b93a7"
COLOR_ACENTO_ATACANTE = "#ef4444"
COLOR_ACENTO_DEFENSOR = "#3b82f6"
COLOR_ACENTO_VERDE = "#22c55e"
COLOR_BOTON = "#3b82f6"
COLOR_BOTON_TEXTO = "#ffffff"

METRICAS_GRAFICABLES = [
    ("poder_perdido", "Poder perdido"),
    ("escuadron", "Escuadron"),
    ("perdidas", "Perdidas"),
    ("heridos", "Heridos"),
    ("heridos_leves", "Heridos leves"),
    ("supervivientes", "Supervivientes"),
]

COLUMNAS_HIJOS = ["rol"] + ["nombre", "poder_perdido", "escuadron", "perdidas", "heridos", "heridos_leves", "supervivientes"]
ENCABEZADOS_HIJOS = ["Rol", "Nombre del jugador", "Poder perdido", "Escuadron", "Perdidas", "Heridos", "Heridos leves", "Supervivientes"]
CAMPOS_POR_ROL = ["nombre", "poder_perdido", "escuadron", "perdidas", "heridos", "heridos_leves", "supervivientes"]


class AppReportesBatalla(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Extractor de Reportes de Batalla")
        self.geometry("1440x900")
        self.minsize(1100, 700)
        self.configure(bg=COLOR_FONDO)

        self.registros = []
        self.hashes_procesados = set()
        self._cargar_datos()
        self._mapa_filas = {}
        self.registro_seleccionado = None
        self.metrica_seleccionada = tk.StringVar(value="poder_perdido")
        self.var_filtro_nombre = tk.StringVar()
        self.var_filtro_rol = tk.StringVar(value="Todos")
        self.var_filtro_desde = tk.StringVar()
        self.var_filtro_hasta = tk.StringVar()

        self._configurar_estilos()
        self._construir_layout()
        self._refrescar_vista()
        self.protocol("WM_DELETE_WINDOW", self._on_cerrar)

    # ------------------------------------------------------------------
    # Persistencia local (JSON en el directorio del usuario)
    # ------------------------------------------------------------------
    def _cargar_datos(self):
        try:
            with open(RUTA_DATOS, "r", encoding="utf-8") as f:
                datos = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return
        if isinstance(datos, list):
            # Formato antiguo: una lista simple de registros, sin hashes.
            self.registros = datos
        elif isinstance(datos, dict):
            self.registros = datos.get("registros", [])
            self.hashes_procesados = set(datos.get("hashes_imagenes", []))

    def _guardar_registros(self):
        try:
            os.makedirs(RUTA_DATOS_DIR, exist_ok=True)
            datos = {
                "registros": self.registros,
                "hashes_imagenes": list(self.hashes_procesados),
            }
            with open(RUTA_DATOS, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=2)
        except OSError:
            pass  # si falla el guardado no debe interrumpir el uso de la app

    def _on_cerrar(self):
        self._guardar_registros()
        self.destroy()

    # ------------------------------------------------------------------
    # Estilos (tema oscuro)
    # ------------------------------------------------------------------
    def _configurar_estilos(self):
        estilo = ttk.Style(self)
        estilo.theme_use("clam")

        estilo.configure("TFrame", background=COLOR_FONDO)
        estilo.configure("Tarjeta.TFrame", background=COLOR_TARJETA, relief="flat")
        estilo.configure("TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO, font=("Helvetica", 10))
        estilo.configure("Tarjeta.TLabel", background=COLOR_TARJETA, foreground=COLOR_TEXTO)
        estilo.configure("Tenue.TLabel", background=COLOR_TARJETA, foreground=COLOR_TEXTO_TENUE,
                          font=("Helvetica", 9))
        estilo.configure("KPI.TLabel", background=COLOR_TARJETA, foreground=COLOR_TEXTO,
                          font=("Helvetica", 20, "bold"))
        estilo.configure("KPIVerde.TLabel", background=COLOR_TARJETA, foreground=COLOR_ACENTO_VERDE,
                          font=("Helvetica", 20, "bold"))
        estilo.configure("Titulo.TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO,
                          font=("Helvetica", 16, "bold"))
        estilo.configure("SubTitulo.TLabel", background=COLOR_TARJETA, foreground=COLOR_TEXTO,
                          font=("Helvetica", 11, "bold"))

        estilo.configure("TButton", background=COLOR_BOTON, foreground=COLOR_BOTON_TEXTO,
                          font=("Helvetica", 10, "bold"), padding=8, borderwidth=0)
        estilo.map("TButton", background=[("active", "#2563eb")])

        estilo.configure("TEntry", fieldbackground=COLOR_TARJETA, foreground=COLOR_TEXTO,
                          insertcolor=COLOR_TEXTO, borderwidth=1)
        estilo.configure("TCombobox", fieldbackground=COLOR_TARJETA, background=COLOR_TARJETA,
                          foreground=COLOR_TEXTO, arrowcolor=COLOR_TEXTO)
        estilo.map("TCombobox", fieldbackground=[("readonly", COLOR_TARJETA)],
                   foreground=[("readonly", COLOR_TEXTO)])

        estilo.configure("Treeview", background=COLOR_TARJETA, fieldbackground=COLOR_TARJETA,
                          foreground=COLOR_TEXTO, rowheight=26, borderwidth=0)
        estilo.configure("Treeview.Heading", background=COLOR_BORDE, foreground=COLOR_TEXTO,
                          font=("Helvetica", 9, "bold"), relief="flat")
        estilo.map("Treeview", background=[("selected", "#28405f")])
        estilo.configure("TLabelframe", background=COLOR_FONDO, foreground=COLOR_TEXTO, borderwidth=0)
        estilo.configure("TLabelframe.Label", background=COLOR_FONDO, foreground=COLOR_TEXTO_TENUE,
                          font=("Helvetica", 10, "bold"))
        estilo.configure("TSeparator", background=COLOR_BORDE)

    def _crear_selector_fecha(self, parent, variable):
        """Crea un selector de fecha con calendario desplegable (tkcalendar)
        enlazado a la variable de filtro dada. Empieza vacio (sin filtro)
        hasta que el usuario elige una fecha; el boton 'Limpiar filtros' lo
        vuelve a vaciar."""
        entrada = DateEntry(
            parent, width=10, date_pattern="yyyy-mm-dd",
            background=COLOR_BOTON, foreground=COLOR_BOTON_TEXTO,
            borderwidth=0, headersbackground=COLOR_BORDE, headersforeground=COLOR_TEXTO,
            normalbackground=COLOR_TARJETA, normalforeground=COLOR_TEXTO,
            weekendbackground=COLOR_TARJETA, weekendforeground=COLOR_TEXTO,
            selectbackground=COLOR_BOTON,
        )
        entrada.delete(0, "end")  # que inicie vacio en vez de mostrar la fecha de hoy

        def _al_seleccionar(event=None):
            variable.set(entrada.get())

        entrada.bind("<<DateEntrySelected>>", _al_seleccionar)
        entrada.bind("<FocusOut>", lambda e: variable.set(entrada.get()))
        self._selectores_fecha = getattr(self, "_selectores_fecha", [])
        self._selectores_fecha.append((entrada, variable))
        return entrada

    # ------------------------------------------------------------------
    # Construccion de la interfaz
    # ------------------------------------------------------------------
    def _construir_layout(self):
        contenedor = ttk.Frame(self)
        contenedor.pack(fill="both", expand=True, padx=16, pady=12)
        contenedor.columnconfigure(0, weight=1)
        # Filas fijas (encabezado, kpis, filtros, boton) pesan 0; la grafica
        # y la tabla se reparten el espacio restante, dandole mas prioridad
        # a la tabla para que siempre se alcancen a ver registros.
        contenedor.rowconfigure(2, weight=2)  # panel_superior (grafica+detalle)
        contenedor.rowconfigure(5, weight=3)  # tabla

        # --- Encabezado --------------------------------------------------
        encabezado = ttk.Frame(contenedor)
        encabezado.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ttk.Label(encabezado, text="⚔  Extractor de Reportes de Batalla", style="Titulo.TLabel").pack(side="left")

        # --- Tarjetas KPI --------------------------------------------------
        fila_kpi = ttk.Frame(contenedor)
        fila_kpi.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.kpi_vars = {}
        kpis = [
            ("batallas", "BATALLAS PROCESADAS", "0"),
            ("poder_atacante", "PODER PERDIDO (ATACANTE)", "0"),
            ("poder_defensor", "PODER PERDIDO (DEFENSOR)", "0"),
            ("jugadores", "JUGADORES DISTINTOS", "0"),
        ]
        for clave, titulo, valor_inicial in kpis:
            tarjeta = ttk.Frame(fila_kpi, style="Tarjeta.TFrame", padding=10)
            tarjeta.pack(side="left", fill="both", expand=True, padx=(0, 12))
            ttk.Label(tarjeta, text=titulo, style="Tenue.TLabel").pack(anchor="w")
            var = tk.StringVar(value=valor_inicial)
            ttk.Label(tarjeta, textvariable=var, style="KPI.TLabel").pack(anchor="w", pady=(4, 0))
            self.kpi_vars[clave] = var

        # --- Grafica + detalle --------------------------------------------
        panel_superior = ttk.Frame(contenedor)
        panel_superior.grid(row=2, column=0, sticky="nsew", pady=(0, 10))

        frame_grafica = ttk.Frame(panel_superior, style="Tarjeta.TFrame", padding=12)
        frame_grafica.pack(side="left", fill="both", expand=True)

        barra_grafica = ttk.Frame(frame_grafica, style="Tarjeta.TFrame")
        barra_grafica.pack(fill="x", pady=(0, 6))
        ttk.Label(barra_grafica, text="📈 Evolucion por batalla", style="SubTitulo.TLabel").pack(side="left")
        ttk.Label(barra_grafica, text="Metrica:", style="Tarjeta.TLabel").pack(side="left", padx=(20, 6))
        combo_metrica = ttk.Combobox(
            barra_grafica, textvariable=self.metrica_seleccionada, state="readonly", width=18,
            values=[etiqueta for _, etiqueta in METRICAS_GRAFICABLES],
        )
        combo_metrica.current(0)
        combo_metrica.pack(side="left")
        combo_metrica.bind("<<ComboboxSelected>>", lambda e: self._actualizar_grafica())

        self.figura = Figure(figsize=(6, 3), dpi=100, facecolor=COLOR_TARJETA)
        self.ax = self.figura.add_subplot(111)
        self._estilizar_ejes()
        self._dibujar_grafica_vacia()

        self.canvas_grafica = FigureCanvasTkAgg(self.figura, master=frame_grafica)
        self.canvas_grafica.get_tk_widget().configure(bg=COLOR_TARJETA, highlightthickness=0)
        self.canvas_grafica.get_tk_widget().pack(fill="both", expand=True)

        # --- Cuadros de informacion complementaria (derecha) ---------------
        # --- Cuadros de informacion complementaria (derecha con Scroll) ---
        frame_info = ttk.Frame(panel_superior, style="Tarjeta.TFrame", padding=14)
        frame_info.pack(side="right", fill="y", padx=(14, 0))
        frame_info.configure(width=460)
        frame_info.pack_propagate(False)

        # 1. Título fijo arriba (fuera del scroll para que siempre sea visible)
        ttk.Label(
            frame_info, text="Detalle de la batalla seleccionada", style="SubTitulo.TLabel"
        ).pack(anchor="w", pady=(0, 8))

        # --- Contenedor con Canvas y Scrollbar ---
        container_canvas = ttk.Frame(frame_info, style="Tarjeta.TFrame")
        container_canvas.pack(fill="both", expand=True)

        canvas = tk.Canvas(container_canvas, bg=COLOR_TARJETA, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container_canvas, orient="vertical", command=canvas.yview)

        # Frame interno que contendrá los datos
        scrollable_frame = ttk.Frame(canvas, style="Tarjeta.TFrame")

        # Creamos la ventana fijando el ancho exacto del panel (ej. 430px para dar espacio al scroll)
        canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw", width=430)

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")),
        )

        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")


        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")


        canvas.bind_all("<MouseWheel>", _on_mousewheel)


        # --- Elementos internos ---
        self.vars_info = {}

        # Fecha arriba
        fila_fecha = ttk.Frame(scrollable_frame, style="Tarjeta.TFrame")
        fila_fecha.pack(fill="x", pady=(0, 10))
        ttk.Label(fila_fecha, text="Fecha:", style="Tenue.TLabel").pack(side="left")
        var_fecha = tk.StringVar(value="—")
        ttk.Label(fila_fecha, textvariable=var_fecha, style="Tarjeta.TLabel").pack(
            side="left", padx=(6, 0)
        )
        self.vars_info["fecha"] = var_fecha

        # Contenedor de las dos columnas (Atacante y Defensor lado a lado)
        fila_columnas = ttk.Frame(scrollable_frame, style="Tarjeta.TFrame")
        fila_columnas.pack(fill="x", expand=True)

        for rol, color in (
            ("atacante", COLOR_ACENTO_ATACANTE),
            ("defensor", COLOR_ACENTO_DEFENSOR),
        ):
            # Cada columna ocupa exactamente el 50% del ancho disponible de forma simétrica
            columna = ttk.Frame(fila_columnas, style="Tarjeta.TFrame")
            columna.pack(
                side="left",
                fill="both",
                expand=True,
                padx=(0, 6) if rol == "atacante" else (6, 0),
            )

            titulo_frame = tk.Frame(columna, bg=COLOR_TARJETA)
            titulo_frame.pack(fill="x", pady=(0, 4))
            tk.Label(
                titulo_frame, text="●", fg=color, bg=COLOR_TARJETA, font=("Helvetica", 12)
            ).pack(side="left")
            ttk.Label(titulo_frame, text=rol.upper(), style="SubTitulo.TLabel").pack(
                side="left", padx=(4, 0)
            )

            for campo in config.ORDEN_CAMPOS:
                clave = f"{rol}_{campo}"
                fila = ttk.Frame(columna, style="Tarjeta.TFrame")
                fila.pack(fill="x", pady=2)
                ttk.Label(
                    fila,
                    text=config.ETIQUETAS_CAMPOS[campo],
                    style="Tenue.TLabel",
                    font=("Helvetica", 8),
                    wraplength=190,  # Ajustado al nuevo ancho de columna para evitar cortes
                    justify="left",
                ).pack(anchor="w")
                var = tk.StringVar(value="—")
                ttk.Label(
                    fila,
                    textvariable=var,
                    style="Tarjeta.TLabel",
                    font=("Helvetica", 10, "bold"),
                ).pack(anchor="w")
                self.vars_info[clave] = var

        # --- Barra de filtros -----------------------------------------------
        frame_filtros = ttk.Frame(contenedor, style="Tarjeta.TFrame", padding=10)
        frame_filtros.grid(row=3, column=0, sticky="ew", pady=(0, 8))

        ttk.Label(frame_filtros, text="Desde:", style="Tarjeta.TLabel").pack(side="left", padx=(0, 4))
        if TKCALENDAR_DISPONIBLE:
            self._crear_selector_fecha(frame_filtros, self.var_filtro_desde).pack(side="left", padx=(0, 12))
            self._crear_selector_fecha_hasta_pendiente = False
        else:
            ttk.Entry(frame_filtros, textvariable=self.var_filtro_desde, width=12).pack(side="left", padx=(0, 12))
        ttk.Label(frame_filtros, text="Hasta:", style="Tarjeta.TLabel").pack(side="left", padx=(0, 4))
        if TKCALENDAR_DISPONIBLE:
            self._crear_selector_fecha(frame_filtros, self.var_filtro_hasta).pack(side="left", padx=(0, 12))
        else:
            ttk.Entry(frame_filtros, textvariable=self.var_filtro_hasta, width=12).pack(side="left", padx=(0, 12))
        if not TKCALENDAR_DISPONIBLE:
            ttk.Label(frame_filtros, text="(AAAA-MM-DD)", style="Tenue.TLabel").pack(side="left", padx=(0, 20))

        ttk.Label(frame_filtros, text="Jugador:", style="Tarjeta.TLabel").pack(side="left", padx=(0, 4))
        ttk.Entry(frame_filtros, textvariable=self.var_filtro_nombre, width=20).pack(side="left", padx=(0, 20))

        ttk.Label(frame_filtros, text="Rol:", style="Tarjeta.TLabel").pack(side="left", padx=(0, 4))
        combo_rol = ttk.Combobox(frame_filtros, textvariable=self.var_filtro_rol, state="readonly", width=12,
                                  values=["Todos", "Atacante", "Defensor"])
        combo_rol.pack(side="left", padx=(0, 20))

        ttk.Button(frame_filtros, text="Filtrar", command=self._refrescar_vista).pack(side="left", padx=(0, 8))
        ttk.Button(frame_filtros, text="Limpiar filtros", command=self._limpiar_filtros).pack(side="left", padx=(0, 8))
        ttk.Button(frame_filtros, text="📊 Exportar a Excel", command=self._exportar_excel).pack(side="left", padx=(0, 8))
        ttk.Button(frame_filtros, text="👤 Historial de jugador", command=self._abrir_historial_jugador).pack(side="left")

        # --- Boton de carga + estado ------------------------------------
        frame_boton = ttk.Frame(contenedor)
        frame_boton.grid(row=4, column=0, sticky="ew", pady=(0, 8))
        ttk.Button(frame_boton, text="+ Agregar imagen(es)", command=self._on_agregar_imagenes).pack(side="right")
        ttk.Button(frame_boton, text="+ Registro manual",
                   command=lambda: self._abrir_dialogo_registro(None)).pack(side="right", padx=(0, 8))
        ttk.Button(frame_boton, text="Editar seleccionado",
                   command=self._on_editar_seleccionado).pack(side="right", padx=(0, 8))
        self.etiqueta_estado = ttk.Label(frame_boton, text="")
        self.etiqueta_estado.pack(side="left")

        # --- Tabla de registros (agrupada por fecha) ------------------------
        frame_tabla_contenedor = ttk.Frame(contenedor)
        frame_tabla_contenedor.grid(row=5, column=0, sticky="nsew")
        frame_tabla_contenedor.rowconfigure(1, weight=1)
        frame_tabla_contenedor.columnconfigure(0, weight=1)

        self.var_titulo_tabla = tk.StringVar(value="Registros procesados (0)")
        ttk.Label(frame_tabla_contenedor, textvariable=self.var_titulo_tabla, style="Titulo.TLabel",
                  font=("Helvetica", 11, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 6))

        frame_tabla = ttk.Frame(frame_tabla_contenedor, style="Tarjeta.TFrame", padding=6)
        frame_tabla.grid(row=1, column=0, sticky="nsew")

        self.tabla = ttk.Treeview(
            frame_tabla, columns=COLUMNAS_HIJOS, show="tree headings", height=12,
        )
        self.tabla.heading("#0", text="Fecha")
        self.tabla.column("#0", width=150, anchor="w")
        for col, texto in zip(COLUMNAS_HIJOS, ENCABEZADOS_HIJOS):
            self.tabla.heading(col, text=texto)
            ancho = 90 if col == "rol" else 150 if col == "nombre" else 110
            self.tabla.column(col, width=ancho, anchor="center")

        self.tabla.tag_configure("atacante", background="#3a2020", foreground=COLOR_TEXTO)
        self.tabla.tag_configure("defensor", background="#1f2d43", foreground=COLOR_TEXTO)

        vscroll = ttk.Scrollbar(frame_tabla, orient="vertical", command=self.tabla.yview)
        hscroll = ttk.Scrollbar(frame_tabla, orient="horizontal", command=self.tabla.xview)
        self.tabla.configure(yscroll=vscroll.set, xscroll=hscroll.set)
        self.tabla.grid(row=0, column=0, sticky="nsew")
        vscroll.grid(row=0, column=1, sticky="ns")
        hscroll.grid(row=1, column=0, sticky="ew")
        frame_tabla.rowconfigure(0, weight=1)
        frame_tabla.columnconfigure(0, weight=1)

        self.tabla.bind("<<TreeviewSelect>>", self._on_seleccionar_fila)
        self.tabla.bind("<Double-1>", self._on_doble_clic_celda)

    def _estilizar_ejes(self):
        self.ax.set_facecolor(COLOR_TARJETA)
        for spine in self.ax.spines.values():
            spine.set_color(COLOR_BORDE)
        self.ax.tick_params(colors=COLOR_TEXTO_TENUE, labelsize=8)
        self.ax.xaxis.label.set_color(COLOR_TEXTO_TENUE)
        self.ax.yaxis.label.set_color(COLOR_TEXTO_TENUE)
        self.ax.title.set_color(COLOR_TEXTO)

    def _dibujar_grafica_vacia(self, mensaje="Sin datos todavia\nAgrega una imagen para comenzar"):
        self.ax.clear()
        self._estilizar_ejes()
        self.ax.set_title("Evolucion por batalla")
        self.ax.text(
            0.5, 0.5, mensaje,
            ha="center", va="center", transform=self.ax.transAxes,
            fontsize=11, color=COLOR_TEXTO_TENUE,
        )
        self.ax.set_xticks([])
        self.ax.set_yticks([])

    def _on_editar_seleccionado(self):
        if self.registro_seleccionado is None:
            messagebox.showinfo("Nada seleccionado", "Selecciona una batalla en la tabla para editarla.")
            return
        self._abrir_dialogo_registro(self.registro_seleccionado)

    def _abrir_dialogo_registro(self, registro_existente):
        """Ventana emergente para crear un registro nuevo a mano, o editar
        uno existente por completo. Util cuando el OCR falla o no se puede
        subir la imagen (p. ej. un nombre mal leido). Tiene scroll vertical
        por si la ventana queda mas chica que el contenido."""
        es_edicion = registro_existente is not None
        ventana = tk.Toplevel(self)
        ventana.title("Editar registro" if es_edicion else "Nuevo registro manual")
        ventana.configure(bg=COLOR_TARJETA)
        ventana.geometry("640x560")
        ventana.transient(self)
        ventana.grab_set()

        # --- Area con scroll (canvas + scrollbar) ---------------------------
        area_scroll = tk.Frame(ventana, bg=COLOR_TARJETA)
        area_scroll.pack(fill="both", expand=True, padx=16, pady=(16, 0))

        canvas = tk.Canvas(area_scroll, bg=COLOR_TARJETA, highlightthickness=0)
        scrollbar = ttk.Scrollbar(area_scroll, orient="vertical", command=canvas.yview)
        contenedor = tk.Frame(canvas, bg=COLOR_TARJETA)

        contenedor.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=contenedor, anchor="nw", width=590)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def _scroll_rueda(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _scroll_rueda))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        tk.Label(contenedor, text="Fecha (AAAA-MM-DD HH:MM:SS):", bg=COLOR_TARJETA, fg=COLOR_TEXTO_TENUE,
                 font=("Helvetica", 9)).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 2))
        var_fecha = tk.StringVar(
            value=registro_existente["fecha"] if es_edicion else datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        tk.Entry(contenedor, textvariable=var_fecha, bg=COLOR_FONDO, fg=COLOR_TEXTO,
                 insertbackground=COLOR_TEXTO, relief="flat").grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 12))

        entradas = {}
        for col, (rol, color) in enumerate((("atacante", COLOR_ACENTO_ATACANTE), ("defensor", COLOR_ACENTO_DEFENSOR))):
            tk.Label(contenedor, text=rol.upper(), bg=COLOR_TARJETA, fg=color,
                     font=("Helvetica", 10, "bold")).grid(row=2, column=col, sticky="w", pady=(0, 4))
            fila = 3
            for campo in config.ORDEN_CAMPOS:
                tk.Label(contenedor, text=config.ETIQUETAS_CAMPOS[campo], bg=COLOR_TARJETA, fg=COLOR_TEXTO_TENUE,
                         font=("Helvetica", 8)).grid(row=fila, column=col, sticky="w", padx=(0, 10) if col == 0 else 0)
                fila += 1
                valor_inicial = registro_existente[rol][campo] if es_edicion else ""
                var = tk.StringVar(value=valor_inicial)
                tk.Entry(contenedor, textvariable=var, bg=COLOR_FONDO, fg=COLOR_TEXTO,
                         insertbackground=COLOR_TEXTO, relief="flat").grid(
                    row=fila, column=col, sticky="ew", padx=(0, 10) if col == 0 else 0, pady=(0, 6))
                entradas[f"{rol}_{campo}"] = var
                fila += 1

        contenedor.columnconfigure(0, weight=1)
        contenedor.columnconfigure(1, weight=1)

        etiqueta_error = tk.Label(contenedor, text="", bg=COLOR_TARJETA, fg=COLOR_ACENTO_ATACANTE,
                                    font=("Helvetica", 9))
        etiqueta_error.grid(row=fila, column=0, columnspan=2, sticky="w", pady=(4, 4))

        # --- Botones (fuera del area con scroll, siempre visibles) ---------
        botones = tk.Frame(ventana, bg=COLOR_TARJETA)
        botones.pack(fill="x", padx=16, pady=16)

        def guardar():
            nombre_at = entradas["atacante_nombre"].get().strip()
            nombre_df = entradas["defensor_nombre"].get().strip()
            if not nombre_at or not nombre_df:
                etiqueta_error.config(text="El nombre del jugador es obligatorio para ambos roles.")
                return

            nuevo_registro = {
                "fecha": var_fecha.get().strip(),
                "atacante": {campo: entradas[f"atacante_{campo}"].get().strip() for campo in config.ORDEN_CAMPOS},
                "defensor": {campo: entradas[f"defensor_{campo}"].get().strip() for campo in config.ORDEN_CAMPOS},
            }

            if es_edicion:
                registro_existente.update(nuevo_registro)
            else:
                self.registros.append(nuevo_registro)

            self._guardar_registros()
            self._refrescar_vista()
            canvas.unbind_all("<MouseWheel>")
            ventana.destroy()

        def cancelar():
            canvas.unbind_all("<MouseWheel>")
            ventana.destroy()

        tk.Button(botones, text="Cancelar", command=cancelar,
                  bg="#3a2020", fg=COLOR_TEXTO, activebackground="#4a2828", activeforeground=COLOR_TEXTO,
                  relief="flat", padx=16, pady=8, font=("Helvetica", 10, "bold")).pack(side="right", padx=(8, 0))
        tk.Button(botones, text="Guardar", command=guardar,
                  bg=COLOR_ACENTO_VERDE, fg="#0f1621", activebackground="#2fdb70", activeforeground="#0f1621",
                  relief="flat", padx=16, pady=8, font=("Helvetica", 10, "bold")).pack(side="right")

    # ------------------------------------------------------------------
    # Carga y procesamiento de imagenes
    # ------------------------------------------------------------------
    def _on_agregar_imagenes(self):
        rutas = filedialog.askopenfilenames(
            title="Selecciona una o varias imagenes de reportes de batalla",
            filetypes=[("Imagenes", "*.png *.jpg *.jpeg *.bmp *.webp")],
        )
        if not rutas:
            return

        procesadas, fallidas, duplicadas = 0, 0, 0
        total = len(rutas)
        for i, ruta in enumerate(rutas, start=1):
            self.etiqueta_estado.config(text=f"Procesando imagen {i} de {total}...")
            self.update_idletasks()

            try:
                hash_imagen = calcular_hash_imagen(ruta)
            except OSError as e:
                fallidas += 1
                messagebox.showerror("Error inesperado", f"No se pudo leer '{os.path.basename(ruta)}':\n{e}")
                continue

            if hash_imagen in self.hashes_procesados:
                duplicadas += 1
                messagebox.showwarning(
                    "Imagen duplicada",
                    f"'{os.path.basename(ruta)}' ya fue procesada anteriormente y se omitio.",
                )
                continue

            try:
                datos = procesar_imagen(ruta)
                registro = {
                    "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "atacante": datos["atacante"],
                    "defensor": datos["defensor"],
                }
                self.registros.append(registro)
                self.hashes_procesados.add(hash_imagen)
                procesadas += 1
            except ErrorProcesamiento as e:
                fallidas += 1
                messagebox.showwarning(
                    "No se pudo procesar",
                    f"La imagen '{os.path.basename(ruta)}' no se pudo procesar:\n{e}",
                )
            except Exception as e:
                fallidas += 1
                messagebox.showerror(
                    "Error inesperado",
                    f"Ocurrio un error procesando '{os.path.basename(ruta)}':\n{e}",
                )
            # La imagen nunca se copia ni se guarda en disco; solo se lee
            # desde su ruta original para extraer los datos (y calcular su
            # hash, que si se guarda, para detectar duplicados a futuro).

        mensaje_estado = f"Listo: {procesadas} imagen(es) procesada(s)"
        if duplicadas:
            mensaje_estado += f", {duplicadas} duplicada(s) omitida(s)"
        if fallidas:
            mensaje_estado += f", {fallidas} con error"
        self.etiqueta_estado.config(text=mensaje_estado)
        self._guardar_registros()
        self._refrescar_vista()

    # ------------------------------------------------------------------
    # Filtros
    # ------------------------------------------------------------------
    def _limpiar_filtros(self):
        self.var_filtro_nombre.set("")
        self.var_filtro_rol.set("Todos")
        self.var_filtro_desde.set("")
        self.var_filtro_hasta.set("")
        for entrada, _var in getattr(self, "_selectores_fecha", []):
            entrada.delete(0, "end")
        self._refrescar_vista()

    def _registros_filtrados(self):
        """Filtra las BATALLAS (por fecha y nombre). El filtro de Rol no
        quita batallas completas: controla que filas (Atacante/Defensor) se
        muestran, y se aplica en _repoblar_tabla via _roles_a_mostrar()."""
        nombre_filtro = self.var_filtro_nombre.get().strip().lower()
        rol_filtro = self.var_filtro_rol.get()
        desde = self.var_filtro_desde.get().strip()
        hasta = self.var_filtro_hasta.get().strip()

        resultado = []
        for r in self.registros:
            fecha_dia = r["fecha"][:10]
            if desde and fecha_dia < desde:
                continue
            if hasta and fecha_dia > hasta:
                continue
            if nombre_filtro:
                nom_at = str(r["atacante"]["nombre"]).lower()
                nom_df = str(r["defensor"]["nombre"]).lower()
                if rol_filtro == "Atacante" and nombre_filtro not in nom_at:
                    continue
                elif rol_filtro == "Defensor" and nombre_filtro not in nom_df:
                    continue
                elif rol_filtro == "Todos" and nombre_filtro not in nom_at and nombre_filtro not in nom_df:
                    continue
            resultado.append(r)
        return resultado

    def _roles_a_mostrar(self):
        """Que filas (Atacante/Defensor) debe insertar la tabla, segun el
        filtro de Rol seleccionado."""
        rol_filtro = self.var_filtro_rol.get()
        if rol_filtro == "Atacante":
            return ["atacante"]
        if rol_filtro == "Defensor":
            return ["defensor"]
        return ["atacante", "defensor"]

    def _refrescar_vista(self):
        self._repoblar_tabla()
        self._actualizar_grafica()
        self._actualizar_kpis()

    def _repoblar_tabla(self):
        for item in self.tabla.get_children():
            self.tabla.delete(item)
        self._mapa_filas = {}

        filtrados = self._registros_filtrados()
        filtrados = sorted(filtrados, key=lambda r: r["fecha"], reverse=True)
        
        roles_visibles = self._roles_a_mostrar()
        for i, registro in enumerate(filtrados):
            parent_iid = f"p{i}"
            self.tabla.insert("", "end", iid=parent_iid, text=registro["fecha"], open=True)
            self._mapa_filas[parent_iid] = (registro, None)

            for rol in ("atacante", "defensor"):
                if rol not in roles_visibles:
                    continue
                child_iid = f"{parent_iid}_{rol}"
                d = registro[rol]
                valores = [rol.capitalize()] + [d[c] for c in CAMPOS_POR_ROL]
                self.tabla.insert(parent_iid, "end", iid=child_iid, values=valores, tags=(rol,))
                self._mapa_filas[child_iid] = (registro, rol)

        self.var_titulo_tabla.set(f"Registros procesados ({len(filtrados)} de {len(self.registros)})")

        # Si la batalla seleccionada ya no esta en la vista filtrada, limpiar
        # la seleccion para no mostrar una grafica de un registro oculto.
        if self.registro_seleccionado not in filtrados:
            self.registro_seleccionado = None

    def _actualizar_kpis(self):
        filtrados = self._registros_filtrados()
        self.kpi_vars["batallas"].set(str(len(filtrados)))
        self.kpi_vars["poder_atacante"].set(
            f"{sum(self._a_numero(r['atacante']['poder_perdido']) for r in filtrados):,.0f}"
        )
        self.kpi_vars["poder_defensor"].set(
            f"{sum(self._a_numero(r['defensor']['poder_perdido']) for r in filtrados):,.0f}"
        )
        jugadores = set()
        for r in filtrados:
            jugadores.add(r["atacante"]["nombre"])
            jugadores.add(r["defensor"]["nombre"])
        self.kpi_vars["jugadores"].set(str(len(jugadores)))

    def _exportar_excel(self):
        if not OPENPYXL_DISPONIBLE:
            messagebox.showerror(
                "Falta una libreria",
                "Para exportar a Excel instala openpyxl:\n\npip install openpyxl",
            )
            return

        filtrados = self._registros_filtrados()
        if not filtrados:
            messagebox.showinfo("Nada para exportar", "No hay registros que coincidan con los filtros actuales.")
            return

        ruta_destino = filedialog.asksaveasfilename(
            title="Exportar batallas a Excel",
            defaultextension=".xlsx",
            filetypes=[("Libro de Excel", "*.xlsx")],
            initialfile="reportes_batalla.xlsx",
        )
        if not ruta_destino:
            return

        libro = Workbook()
        hoja = libro.active
        hoja.title = "Batallas"

        encabezados = ["Fecha", "Rol", "Nombre del jugador", "Poder perdido", "Escuadron",
                       "Perdidas", "Heridos", "Heridos leves", "Supervivientes"]
        hoja.append(encabezados)

        filtrados_ordenados = sorted(filtrados, key=lambda r: r["fecha"], reverse=True)
        for registro in filtrados_ordenados:
            for rol in ("atacante", "defensor"):
                d = registro[rol]
                hoja.append([
                    registro["fecha"], rol.capitalize(), d["nombre"], d["poder_perdido"],
                    d["escuadron"], d["perdidas"], d["heridos"], d["heridos_leves"], d["supervivientes"],
                ])

        for columna in hoja.columns:
            ancho = max(len(str(celda.value)) if celda.value is not None else 0 for celda in columna) + 2
            hoja.column_dimensions[columna[0].column_letter].width = ancho

        try:
            libro.save(ruta_destino)
        except OSError as e:
            messagebox.showerror("Error al guardar", f"No se pudo guardar el archivo:\n{e}")
            return

        messagebox.showinfo("Exportado", f"Se exportaron {len(filtrados_ordenados)} batallas a:\n{ruta_destino}")

    def _abrir_historial_jugador(self):
        """Ventana con el historial agregado de un jugador: cuantas veces
        aparece como atacante/defensor y el total de tropas (escuadron)
        usadas en cada rol, sumando todas sus batallas registradas."""
        nombres = sorted({r["atacante"]["nombre"] for r in self.registros} |
                          {r["defensor"]["nombre"] for r in self.registros})
        if not nombres:
            messagebox.showinfo("Sin datos", "Todavia no hay registros procesados.")
            return

        ventana = tk.Toplevel(self)
        ventana.title("Historial de jugador")
        ventana.configure(bg=COLOR_TARJETA)
        ventana.geometry("480x420")
        ventana.transient(self)
        ventana.grab_set()

        contenedor = tk.Frame(ventana, bg=COLOR_TARJETA, padx=18, pady=18)
        contenedor.pack(fill="both", expand=True)

        tk.Label(contenedor, text="Selecciona un jugador:", bg=COLOR_TARJETA, fg=COLOR_TEXTO_TENUE,
                 font=("Helvetica", 9)).pack(anchor="w")
        var_nombre = tk.StringVar(value=nombres[0])
        combo = ttk.Combobox(contenedor, textvariable=var_nombre, state="readonly", values=nombres, width=40)
        combo.pack(anchor="w", pady=(2, 14))

        frame_resultado = tk.Frame(contenedor, bg=COLOR_TARJETA)
        frame_resultado.pack(fill="both", expand=True)

        etiquetas_resultado = {}

        def construir_filas():
            for widget in frame_resultado.winfo_children():
                widget.destroy()
            campos_resumen = [
                ("batallas_atacante", "Veces como Atacante"),
                ("batallas_defensor", "Veces como Defensor"),
                ("tropas_ataque", "Total de tropas usadas en ataques (Escuadron)"),
                ("tropas_defensa", "Total de tropas usadas en defensas (Escuadron)"),
                ("poder_perdido_atacante", "Poder perdido total como Atacante"),
                ("poder_perdido_defensor", "Poder perdido total como Defensor"),
            ]
            for clave, etiqueta in campos_resumen:
                fila = tk.Frame(frame_resultado, bg=COLOR_TARJETA)
                fila.pack(fill="x", pady=4)
                tk.Label(fila, text=etiqueta, bg=COLOR_TARJETA, fg=COLOR_TEXTO_TENUE,
                         font=("Helvetica", 9)).pack(anchor="w")
                var = tk.StringVar(value="0")
                tk.Label(fila, textvariable=var, bg=COLOR_TARJETA, fg=COLOR_TEXTO,
                         font=("Helvetica", 13, "bold")).pack(anchor="w")
                etiquetas_resultado[clave] = var

        def actualizar(event=None):
            nombre = var_nombre.get()
            n_at = n_df = 0
            tropas_at = tropas_df = 0.0
            poder_at = poder_df = 0.0
            for r in self.registros:
                if r["atacante"]["nombre"] == nombre:
                    n_at += 1
                    tropas_at += self._a_numero(r["atacante"]["escuadron"])
                    poder_at += self._a_numero(r["atacante"]["poder_perdido"])
                if r["defensor"]["nombre"] == nombre:
                    n_df += 1
                    tropas_df += self._a_numero(r["defensor"]["escuadron"])
                    poder_df += self._a_numero(r["defensor"]["poder_perdido"])
            etiquetas_resultado["batallas_atacante"].set(str(n_at))
            etiquetas_resultado["batallas_defensor"].set(str(n_df))
            etiquetas_resultado["tropas_ataque"].set(f"{tropas_at:,.0f}")
            etiquetas_resultado["tropas_defensa"].set(f"{tropas_df:,.0f}")
            etiquetas_resultado["poder_perdido_atacante"].set(f"{poder_at:,.0f}")
            etiquetas_resultado["poder_perdido_defensor"].set(f"{poder_df:,.0f}")

        construir_filas()
        actualizar()
        combo.bind("<<ComboboxSelected>>", actualizar)

        tk.Button(contenedor, text="Cerrar", command=ventana.destroy,
                  bg=COLOR_BORDE, fg=COLOR_TEXTO, relief="flat", padx=12, pady=6).pack(anchor="e", pady=(14, 0))

    # ------------------------------------------------------------------
    # Interaccion con la tabla / cuadros de informacion
    # ------------------------------------------------------------------
    def _actualizar_panel_info(self, registro):
        self.vars_info["fecha"].set(registro["fecha"])
        for rol in ("atacante", "defensor"):
            d = registro[rol]
            for campo in config.ORDEN_CAMPOS:
                clave = f"{rol}_{campo}"
                if clave in self.vars_info:
                    self.vars_info[clave].set(d.get(campo, "—"))

    def _on_seleccionar_fila(self, event):
        seleccion = self.tabla.selection()
        if not seleccion:
            return
        info = self._mapa_filas.get(seleccion[0])
        if info is None:
            return
        registro, _rol = info
        self.registro_seleccionado = registro
        self._actualizar_panel_info(registro)
        self._actualizar_grafica()

    def _on_doble_clic_celda(self, event):
        """Permite editar manualmente una celda (util para corregir el nombre
        del jugador si el OCR se equivoco, dado que usa una fuente muy
        estilizada del juego). Solo aplica a las filas de Atacante/Defensor,
        no a la fila de fecha ni a la columna Rol."""
        item_id = self.tabla.identify_row(event.y)
        columna_id = self.tabla.identify_column(event.x)
        if not item_id or not columna_id or columna_id == "#0":
            return

        info = self._mapa_filas.get(item_id)
        if info is None or info[1] is None:
            return  # fila de fecha (parent): no editable
        registro, rol = info

        col_index = int(columna_id.replace("#", "")) - 1
        if col_index <= 0 or col_index >= len(COLUMNAS_HIJOS):
            return  # columna 0 = "Rol", no editable
        campo = COLUMNAS_HIJOS[col_index]

        valores = list(self.tabla.item(item_id, "values"))
        valor_actual = valores[col_index]

        x, y, ancho, alto = self.tabla.bbox(item_id, columna_id)
        entry_edicion = tk.Entry(self.tabla, bg=COLOR_TARJETA, fg=COLOR_TEXTO, insertbackground=COLOR_TEXTO)
        entry_edicion.insert(0, valor_actual)
        entry_edicion.select_range(0, "end")
        entry_edicion.focus()
        entry_edicion.place(x=x, y=y, width=ancho, height=alto)

        def guardar_edicion(event=None):
            nuevo_valor = entry_edicion.get()
            valores[col_index] = nuevo_valor
            self.tabla.item(item_id, values=valores)
            entry_edicion.destroy()
            registro[rol][campo] = nuevo_valor
            self._guardar_registros()
            if registro is self.registro_seleccionado:
                self._actualizar_panel_info(registro)
            self._actualizar_grafica()
            self._actualizar_kpis()

        entry_edicion.bind("<Return>", guardar_edicion)
        entry_edicion.bind("<FocusOut>", guardar_edicion)

    # ------------------------------------------------------------------
    # Grafica
    # ------------------------------------------------------------------
    def _actualizar_grafica(self):
        if self.registros and self.registro_seleccionado is None:
            self._dibujar_grafica_vacia("Selecciona una batalla de la tabla\npara ver su grafica")
            self.canvas_grafica.draw()
            return
        if not self.registros:
            self._dibujar_grafica_vacia()
            self.canvas_grafica.draw()
            return

        registro = self.registro_seleccionado
        etiqueta_a_campo = dict(METRICAS_GRAFICABLES)
        campo_a_etiqueta = {v: k for k, v in etiqueta_a_campo.items()}
        etiqueta_actual = self.metrica_seleccionada.get()
        campo = campo_a_etiqueta.get(etiqueta_actual, "poder_perdido")

        self.ax.clear()
        self._estilizar_ejes()

        if campo in ("poder_perdido", "escuadron"):
            self._dibujar_barras_una_batalla(registro, campo, etiqueta_actual)
        else:
            self._dibujar_linea_una_batalla(registro, campo, etiqueta_actual)

        self.figura.tight_layout()
        self.canvas_grafica.draw()

    def _fechas_cortas(self, registros):
        return [r["fecha"][5:16] for r in registros]

    def _dibujar_barras_una_batalla(self, registro, campo, etiqueta):
        """Grafica de barras (atacante vs defensor) para poder perdido o
        escuadron, de la batalla seleccionada unicamente."""
        valor_at = self._a_numero(registro["atacante"][campo])
        valor_df = self._a_numero(registro["defensor"][campo])
        ancho = 0.35

        barras = self.ax.bar(
            [0, 1], [valor_at, valor_df], width=ancho,
            color=[COLOR_ACENTO_ATACANTE, COLOR_ACENTO_DEFENSOR],
        )
        for barra, valor in zip(barras, [valor_at, valor_df]):
            self.ax.annotate(
                f"{valor:,.0f}",
                (barra.get_x() + barra.get_width() / 2, valor),
                textcoords="offset points", xytext=(0, 6),
                ha="center", va="bottom", fontsize=9, color=COLOR_TEXTO, fontweight="bold",
            )

        self.ax.set_title(f"{etiqueta} — {registro['fecha']}")
        self.ax.set_xticks([0, 1])
        self.ax.set_xticklabels(["Atacante", "Defensor"], fontsize=9)
        self.ax.set_xlim(-0.7, 1.7)
        maximo = max(valor_at, valor_df, 1)
        self.ax.set_ylim(0, maximo * 1.25)
        self.ax.grid(axis="y", alpha=0.15, color=COLOR_TEXTO_TENUE)

    def _dibujar_linea_una_batalla(self, registro, campo, etiqueta):
        """Grafica de linea para perdidas/heridos/heridos leves/supervivientes
        de la batalla seleccionada: cada jugador va de su Escuadron (tamano
        de tropas antes de la batalla) al valor de la metrica elegida.
        Usa escala logaritmica (symlog) en el eje Y para que el movimiento
        se vea claro incluso cuando el escuadron es mucho mas grande que la
        metrica (p. ej. de 800,000 a 20)."""
        esc_at = self._a_numero(registro["atacante"]["escuadron"])
        met_at = self._a_numero(registro["atacante"][campo])
        esc_df = self._a_numero(registro["defensor"]["escuadron"])
        met_df = self._a_numero(registro["defensor"][campo])

        self.ax.plot([0, 1], [esc_at, met_at], marker="o", markersize=8, color=COLOR_ACENTO_ATACANTE,
                     linewidth=2.5, label="Atacante")
        self.ax.plot([0, 1], [esc_df, met_df], marker="o", markersize=8, color=COLOR_ACENTO_DEFENSOR,
                     linewidth=2.5, label="Defensor")

        for x, y, color in ((0, esc_at, COLOR_ACENTO_ATACANTE), (1, met_at, COLOR_ACENTO_ATACANTE)):
            self.ax.annotate(f"{y:,.0f}", (x, y), textcoords="offset points", xytext=(10, 8),
                              ha="left", fontsize=9, color=color, fontweight="bold")
        for x, y, color in ((0, esc_df, COLOR_ACENTO_DEFENSOR), (1, met_df, COLOR_ACENTO_DEFENSOR)):
            self.ax.annotate(f"{y:,.0f}", (x, y), textcoords="offset points", xytext=(10, -14),
                              ha="left", fontsize=9, color=color, fontweight="bold")

        self.ax.set_yscale("symlog", linthresh=10)
        self.ax.set_title(f"Escuadron → {etiqueta} — {registro['fecha']}")
        self.ax.set_xticks([0, 1])
        self.ax.set_xticklabels(["Escuadron", etiqueta], fontsize=10)
        self.ax.set_xlim(-0.4, 1.6)
        self.ax.legend(facecolor=COLOR_TARJETA, edgecolor=COLOR_BORDE, labelcolor=COLOR_TEXTO, fontsize=8)
        self.ax.grid(axis="y", alpha=0.15, color=COLOR_TEXTO_TENUE)

    @staticmethod
    def _a_numero(texto):
        """Convierte '-1.060' o '1.130' (formato es-MX, punto de miles) a float."""
        try:
            limpio = str(texto).replace(".", "").replace(",", ".")
            return abs(float(limpio))
        except (ValueError, TypeError):
            return 0.0


if __name__ == "__main__":
    app = AppReportesBatalla()
    app.mainloop()
