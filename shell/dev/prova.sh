#!/bin/bash
# Dal Mac: prova veloce del desktop nel contenitore. Uso: dev/prova.sh CARTELLA_USCITA [LARGH] [ALT] [file dei passi dentro CARTELLA_USCITA]
D=$(cd "$(dirname "$0")/.." && pwd); O=$1; mkdir -p "$O"
docker run --rm --platform linux/arm64 -e ANIM -e KWIN_COMPOSE -v "$D":/src:ro -v horizon-shell-build:/b -v "$O":/out horizon-shell-dev bash /src/dev/run.sh "${2:-1440}" "${3:-900}" ${4:+/out/$4}
