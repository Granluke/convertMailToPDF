# Fax PDF Extractor

Kleines Desktop‑Tool (Tkinter), das aus kopiertem Mail‑Rohtext oder einer EML/TXT‑Datei Base64‑PDF‑Anhänge erkennt, dekodiert und als PDF speichert.

## Features
- Einfache GUI zum Einfügen von Mailtext
- Laden aus Datei oder Zwischenablage
- MIME‑Parsing mit Fallback‑Heuristik
- PDF‑Validierung über `%PDF-` Header
- Einfache Auswahl bei mehreren Anhängen

## Voraussetzungen
- Python 3.11+
- (Nur zum Bauen) PyInstaller

## Installation (lokal)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Starten
```bash
python faxpdf_gui.py
```

## Build (Windows EXE)
PyInstaller kann **nicht** von macOS nach Windows cross‑kompilieren. Baue die EXE in einer Windows‑Umgebung (VM/CI/Windows‑PC).

Windows‑Schritte (PowerShell):
```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pyinstaller --onefile --windowed --name FaxPDFExtractor faxpdf_gui.py
```

Die EXE liegt anschließend unter:
```
dist\FaxPDFExtractor.exe
```

## Nutzung (Kurz‑Workflow)
1) Mailtext einfügen (Datei laden oder Zwischenablage)
2) **„Anhänge finden“** klicken
3) Gewünschten Anhang auswählen und **„PDF speichern“**

## Hinweise
- Falls kein klarer MIME‑Part gefunden wird, sucht das Tool nach großen Base64‑Blöcken und prüft auf `%PDF-`.
- Nicht‑PDF Kandidaten werden markiert und müssen beim Speichern bestätigt werden.

## Lizenz
Internes Tool – Lizenz bei Bedarf ergänzen.
