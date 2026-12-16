# Revisión con herramientas locales

Usa únicamente un INI y una instalación del complemento de confianza. El segundo ejecuta Python, binarios nativos y Java con tus permisos. Mantén fuera del repositorio el paquete, las búsquedas, la guía, los libros y los informes con fragmentos. Los ejemplos parten de la carpeta de la skill.

## Búsquedas guardadas

Reformatea la copia primero. Identifica los capítulos por el spine y selecciona solo esos archivos. La lista de exclusión por nombre es una segunda barrera para las páginas fijas.

```sh
uv run --script scripts/epl_regex.py reglas.ini --list
uv run --script scripts/epl_regex.py reglas.ini libro/OEBPS/Text/cap*.xhtml > hallazgos.jsonl
uv run --script scripts/epl_regex.py reglas.ini libro/OEBPS/Text/cap01.xhtml --rule 11 --review propuestas
```

El número corresponde al registro del INI mostrado por `--list`. Se leen entradas Qt `search_entries` en UTF-8 con Find, Name y Replace. Probado con el catálogo 10.6. PCRE2 busca sobre el XHTML original, sin encadenar sustituciones. Se omiten resultados idénticos y fuera del cuerpo. Cada línea JSON incluye contexto, línea, regla y propuesta. Un valor nulo indica solo búsqueda. El código 1 señala cobertura incompleta. Revisa stderr.

La revisión acepta una regla, pregunta por cada cambio y escribe XHTML bien formado en un directorio nuevo. Compara el diff antes de incorporar nada. Comprueba atributos, idiomas, referencias y texto visible. Algunas reglas son alternativas incompatibles, otras incluyen puntuación o etiquetas en las capturas. El adaptador normaliza referencias de grupos y una condición antigua incompatible con PCRE2 actual. No reproduce opciones globales de Sigil ni garantiza resultados idénticos. Para extranjerismos, aplica el [criterio editorial de préstamos e idioma](editorial.md#prestamos) aunque el INI proponga a la vez cursiva e idioma. Repite el análisis tras cambiar las cursivas. Conserva repeticiones deliberadas.

## Validación

Probado en Linux con Sigil 2.8.6 y ePLValidador 0.4.20. Descomprime el ZIP en una carpeta aparte. Usa el directorio que contiene plugin.xml y el de Sigil que contiene wrapper.py. Para una AppImage puedes extraer este último en un directorio vacío con `./Sigil.AppImage --appimage-extract 'usr/share/sigil/plugin_launchers/python/*'`. Requiere Java en PATH y Python con Tk.

```sh
uv run --python 3.12 --script scripts/epl_validate.py libro.epub \
  --plugin /ruta/ePLValidador \
  --launcher /ruta/squashfs-root/usr/share/sigil/plugin_launchers/python > motores.json
```

El libro EPUB2 debe tener OEBPS/content.opf. Se usa el nombre original para las comprobaciones. En copias temporales se ejecutan FlightCrew, EPUBCheck del paquete, CSS Validator y ePLValidator sin activar correcciones. El JSON contiene SHA-256 y listas por motor con nivel, archivo, línea, mensaje y columna. Salida 1 ante errores o fallos de motor. Una ejecución interrumpida o sin JSON deja la validación pendiente. Repite también el auditor y EPUBCheck independiente.

En el perfil que exige la actualización de `.extenso`, usa exactamente `orphans: 1;` y `widows: 1;` conservando el resto, incluso los finales de línea. No edites la plantilla. La interfaz puede hacer ajustes previos que el modo de diagnóstico omite. Contrasta versiones si la misma etiqueta de accesibilidad se exige en un informe y se rechaza con error 93 en otro. Verifica las características reales antes de declarar accesibilidad o conformidad WCAG.

## Copia privada sin dependencia del INI

Para uso personal, elegí una carpeta privada existente fuera de Git. El destino debe ser nuevo. El script resultante contiene las búsquedas y los reemplazos como datos Python editables. Conserva la dependencia PCRE2 gestionada por uv. No lo publiques ni lo adjuntes a un PR. Conservá el INI para Sigil y para regenerar la copia cuando cambie el catálogo.

```sh
uv run --script scripts/epl_regex.py reglas.ini --embed ~/privado/epl_regex.py
~/privado/epl_regex.py --list
~/privado/epl_regex.py libro/OEBPS/Text/cap*.xhtml > hallazgos.jsonl
```
