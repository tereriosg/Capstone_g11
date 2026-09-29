# Informe 1 — ICS2122, Grupo 11

Esqueleto en LaTeX sobre la plantilla oficial del curso
(`../Plantilla_Informe.zip`, módulo *Lineamientos* de Canvas). El archivo
principal es **`Informe1.tex`**.

## Subirlo a Overleaf

Comprimir esta carpeta completa y subirla con *New Project → Upload Project*.
En **Menu → Settings**: compilador **pdfLaTeX**, documento principal
**`Informe1.tex`**. Overleaf corre BibTeX solo; si la bibliografía sale vacía,
*Logs → Clear cached files* y recompilar.

### Si Overleaf corta por tiempo de compilación

El plan gratuito tiene un tope de segundos por compilación. Dos salidas:

1. **Modo borrador:** en el preámbulo, cambiar `\usepackage{graphicx}` por
   `\usepackage[draft]{graphicx}`. Las figuras salen como recuadros y compila en
   segundos — sirve para revisar texto y estructura. Hay que revertirlo para el
   PDF final.
2. La primera compilación es la más lenta; las siguientes reutilizan la caché.
   Si se cae, volver a darle sin cambiar nada suele pasar.

Las figuras ya están reducidas: `op_red_tramos.png` venía en 6760 px y 3,8 MB
(el original sigue intacto en `data/figuras_operacional/`).

Acá no hay LaTeX instalado, así que **este proyecto no se ha compilado nunca**.
Si algo falla, mirar primero estas tres líneas del preámbulo:

- `\changefontsizes{11pt}` (paquete `scrextend`) — baja el cuerpo de 12 a 11 pt,
  porque `pucthesis.cls` fija 12 pt y el lineamiento pide 11. Si diera problemas,
  comentarla y avisar: es lo único que se aparta de la plantilla.
- `\usepackage[spanish,es-noquoting,es-nodecimaldot,es-tabla]{babel}` — la
  plantilla venía en inglés.
- `\usetikzlibrary{calc,shapes.geometric}` — sólo para la Carta Gantt.

## Qué hay escrito y qué falta

| Capítulo | Rúbrica | Estado |
|---|---|---|
| `chapters/resumen.tex` | 11 pts | por escribir al final |
| `chapters/introduccion.tex` | parte de 44 | contexto y objetivo escritos; falta cerrar |
| `chapters/problema.tex` | 44 pts | **escrito** a partir del análisis en `data/` |
| `chapters/metodologia.tex` | **50 pts** | estructura y tabla comparativa; el fondo es del equipo |
| `chapters/pasos_futuros.tex` | parte de 25 | tres etapas + Carta Gantt propuesta |
| `chapters/conclusiones.tex` | 25 pts | por escribir |
| `chapters/anexo_ia.tex` | obligatorio | formato listo, falta marcar y firmar |
| `chapters/anexo_figuras.tex` | — | 7 figuras complementarias |

Todo lo que falta está marcado con `\pendiente{...}`, que **sale en rojo** en el
PDF. Antes de entregar: buscar `pendiente` en los `.tex` y que no quede ninguno,
luego borrar la macro del preámbulo.

## Antes de entregar — lista de chequeo

- [ ] Ningún `\pendiente` en el PDF.
- [ ] Nombres del profesor guía y del ayudante tutor en la portada.
- [ ] Cuerpo ≤ **20 páginas** (sin portada, índices ni anexos).
- [ ] Todas las referencias del `.bib` verificadas una por una, y citadas en el
      texto; borrar el `\nocite{*}` de `Informe1.tex`.
- [ ] Declaración de IA marcada y firmada por los seis.
- [ ] Buzón: PDF + código en `.zip` o enlace (si es GitHub, con acceso al
      profesor y al ayudante de proyecto).

## De dónde salen las cifras

Del análisis propio en `../../data/`: `hallazgos_principales.md`,
`notas_datos_operacionales.md`, `notas_datos_economicos.md` y los scripts
`analisis_*.py`. Las figuras de `figures/` son copias de `data/figuras_*`, con
prefijo `op_`, `ec_` o `int_` según su origen.
