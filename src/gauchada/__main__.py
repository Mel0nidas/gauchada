import sys

if "--familiar" in sys.argv[1:]:
    from gauchada.panel_familiar import main
else:
    from gauchada.ventana import main

if __name__ == "__main__":
    main()
