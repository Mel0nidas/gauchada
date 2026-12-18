"""El hilo de la conversación dentro de una activación (T08: si duda, pregunta).

Sin ventanas. Cuando el modelo contesta con `pregunta "..."`, lo que diga o escriba la
persona después no es un pedido nuevo: es la respuesta a esa pregunta, y vuelve al
modelo junto con el pedido original y las preguntas y respuestas anteriores.

- El hilo vive solo dentro de una activación: al apagarse se olvida.
- Una respuesta del modelo sin pregunta cierra el hilo: lo siguiente es un pedido nuevo.
- Como mucho `MAX_PREGUNTAS` preguntas seguidas; si quiere hacer otra, se corta el hilo
  y se le pide a la persona que lo diga de otra forma.

Pensado para sumarle después los pasos de "acompañar paso a paso" (T07): el hilo es
una lista de turnos y `armar` arma el texto para el modelo.
"""

from __future__ import annotations

from dataclasses import dataclass, field

MAX_PREGUNTAS = 3

ENCABEZADO = "Conversación de esta activación (la persona está contestando tu pregunta):"
PEDIDO_ORIGINAL = "Pedido original de la persona: {texto}"
PREGUNTASTE = "Le preguntaste: {texto}"
CONTESTO = "Te contestó: {texto}"
CIERRE = (
    "Con su respuesta, seguí con el pedido original. Si todavía no queda claro, "
    "podés hacer otra pregunta corta."
)
ULTIMA = "Ya preguntaste {n} veces: no vuelvas a preguntar. Hacé lo que puedas o decile con un mensaje que no entendiste."


@dataclass
class Conversacion:
    pedido: str | None = None  # el pedido original del hilo; None = no hay hilo
    turnos: list[tuple[str, str]] = field(default_factory=list)  # (pregunta, respuesta)
    pregunta_pendiente: str | None = None

    @property
    def esperando_respuesta(self) -> bool:
        """Si lo próximo que diga la persona es la respuesta a una pregunta."""
        return self.pregunta_pendiente is not None

    def armar(self, texto: str) -> str:
        """Lo que se le manda al modelo por lo que dijo o escribió la persona.

        Si hay una pregunta pendiente, `texto` es la respuesta y se arma el hilo entero.
        Si no, `texto` es un pedido nuevo y empieza un hilo nuevo.
        """
        texto = " ".join(texto.split())
        if self.pregunta_pendiente is None:
            self.pedido = texto
            self.turnos = []
            return texto
        self.turnos.append((self.pregunta_pendiente, texto))
        self.pregunta_pendiente = None
        lineas = [ENCABEZADO, PEDIDO_ORIGINAL.format(texto=self.pedido)]
        for pregunta, respuesta in self.turnos:
            lineas.append(PREGUNTASTE.format(texto=pregunta))
            lineas.append(CONTESTO.format(texto=respuesta))
        lineas.append(CIERRE if len(self.turnos) < MAX_PREGUNTAS else ULTIMA.format(n=len(self.turnos)))
        return "\n".join(lineas)

    def llego(self, pregunta: str | None) -> bool:
        """Llegó la respuesta del modelo. Devuelve False si la pregunta se cortó por el tope.

        Con pregunta, se espera la respuesta de la persona. Sin pregunta, el hilo se cierra.
        """
        if not pregunta:
            self.olvidar()
            return True
        if self.pedido is None or len(self.turnos) >= MAX_PREGUNTAS:
            self.olvidar()
            return False
        self.pregunta_pendiente = pregunta
        return True

    def olvidar(self) -> None:
        """Se apagó la activación, falló el pedido o terminó: lo siguiente es un pedido nuevo."""
        self.pedido = None
        self.turnos = []
        self.pregunta_pendiente = None
