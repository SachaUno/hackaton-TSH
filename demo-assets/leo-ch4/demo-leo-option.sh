#!/bin/sh
# Bascule la démo sur l'option 1 ou 2 du chapitre 4 de Léo (runs réels déjà payés, pas besoin de régénérer).
# Usage, depuis n'importe où : demo-assets/leo-ch4/demo-leo-option.sh 1   (ou 2), puis recharger la page /demo.
# Copie chapters/4.json et illustrations/ch4 dans data/stories/leo (fichiers non suivis : ne pas les committer).
set -e
case "$1" in 1|2) ;; *) echo "Usage : $0 1|2"; exit 1;; esac
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
SRC="$HERE/option$1"
DST="$ROOT/data/stories/leo"
mkdir -p "$DST/chapters" "$DST/illustrations"
cp "$SRC/chapters/4.json" "$DST/chapters/4.json"
rm -rf "$DST/illustrations/ch4"
cp -R "$SRC/illustrations/ch4" "$DST/illustrations/ch4"
echo "Démo sur l'option $1 : $(grep -o '"title": *"[^"]*"' "$DST/chapters/4.json" | head -1)"
