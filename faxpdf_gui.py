#!/usr/bin/env python3
"""Extract base64 PDF attachments from raw email text."""

from __future__ import annotations

import base64
import datetime as dt
import os
import re
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox


BASE64_RE = re.compile(r"^[A-Za-z0-9+/=\s]+$")
BOUNDARY_RE = re.compile(r"^--(.+?)\s*$")
HEADER_RE = re.compile(r"^([A-Za-z0-9-]+):\s*(.*)$")


@dataclass
class AttachmentCandidate:
    index: int
    filename: str
    content_type: str
    encoding: str
    base64_text_len: int
    decoded_size_bytes: int
    is_pdf: bool
    pdf_version: str | None
    raw_b64: str


class FaxPDFGUI(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Fax PDF Extractor")
        self.geometry("980x650")

        top_frame = tk.Frame(self)
        top_frame.pack(fill="both", expand=False, padx=10, pady=(10, 6))

        left_frame = tk.Frame(top_frame)
        left_frame.pack(side="left", fill="both", expand=True)

        right_frame = tk.Frame(top_frame, width=240)
        right_frame.pack(side="right", fill="y", padx=(10, 0))

        self.raw_text = tk.Text(left_frame, wrap="word", height=18)
        self.raw_text.pack(fill="both", expand=False)

        btn_frame = tk.Frame(left_frame)
        btn_frame.pack(fill="x", pady=(6, 0))

        tk.Button(btn_frame, text="Aus Datei laden...", command=self.load_file).pack(
            side="left", padx=(0, 6)
        )
        tk.Button(btn_frame, text="Aus Zwischenablage einfügen", command=self.paste_clipboard).pack(
            side="left", padx=(0, 6)
        )
        tk.Button(btn_frame, text="Leeren", command=self.clear_text).pack(side="left")

        tutorial = (
            "Kurz-Anleitung\n\n"
            "1) Mailtext einfügen\n"
            "   - Datei laden oder\n"
            "     Zwischenablage nutzen\n\n"
            "2) \"Anhänge finden\" klicken\n\n"
            "3) PDF auswählen\n"
            "   und speichern\n\n"
            "Tipp: Bei mehreren\n"
            "PDFs in der Liste\n"
            "den gewünschten\n"
            "Anhang markieren."
        )
        tk.Label(
            right_frame,
            text=tutorial,
            justify="left",
            anchor="nw",
            relief="groove",
            padx=8,
            pady=8,
        ).pack(fill="both", expand=True)

        analyze_frame = tk.Frame(self)
        analyze_frame.pack(fill="x", padx=10, pady=(8, 0))

        tk.Button(analyze_frame, text="Anhänge finden", command=self.analyze).pack(
            side="left", padx=(0, 10)
        )

        self.status_var = tk.StringVar(value="Bereit")
        tk.Label(analyze_frame, textvariable=self.status_var).pack(side="left")

        list_frame = tk.Frame(self)
        list_frame.pack(fill="both", expand=True, padx=10, pady=(8, 0))

        tk.Label(list_frame, text="Gefundene Anhänge:").pack(anchor="w")
        self.candidates_list = tk.Listbox(list_frame, height=8)
        self.candidates_list.pack(fill="both", expand=True, pady=(2, 0))

        export_frame = tk.Frame(self)
        export_frame.pack(fill="x", padx=10, pady=(8, 10))

        self.use_filename_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            export_frame,
            text="Auto-Name aus Dateinamen verwenden",
            variable=self.use_filename_var,
        ).pack(side="left")

        tk.Button(
            export_frame, text="Ausgewählten Anhang als PDF speichern...", command=self.save_selected
        ).pack(side="right")

        self.candidates: list[AttachmentCandidate] = []

    def load_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Mailtext aus Datei laden",
            filetypes=[("Mail/Text", "*.txt *.eml"), ("Alle Dateien", "*.*")],
        )
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            messagebox.showerror("Fehler", f"Datei konnte nicht gelesen werden: {exc}")
            return
        self.raw_text.delete("1.0", tk.END)
        self.raw_text.insert("1.0", text)
        self.status_var.set(f"Datei geladen: {os.path.basename(path)}")

    def paste_clipboard(self) -> None:
        try:
            text = self.clipboard_get()
        except tk.TclError:
            messagebox.showwarning("Hinweis", "Zwischenablage ist leer oder enthält keinen Text.")
            return
        self.raw_text.delete("1.0", tk.END)
        self.raw_text.insert("1.0", text)
        self.status_var.set("Zwischenablage eingefügt")

    def clear_text(self) -> None:
        self.raw_text.delete("1.0", tk.END)
        self.candidates_list.delete(0, tk.END)
        self.candidates = []
        self.status_var.set("Bereit")

    def analyze(self) -> None:
        text = self.raw_text.get("1.0", tk.END)
        if not text.strip():
            messagebox.showwarning("Hinweis", "Bitte Mailtext einfügen.")
            return

        candidates = parse_mime_candidates(text)
        if not candidates:
            candidates = heuristic_candidates(text)

        self.candidates = candidates
        self.candidates_list.delete(0, tk.END)

        if not candidates:
            self.status_var.set("Kein Base64-Anhang gefunden")
            return

        pdfs = [c for c in candidates if c.is_pdf]
        for c in candidates:
            label = f"{c.filename} | {c.content_type} | {c.decoded_size_bytes} bytes"
            if not c.is_pdf:
                label += " (kein PDF)"
            self.candidates_list.insert(tk.END, label)

        if len(pdfs) == 1:
            idx = candidates.index(pdfs[0])
            self.candidates_list.selection_set(idx)
            self.status_var.set("1 PDF gefunden")
        elif len(pdfs) > 1:
            self.status_var.set(f"{len(pdfs)} PDFs gefunden")
        else:
            self.status_var.set("Base64-Block gefunden, aber kein PDF erkannt")

    def save_selected(self) -> None:
        if not self.candidates:
            messagebox.showwarning("Hinweis", "Keine Kandidaten vorhanden.")
            return

        selection = self.candidates_list.curselection()
        if not selection:
            messagebox.showwarning("Hinweis", "Bitte Anhang auswählen.")
            return

        cand = self.candidates[selection[0]]
        if not cand.is_pdf:
            if not messagebox.askyesno(
                "Kein PDF",
                "Dieser Kandidat sieht nicht wie ein PDF aus. Trotzdem speichern?",
            ):
                return

        default_name = default_filename(cand.filename, self.use_filename_var.get())
        path = filedialog.asksaveasfilename(
            title="PDF speichern",
            defaultextension=".pdf",
            initialfile=default_name,
            filetypes=[("PDF", "*.pdf"), ("Alle Dateien", "*.*")],
        )
        if not path:
            return

        try:
            raw = clean_base64(cand.raw_b64)
            data = base64.b64decode(raw, validate=False)
        except (base64.binascii.Error, ValueError) as exc:
            messagebox.showerror("Fehler", f"Base64-Dekodierung fehlgeschlagen: {exc}")
            return

        if not data.startswith(b"%PDF-"):
            if not messagebox.askyesno(
                "Kein PDF",
                "Dekodiert, aber kein %PDF- Header gefunden. Trotzdem speichern?",
            ):
                return

        try:
            Path(path).write_bytes(data)
        except OSError as exc:
            messagebox.showerror("Fehler", f"Datei konnte nicht gespeichert werden: {exc}")
            return

        self.status_var.set(f"Gespeichert: {os.path.basename(path)}")


def default_filename(filename: str, use_header: bool) -> str:
    if use_header and filename.lower().endswith(".pdf"):
        return filename
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"fax_{ts}.pdf"


def parse_mime_candidates(text: str) -> list[AttachmentCandidate]:
    lines = text.splitlines()
    boundaries = []
    candidates: list[AttachmentCandidate] = []

    for line in lines:
        match = BOUNDARY_RE.match(line.strip())
        if match:
            boundaries.append(match.group(1))

    boundary_set = set(boundaries)

    idx = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("--"):
            boundary = line[2:].strip()
            if boundary in boundary_set:
                i += 1
                headers = {}
                while i < len(lines) and lines[i].strip() != "":
                    header_match = HEADER_RE.match(lines[i])
                    if header_match:
                        key = header_match.group(1).lower()
                        value = header_match.group(2).strip()
                        headers[key] = value
                    i += 1

                while i < len(lines) and lines[i].strip() == "":
                    i += 1

                encoding = headers.get("content-transfer-encoding", "").lower()
                if encoding == "base64":
                    content_type = headers.get("content-type", "application/octet-stream")
                    filename = extract_filename(headers)
                    b64_lines = []
                    while i < len(lines):
                        if lines[i].startswith("--") and lines[i][2:].strip() in boundary_set:
                            break
                        b64_lines.append(lines[i])
                        i += 1

                    raw_b64 = "\n".join(b64_lines)
                    cand = build_candidate(idx, filename, content_type, encoding, raw_b64)
                    candidates.append(cand)
                    idx += 1
                    continue
        i += 1

    return candidates


def extract_filename(headers: dict[str, str]) -> str:
    for key in ("content-disposition", "content-type"):
        value = headers.get(key, "")
        match = re.search(r'filename="?([^";]+)"?', value, re.IGNORECASE)
        if match:
            return match.group(1)
        match = re.search(r'name="?([^";]+)"?', value, re.IGNORECASE)
        if match:
            return match.group(1)
    return "attachment.pdf"


def clean_base64(data: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9+/=]", "", data)
    return cleaned.strip()


def decode_info(b64_text: str) -> tuple[bytes | None, str | None]:
    try:
        raw = clean_base64(b64_text)
        decoded = base64.b64decode(raw, validate=False)
    except (base64.binascii.Error, ValueError):
        return None, None

    if not decoded.startswith(b"%PDF-"):
        return decoded, None

    match = re.match(rb"%PDF-(\d\.\d)", decoded[:8])
    pdf_version = match.group(1).decode("ascii") if match else None
    return decoded, pdf_version


def build_candidate(
    index: int, filename: str, content_type: str, encoding: str, raw_b64: str
) -> AttachmentCandidate:
    decoded, pdf_version = decode_info(raw_b64)
    decoded_size = len(decoded) if decoded else 0
    is_pdf = bool(decoded and decoded.startswith(b"%PDF-"))
    return AttachmentCandidate(
        index=index,
        filename=filename or f"attachment_{index}.pdf",
        content_type=content_type,
        encoding=encoding,
        base64_text_len=len(raw_b64),
        decoded_size_bytes=decoded_size,
        is_pdf=is_pdf,
        pdf_version=pdf_version,
        raw_b64=raw_b64,
    )


def heuristic_candidates(text: str) -> list[AttachmentCandidate]:
    lines = text.splitlines()
    blocks: list[str] = []
    current: list[str] = []

    for line in lines:
        if BASE64_RE.match(line) and len(line.strip()) > 40:
            current.append(line)
        else:
            if current:
                blocks.append("\n".join(current))
                current = []
    if current:
        blocks.append("\n".join(current))

    # Pick the longest blocks first
    blocks.sort(key=len, reverse=True)

    candidates: list[AttachmentCandidate] = []
    idx = 0
    for block in blocks[:5]:
        cand = build_candidate(
            idx,
            filename=f"heuristic_{idx}.pdf",
            content_type="application/octet-stream",
            encoding="base64",
            raw_b64=block,
        )
        if cand.decoded_size_bytes > 0:
            candidates.append(cand)
            idx += 1

    return candidates


def main() -> None:
    app = FaxPDFGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
