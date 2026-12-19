"""Panel del familiar: estado de Claude Code, notas, nombre y teléfono, y cerrar Gauchada.

Es para el familiar, no para la persona asistida: puede verse técnico.
Se abre de dos maneras, ninguna por accidente:
- Clic derecho mantenido 3 segundos sobre el botón de llamada.
- `python -m gauchada --familiar` (abre solo el panel, sin el botón de llamada).
"""

from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QApplication,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from gauchada import configuracion, estado_claude
from gauchada.historial import Historial
from gauchada.panel_historial import SeccionHistorial
from gauchada.configuracion import (
    LARGO_MAXIMO_NOMBRE,
    LARGO_MAXIMO_NOTAS,
    LARGO_MAXIMO_TELEFONO,
    Configuracion,
)
from gauchada.estado_claude import Estado, ResultadoEstado

log = logging.getLogger(__name__)

DURACION_GESTO_MS = 3000

EJEMPLO_NOTAS = (
    "Ejemplos:\n"
    "- Los clientes se llaman por WhatsApp, no por teléfono.\n"
    "- El correo lo lee en Gmail, desde Chrome.\n"
    "- Ve poco: preferí marcas grandes."
)

EJEMPLO_SITIOS_DE_PLATA = "Ejemplos:\nbancodelsol.com\nBanco del Sol"  # T16


class GestoDelFamiliar(QObject):
    """Avisa cuando se mantiene apretado el botón derecho sobre un widget un rato largo.

    Soltar antes de tiempo o sacar el mouse del widget cancela el gesto.
    """

    cumplido = Signal()

    def __init__(self, widget: QWidget, duracion_ms: int = DURACION_GESTO_MS) -> None:
        super().__init__(widget)
        self._temporizador = QTimer(self)
        self._temporizador.setSingleShot(True)
        self._temporizador.setInterval(duracion_ms)
        self._temporizador.timeout.connect(self.cumplido.emit)
        widget.installEventFilter(self)

    @property
    def en_curso(self) -> bool:
        return self._temporizador.isActive()

    def eventFilter(self, _objeto, evento) -> bool:  # noqa: N802 (nombre de Qt)
        tipo = evento.type()
        if tipo == QEvent.MouseButtonPress and evento.button() == Qt.RightButton:
            self._temporizador.start()
            return True
        if tipo == QEvent.MouseButtonRelease and evento.button() == Qt.RightButton:
            self._temporizador.stop()
            return True
        if tipo in (QEvent.Leave, QEvent.Hide):
            self._temporizador.stop()
        if tipo == QEvent.ContextMenu:
            return True  # que el clic derecho no haga nada más
        return False


Comprobar = Callable[[], ResultadoEstado]
Probar = Callable[[], bool]


class _Avisador(QObject):
    estado = Signal(object)
    prueba = Signal(bool)


class PanelDelFamiliar(QWidget):
    def __init__(
        self,
        ruta: Path | None = None,
        comprobar: Comprobar = estado_claude.comprobar,
        probar: Probar = estado_claude.probar,
        cerrar_gauchada: Callable[[], None] | None = None,
        carpeta_historial: Path | None = None,
    ) -> None:
        super().__init__(None, Qt.Window)
        self.setWindowTitle("Gauchada · Panel del familiar")
        self.setMinimumWidth(620)
        self._ruta = ruta
        self._comprobar = comprobar
        self._probar = probar
        self._cerrar_gauchada = cerrar_gauchada or QApplication.quit
        self._avisador = _Avisador()
        self._avisador.estado.connect(self._mostrar_estado)
        self._avisador.prueba.connect(self._mostrar_prueba)

        # Claude Code
        self.texto_estado = QLabel("Comprobando…")
        self.texto_estado.setWordWrap(True)
        self.texto_estado.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.boton_comprobar = QPushButton("Volver a comprobar")
        self.boton_comprobar.clicked.connect(self.comprobar_estado)
        self.boton_probar = QPushButton("Probar")
        self.boton_probar.setToolTip("Hace un pedido mínimo a Claude. Gasta un poquito del cupo.")
        self.boton_probar.clicked.connect(self.probar_claude)
        self.boton_probar.hide()
        fila_estado = QHBoxLayout()
        fila_estado.addWidget(self.boton_comprobar)
        fila_estado.addWidget(self.boton_probar)
        fila_estado.addStretch(1)
        caja_estado = QGroupBox("Claude Code")
        capa_estado = QVBoxLayout(caja_estado)
        capa_estado.addWidget(self.texto_estado)
        capa_estado.addLayout(fila_estado)

        # Notas
        self.notas = QPlainTextEdit()
        self.notas.setPlaceholderText(EJEMPLO_NOTAS)
        self.notas.setMinimumHeight(160)
        self.notas.textChanged.connect(self._contar)
        self.contador = QLabel()
        explicacion = QLabel(
            "Cómo hace las cosas esta persona. El asistente las tiene en cuenta en cada pedido, "
            "pero no pueden cambiar sus reglas de seguridad (contraseñas, pagos, engaños)."
        )
        explicacion.setWordWrap(True)
        caja_notas = QGroupBox("Notas")
        capa_notas = QVBoxLayout(caja_notas)
        capa_notas.addWidget(explicacion)
        capa_notas.addWidget(self.notas)
        capa_notas.addWidget(self.contador, 0, Qt.AlignRight)

        # Familiar
        self.nombre = QLineEdit()
        self.nombre.setMaxLength(LARGO_MAXIMO_NOMBRE)
        self.telefono = QLineEdit()
        self.telefono.setMaxLength(LARGO_MAXIMO_TELEFONO)
        caja_familiar = QGroupBox("Familiar a quien llamar")
        capa_familiar = QFormLayout(caja_familiar)
        capa_familiar.addRow("Nombre:", self.nombre)
        capa_familiar.addRow("Teléfono:", self.telefono)

        # Aspecto: el modo para personas mayores es una opción.
        self.modo_mayores = QCheckBox("Modo para personas mayores: letra y botones grandes")
        nota_aspecto = QLabel("Se aplica al volver a abrir Gauchada.")
        nota_aspecto.setStyleSheet("color: #666;")
        caja_aspecto = QGroupBox("Aspecto")
        capa_aspecto = QVBoxLayout(caja_aspecto)
        capa_aspecto.addWidget(self.modo_mayores)
        # Con más de una pantalla: en cuál trabaja el asistente.
        from PySide6.QtWidgets import QComboBox

        from gauchada import pantalla, textos

        self.pantalla = QComboBox()
        self._pantallas = pantalla.listar()
        for i, p in enumerate(self._pantallas, 1):
            texto = f"{textos.INICIADOR_PANTALLA.format(numero=i)}  ·  {p.ancho} × {p.alto}"
            self.pantalla.addItem(texto + (f"  ·  {textos.INICIADOR_PRINCIPAL}" if p.principal else ""), p.nombre)
        self.pantalla.setVisible(len(self._pantallas) > 1)
        capa_aspecto.addWidget(self.pantalla)
        capa_aspecto.addWidget(nota_aspecto)

        # Qué puede hacer: marcar, abrir y buscar siempre; clic y escritura, solo si se prende.
        self.puede_actuar = QCheckBox("Dejar que haga clic y escriba por mí")
        nota_actuar = QLabel(
            "Apagado: marca dónde tocar, abre programas y busca. Prendido: además toca botones y "
            "escribe. Antes de enviar, llamar, borrar o pagar pregunta siempre, y nunca toca contraseñas ni bancos."
        )
        nota_actuar.setWordWrap(True)
        nota_actuar.setStyleSheet("color: #666;")
        caja_actuar = QGroupBox("Qué puede hacer")
        capa_actuar = QVBoxLayout(caja_actuar)
        capa_actuar.addWidget(self.puede_actuar)
        capa_actuar.addWidget(nota_actuar)

        # Botones de abajo
        self.aviso_guardado = QLabel()
        self.boton_guardar = QPushButton("Guardar")
        self.boton_guardar.setDefault(True)
        self.boton_guardar.clicked.connect(self.guardar)
        self.boton_cerrar_gauchada = QPushButton("Cerrar Gauchada")
        self.boton_cerrar_gauchada.setToolTip("Termina el programa. El botón de llamada desaparece.")
        self.boton_cerrar_gauchada.clicked.connect(self._preguntar_cerrar_gauchada)
        fila_abajo = QHBoxLayout()
        fila_abajo.addWidget(self.boton_cerrar_gauchada)
        fila_abajo.addStretch(1)
        fila_abajo.addWidget(self.aviso_guardado)
        fila_abajo.addWidget(self.boton_guardar)

        ajustes = QWidget()
        capa_ajustes = QVBoxLayout(ajustes)
        capa_ajustes.addWidget(caja_estado)
        capa_ajustes.addWidget(caja_aspecto)
        capa_ajustes.addWidget(caja_actuar)
        capa_ajustes.addWidget(caja_notas, 1)
        capa_ajustes.addWidget(caja_familiar)
        capa_ajustes.addWidget(self._caja_sitios_de_plata())  # T16

        # T21: historial en su propia pestaña
        self.seccion_historial = SeccionHistorial(Historial(carpeta_historial))
        self.pestanas = QTabWidget()
        self.pestanas.addTab(ajustes, "Ajustes")
        self.pestanas.addTab(self.seccion_historial, "Historial")
        self.pestanas.currentChanged.connect(self._cambio_de_pestana)

        capa = QVBoxLayout(self)
        capa.addWidget(self.pestanas, 1)
        capa.addLayout(fila_abajo)

        self.cargar()

    # Configuración

    def cargar(self) -> None:
        datos = configuracion.cargar(self._ruta)
        self.notas.setPlainText(datos.notas)
        self.nombre.setText(datos.nombre_familiar)
        self.telefono.setText(datos.telefono_familiar)
        self.sitios_de_plata.setPlainText(datos.sitios_de_plata)  # T16
        self.modo_mayores.setChecked(datos.modo_mayores)
        self.puede_actuar.setChecked(datos.puede_actuar)
        self._pantalla_guardada = datos.pantalla
        self.pantalla.setCurrentIndex(max(0, self.pantalla.findData(datos.pantalla)))
        self.aviso_guardado.clear()
        self._contar()

    def _contar(self) -> None:
        largo = len(self.notas.toPlainText().strip())
        self.contador.setText(f"{largo} / {LARGO_MAXIMO_NOTAS} caracteres")
        self.contador.setStyleSheet("color: #b00020;" if largo > LARGO_MAXIMO_NOTAS else "")
        self.aviso_guardado.clear()

    def _pantalla_elegida(self) -> str:
        """La del desplegable; si no se tocó (o hay una sola pantalla), la que ya estaba guardada."""
        guardada = getattr(self, "_pantalla_guardada", "")
        if len(self._pantallas) <= 1:
            return guardada
        elegida = self.pantalla.currentData() or ""
        principal = next((p.nombre for p in self._pantallas if p.principal), "")
        return guardada if (not guardada and elegida == principal) else elegida

    def guardar(self) -> Configuracion:
        pedida = Configuracion(
            notas=self.notas.toPlainText(),
            nombre_familiar=self.nombre.text(),
            telefono_familiar=self.telefono.text(),
            aviso_historial_visto=configuracion.aviso_historial_visto(self._ruta),
            sitios_de_plata=self.sitios_de_plata.toPlainText(),  # T16
            modo_mayores=self.modo_mayores.isChecked(),
            puede_actuar=self.puede_actuar.isChecked(),
            pantalla=self._pantalla_elegida(),
        )
        recortadas = len(pedida.notas.strip()) > LARGO_MAXIMO_NOTAS
        try:
            guardada = configuracion.guardar(pedida, self._ruta)
        except OSError as e:
            log.exception("No se pudo guardar la configuración")
            self.aviso_guardado.setText(f"No se pudo guardar: {e}")
            return pedida
        self.notas.setPlainText(guardada.notas)
        self.nombre.setText(guardada.nombre_familiar)
        self.telefono.setText(guardada.telefono_familiar)
        self.sitios_de_plata.setPlainText(guardada.sitios_de_plata)  # T16
        self.aviso_guardado.setText(
            f"Guardado. Las notas se cortaron en {LARGO_MAXIMO_NOTAS} caracteres." if recortadas else "Guardado."
        )
        return guardada

    def _caja_sitios_de_plata(self) -> QGroupBox:
        """T16: bancos, billeteras y pagos que se suman a la lista que trae el asistente."""
        self.sitios_de_plata = QPlainTextEdit()
        self.sitios_de_plata.setPlaceholderText(EJEMPLO_SITIOS_DE_PLATA)
        self.sitios_de_plata.setMaximumHeight(90)
        explicacion = QLabel(
            "En las pantallas de banco, billetera, pago o compra el asistente no toca nada: solo explica y marca. "
            "Ya reconoce los bancos y billeteras más comunes. Si esta persona usa otro, agregalo acá: "
            "uno por renglón, la dirección o el nombre como aparece en el título de la ventana."
        )
        explicacion.setWordWrap(True)
        caja = QGroupBox("Bancos, billeteras y pagos")
        capa = QVBoxLayout(caja)
        capa.addWidget(explicacion)
        capa.addWidget(self.sitios_de_plata)
        return caja

    # Claude Code

    def comprobar_estado(self) -> None:
        self.texto_estado.setText("Comprobando…")
        self.boton_comprobar.setEnabled(False)
        self.boton_probar.setEnabled(False)

        def trabajar() -> None:
            try:
                resultado = self._comprobar()
            except Exception:
                log.exception("Falló la comprobación de Claude Code")
                resultado = ResultadoEstado(Estado.NO_SE_SABE)
            self._avisador.estado.emit(resultado)

        threading.Thread(target=trabajar, name="gauchada-estado", daemon=True).start()

    def _mostrar_estado(self, resultado: ResultadoEstado) -> None:
        texto = estado_claude.TEXTOS[resultado.estado]
        if resultado.version:
            texto += f"\nVersión: {resultado.version}"
        self.texto_estado.setText(texto)
        self.boton_comprobar.setEnabled(True)
        self.boton_probar.setEnabled(True)
        self.boton_probar.setVisible(resultado.estado is Estado.NO_SE_SABE)

    def probar_claude(self) -> None:
        self.texto_estado.setText("Probando con un pedido mínimo…")
        self.boton_comprobar.setEnabled(False)
        self.boton_probar.setEnabled(False)

        def trabajar() -> None:
            try:
                anduvo = self._probar()
            except Exception:
                log.exception("Falló la prueba de Claude Code")
                anduvo = False
            self._avisador.prueba.emit(anduvo)

        threading.Thread(target=trabajar, name="gauchada-prueba", daemon=True).start()

    def _mostrar_prueba(self, anduvo: bool) -> None:
        if anduvo:
            self.texto_estado.setText("Probé con un pedido mínimo y Claude contestó: está todo listo.")
        else:
            self.texto_estado.setText(
                "Probé con un pedido mínimo y Claude no contestó.\n"
                "Qué hacer: revisar que haya internet, abrir una terminal y escribir «claude» "
                "para ver si pide iniciar sesión o si avisa que se terminó el cupo."
            )
        self.boton_comprobar.setEnabled(True)
        self.boton_probar.setEnabled(True)

    # Abrir y cerrar

    def _cambio_de_pestana(self, _indice: int) -> None:
        if self.pestanas.currentWidget() is self.seccion_historial:
            self.seccion_historial.actualizar()

    def abrir(self) -> None:
        self.cargar()
        self.seccion_historial.actualizar()
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
        self.raise_()
        self.activateWindow()
        self.comprobar_estado()

    def _preguntar_cerrar_gauchada(self) -> None:
        respuesta = QMessageBox.question(
            self,
            "Cerrar Gauchada",
            "¿Cerrar Gauchada? El botón de llamada va a desaparecer hasta que se vuelva a abrir el programa.",
        )
        if respuesta == QMessageBox.Yes:
            log.info("El familiar cerró Gauchada desde el panel")
            self._cerrar_gauchada()


class ConexionDelPanel:
    """Engancha el gesto al botón de llamada y abre el panel. Hay que guardar la referencia."""

    def __init__(self, boton: QWidget, panel: PanelDelFamiliar | None = None) -> None:
        self.panel = panel or PanelDelFamiliar()
        # En el modo para personas mayores las opciones quedan escondidas detrás de un gesto largo;
        # en el estándar, un clic derecho sobre la píldora las abre.
        from gauchada import estilo

        self.gesto = GestoDelFamiliar(boton, DURACION_GESTO_MS if estilo.modo_mayores() else 0)
        self.gesto.cumplido.connect(self.abrir)

    def abrir(self) -> None:
        log.info("Se abrió el panel del familiar")
        self.panel.abrir()


def conectar_al_boton(boton: QWidget) -> ConexionDelPanel:
    return ConexionDelPanel(boton)


def main() -> None:
    """`python -m gauchada --familiar`: solo el panel, sin el botón de llamada."""
    from gauchada.ventana import _preparar_registro

    _preparar_registro()
    app = QApplication(sys.argv)
    panel = PanelDelFamiliar()
    panel.abrir()
    log.info("Panel del familiar abierto desde la línea de comandos")
    sys.exit(app.exec())
