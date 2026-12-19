"""Punto de entrada del descargable (Gauchada.exe y Gauchada-consola.exe)."""
import runpy

runpy.run_module("gauchada", run_name="__main__", alter_sys=True)
