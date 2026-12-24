#!/bin/bash
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null; then
  echo "Falta instalar Python: https://www.python.org/downloads/"; read -r -p "Enter para cerrar"; exit 1
fi
echo "Preparando el bosque (la primera vez descarga unos componentes)..."
[ -d .entorno ] || python3 -m venv .entorno
.entorno/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
.entorno/bin/python ardilla_real.py || read -r -p "Algo falló. Copiá el mensaje de arriba. Enter para cerrar"
