"""La voz en la ventana (T03): conecta el `Oido` con el panel del pedido.

- El micrófono está abierto solo mientras la activación está escuchando.
- Hablar cuenta como uso para el minuto.
- Cuando la persona termina de hablar, muestra "Entendí: …" y manda el pedido.
- Si no hay micrófono, no hay modelo o no se entendió, lo dice y deja escribir.
"""

from __future__ import annotations

import logging
from typing import Callable

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QLabel

from gauchada import textos
from gauchada.activacion import Activacion, Estado
from gauchada.voz import EstadoVoz, Evento, Oido

log = logging.getLogger(__name__)


class VozDelPanel(QObject):
    _evento = Signal(object, str)  # lleva los avisos del hilo del oído a la ventana
    _cargado = Signal()

    def __init__(
        self,
        panel,
        activacion: Activacion,
        mandar_pedido: Callable[[str], None],
        oido: Oido | None = None,
        reubicar: Callable[[], None] = lambda: None,
    ) -> None:
        super().__init__()
        self.panel = panel
        self.activacion = activacion
        self.mandar_pedido = mandar_pedido
        self.reubicar = reubicar  # el panel cambia de alto: que siga pegado abajo
        self._evento.connect(self._atender, Qt.QueuedConnection)
        self._cargado.connect(self.sincronizar, Qt.QueuedConnection)
        self.oido = oido or Oido(lambda evento, texto: self._evento.emit(evento, texto))
        # Un renglón arriba del mensaje: "Entendí: …" o el aviso de la voz.
        self.aviso = QLabel("")
        self.aviso.setWordWrap(True)
        self.aviso.setTextInteractionFlags(Qt.NoTextInteraction)
        self.aviso.setStyleSheet("font-weight: bold;")
        self.aviso.hide()
        panel.mensaje.parentWidget().layout().insertWidget(0, self.aviso)
        self._sin_microfono = False

    def cargar(self) -> None:
        """Carga el modelo en otro hilo; al terminar, abre el micrófono si corresponde."""
        self.oido.cargar(al_terminar=self._cargado.emit)

    # --- lo que llama la ventana ---

    def empezo_activacion(self) -> None:
        """Se tocó el botón: se borra lo de antes y se dice cómo pedir."""
        self._sin_microfono = False
        self._mostrar_aviso("")
        self.sincronizar()

    def pedido_escrito(self) -> None:
        """El pedido se escribió en la caja: no hay "Entendí"."""
        self._mostrar_aviso("")

    def sincronizar(self) -> None:
        """Micrófono abierto solo si la activación está escuchando."""
        if self.activacion.estado is not Estado.ESCUCHANDO:
            self.oido.cerrar()
            return
        if self.oido.abierto:
            return
        estado = self.oido.estado
        if estado is EstadoVoz.LISTA:
            if self._sin_microfono:
                return  # ya se dijo que no hay micrófono en esta activación
            if self.oido.abrir() and self.panel.mensaje.text() == textos.BIENVENIDA:
                self.panel.mostrar_mensaje(textos.BIENVENIDA_CON_VOZ)
                self.reubicar()
        elif estado is EstadoVoz.CARGANDO:
            self._mostrar_aviso(textos.VOZ_CARGANDO)
        elif estado is EstadoVoz.SIN_MODELO:
            self._mostrar_aviso(textos.VOZ_SIN_MODELO)
        else:
            self._mostrar_aviso(textos.VOZ_FALLA)
        if estado is not EstadoVoz.CARGANDO and self.aviso.text() == textos.VOZ_CARGANDO:
            self._mostrar_aviso("")

    def cerrar(self) -> None:
        self.oido.cerrar()

    # --- lo que avisa el oído ---

    def _atender(self, evento: Evento, texto: str) -> None:
        if self.activacion.estado is not Estado.ESCUCHANDO:
            return  # llegó tarde: ya se apagó o está trabajando
        if evento is Evento.HABLANDO:
            self.activacion.usar()
        elif evento is Evento.ENTENDI:
            log.info("Pedido por voz")
            self._mostrar_aviso(textos.ENTENDI.format(texto=texto))
            self.mandar_pedido(texto)
        elif evento is Evento.NO_ENTENDI:
            self.activacion.usar()
            self._mostrar_aviso("")
            self.panel.mostrar_mensaje(textos.NO_TE_ENTENDI)
            self.reubicar()
            self.sincronizar()  # se sigue escuchando
        elif evento is Evento.SIN_MICROFONO:
            self._sin_microfono = True
            self._mostrar_aviso(textos.SIN_MICROFONO)

    def _mostrar_aviso(self, texto: str) -> None:
        self.aviso.setText(texto)
        self.aviso.setVisible(bool(texto))
        self.panel.adjustSize()
        self.reubicar()
