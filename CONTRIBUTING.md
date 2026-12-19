# Cómo colaborar

Gracias por querer dar una mano.

## Antes de mandar un cambio

- Corré las pruebas: `.venv\Scripts\python.exe -m pytest`. Tienen que pasar todas.
- Nada puede depender del idioma de Windows: no escribas nombres fijos de programas, menús o botones.
- Los textos que ve la persona van en `src/gauchada/textos.py`, en español simple.
- Los cambios en las reglas de seguridad (confirmaciones, contraseñas, bancos, freno, engaños, clic) necesitan pruebas nuevas y se revisan con más cuidado. Contá en el pull request qué probaste y qué no.

## Problemas e ideas

Abrí un issue. Si es un error, contá qué pediste, qué esperabas y qué pasó. El registro está en `%LOCALAPPDATA%\Gauchada\gauchada.log`; revisalo antes de pegarlo, puede nombrar tus programas.

Los problemas de seguridad no van en un issue público: ver [SECURITY.md](SECURITY.md).

## Publicar una versión

1. Subí el número en `pyproject.toml` y anotá los cambios en `CHANGELOG.md`.
2. Creá y subí la etiqueta: `git tag v0.2.0` y `git push origin v0.2.0`.
3. GitHub arma el zip de Windows y lo publica en Releases.
