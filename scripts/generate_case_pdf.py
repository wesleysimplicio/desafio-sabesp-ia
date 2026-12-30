#!/usr/bin/env python3
from pathlib import Path

import markdown
from weasyprint import CSS, HTML

ROOT = Path(__file__).resolve().parents[1]
md_path = ROOT / "docs" / "CASE-SABESP-CONFERENCIA-NFSE.md"
pdf_path = ROOT / "docs" / "CASE-SABESP-CONFERENCIA-NFSE.pdf"

css = CSS(
    string="""
    @page { size: A4; margin: 14mm; }
    body { font-family: DejaVu Sans, sans-serif; font-size: 9.5pt; line-height: 1.32; color: #102a43; }
    h1 { font-size: 14pt; margin-bottom: 4pt; }
    h2 { font-size: 11pt; margin-top: 8pt; }
    table { width: 100%; border-collapse: collapse; font-size: 8.5pt; }
    th, td { border: 1px solid #bcccdc; padding: 4px; vertical-align: top; }
    th { background: #f0f4f8; }
    p { margin: 4px 0; }
"""
)

html_body = markdown.markdown(md_path.read_text(encoding="utf-8"), extensions=["tables"])
HTML(string=f"<html><body>{html_body}</body></html>").write_pdf(str(pdf_path), stylesheets=[css])
print(f"Gerado {pdf_path}")