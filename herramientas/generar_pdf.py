"""Convierte informe/informe_proyecto.md en informe/informe_proyecto.pdf.

    py -3.14 herramientas/generar_pdf.py

Pasos: Markdown -> HTML (paquete `markdown`, con tablas y bloques de código)
y HTML -> PDF con Microsoft Edge en modo headless (viene con Windows).
Requiere:  py -3.14 -m pip install --user markdown
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import markdown

RAIZ = Path(__file__).resolve().parents[1]
MD = RAIZ / "informe" / "informe_proyecto.md"
HTML = MD.with_suffix(".html")
PDF = MD.with_suffix(".pdf")
EDGE = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")]

CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #1a1a1a; }
h1 { font-size: 20pt; margin: 0.4em 0; }
h2 { font-size: 14pt; border-bottom: 1px solid #ccc; padding-bottom: 3px; margin-top: 1.4em; page-break-after: avoid; }
h3 { font-size: 11.5pt; margin-top: 1.1em; page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 0.6em 0; font-size: 8.8pt; page-break-inside: avoid; }
th, td { border: 1px solid #c8c8c8; padding: 3px 5px; vertical-align: top; }
th { background: #f0f0ee; }
img { max-width: 100%; max-height: 92mm; display: block; margin: 0 auto; }
figure { margin: 0.8em 0; page-break-inside: avoid; }
figcaption { font-size: 9pt; color: #555; text-align: center; margin-top: 4px; }
code { font-family: Consolas, monospace; font-size: 9pt; background: #f4f4f2; padding: 0 2px; }
pre { background: #f4f4f2; padding: 8px; font-size: 8.5pt; white-space: pre-wrap; page-break-inside: avoid; }
blockquote { border-left: 3px solid #d9822b; margin: 0.8em 0; padding: 4px 12px; background: #fdf3e7; }
hr { border: none; border-top: 1px solid #ddd; margin: 1.2em 0; }
.portada { text-align: center; padding: 60px 0 40px; page-break-after: always; }
.portada h1 { font-size: 22pt; margin: 40px 0; }
"""


def main() -> None:
    texto = MD.read_text(encoding="utf-8")
    pendientes = [l for l in texto.splitlines() if "{{" in l]
    if pendientes:
        print("AVISO: quedan marcadores sin completar:", *pendientes[:5], sep="\n  ")
    cuerpo = markdown.markdown(texto, extensions=["tables", "fenced_code", "md_in_html", "sane_lists"])
    # El texto alternativo de cada imagen se muestra como pie de figura.
    cuerpo = re.sub(r'<p>(<img alt="([^"]+)"[^>]*>)</p>', r"<figure>\1<figcaption>\2</figcaption></figure>", cuerpo)
    HTML.write_text(f"<!doctype html><html lang='es'><head><meta charset='utf-8'>"
                    f"<title>Proyecto final INFB6074 — Felipe Canales</title><style>{CSS}</style></head>"
                    f"<body>{cuerpo}</body></html>", encoding="utf-8")
    edge = next((e for e in EDGE if e.exists()), None)
    if not edge:
        sys.exit(f"No se encontró Edge; abre {HTML} en un navegador e imprime a PDF.")
    subprocess.run([str(edge), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={PDF}", HTML.as_uri()], check=True, timeout=120,
                   capture_output=True)
    print(f"PDF generado: {PDF.relative_to(RAIZ)} ({PDF.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
