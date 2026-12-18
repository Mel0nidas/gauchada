"""Gauchada: asistente de pantalla para personas a las que les cuesta la computadora."""
import sys

if "--familiar" in sys.argv[1:]:
    from gauchada.panel_familiar import main
else:
    from gauchada.ventana import main


def _opciones_de_inicio(argumentos: list[str]) -> int | None:
    """`--instalar-inicio` / `--quitar-inicio`: arranque con Windows (T02).

    Devuelve el código de salida si atendió una opción, o None para arrancar normal.
    """
    from gauchada import inicio

    if "--instalar-inicio" in argumentos:
        ruta = inicio.instalar()
        print(f"Listo: Gauchada va a arrancar con Windows ({ruta}).")
        return 0
    if "--quitar-inicio" in argumentos:
        if inicio.quitar():
            print("Listo: Gauchada ya no arranca con Windows.")
        else:
            print("Gauchada no estaba puesta para arrancar con Windows.")
        return 0
    return None


if __name__ == "__main__":
    if "--bajar-voz" in sys.argv[1:]:  # T03: baja una vez el modelo de voz a texto
        from gauchada.voz import bajar_desde_consola

        sys.exit(bajar_desde_consola())
    codigo = _opciones_de_inicio(sys.argv[1:])
    if codigo is not None:
        sys.exit(codigo)
    main()
