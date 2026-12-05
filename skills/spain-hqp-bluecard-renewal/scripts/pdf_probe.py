#!/usr/bin/env python3
"""Mechanical facts about PDFs to be uploaded. Prints file names and file-level
facts only; document contents are printed only with --fields or --text.

Reports per file: name rules, size, page count, encryption, text layer per page
(scanned pages have none), SHA-256 (first 8 characters shown; the full digest
is used to find duplicates and is printed by --hash; use it to compare with
the hashes shown on the sede's summary before signing), and with --fields the
form fields of an AcroForm (values are personal data, needs pypdf). Files that
are empty, lack a %PDF header or cannot be read are reported as problems.
Totals and duplicates are summarised at the end.

Usage:
  pdf_probe.py folder_or_files...
  pdf_probe.py --max-mb 24 upload_dir/
  pdf_probe.py --fields mi-t.pdf          # list form field names and values (personal data)
  pdf_probe.py --text contract.pdf        # dump extracted text (personal data!)
  pdf_probe.py --hash a.pdf b.pdf         # only the hashes (first 8 characters and full SHA-256)

Needs only the standard library; uses pypdf if installed, else poppler's
pdfinfo/pdftotext if present (run with a 4 GiB memory limit on POSIX), else
reports file-level facts only and scans the bytes for an /Encrypt marker.
Exit code: 0 if no problems, 1 if any PROBLEM is reported (file name, size,
encryption, unreadable or empty file, duplicate content), 2 on bad input.
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.(?i:pdf)\Z")  # only the extension is case-insensitive

try:  # optional
    from pypdf import PdfReader  # type: ignore
except Exception:  # pragma: no cover
    PdfReader = None

try:  # POSIX only
    import resource  # type: ignore
except ImportError:  # pragma: no cover
    resource = None

POPPLER_MEM_LIMIT = 4 << 30  # bytes of address space for pdftotext/pdfinfo (crafted PDFs can exhaust memory)
ENCRYPT_MARKER = b"/Encrypt"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _limit_memory():
    """preexec_fn for poppler: cap the address space; a failure to set the limit is ignored."""
    try:
        resource.setrlimit(resource.RLIMIT_AS, (POPPLER_MEM_LIMIT, POPPLER_MEM_LIMIT))
    except Exception:
        pass


def poppler_run(cmd, **kwargs):
    """subprocess.run for poppler tools on untrusted PDFs: output captured, memory limited on POSIX."""
    if os.name == "posix" and resource is not None:
        kwargs["preexec_fn"] = _limit_memory
    return subprocess.run(cmd, capture_output=True, **kwargs)


def pdftotext_pages(path):
    """Return a list of page texts using poppler, or None."""
    if not shutil.which("pdftotext"):
        return None
    try:
        out = poppler_run(["pdftotext", "-layout", str(Path(path).resolve()), "-"],
                          timeout=60, check=True).stdout.decode("utf-8", "replace")
    except Exception:
        return None
    return out.split("\f")[:-1] or [out]


def has_pdf_header(path):
    with open(path, "rb") as fh:
        return b"%PDF-" in fh.read(1024)


def has_encrypt_marker(path, chunk=1 << 20):
    """True if the file bytes contain /Encrypt (also across a chunk boundary)."""
    keep = len(ENCRYPT_MARKER) - 1
    tail = b""
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            data = tail + block
            if ENCRYPT_MARKER in data:
                return True
            tail = data[-keep:]
    return False


def probe(path, want_fields=False, want_text=False):
    info = {"file": path.name, "size_mb": round(path.stat().st_size / 1_048_576, 2),
            "problems": [], "pages": None, "encrypted": None, "text_pages": None,
            "hash8": None, "digest": None, "fields": None, "text": None}
    if not NAME_RE.match(path.name):
        info["problems"].append(
            "file name must use only letters, digits, '.', '_' or '-' and end in .pdf "
            "(no spaces, accents, commas, apostrophes or non-Latin letters)")
    info["digest"] = sha256(path)
    info["hash8"] = info["digest"][:8]
    if path.stat().st_size == 0:
        info["problems"].append("empty file")
        return info
    if not has_pdf_header(path):
        info["problems"].append("not a PDF file (missing %PDF header)")
        return info
    parser = False  # True once a parser (pypdf or pdfinfo) was available to read the structure
    texts = None
    if PdfReader is not None:
        parser = True
        try:
            reader = PdfReader(str(path))
            info["encrypted"] = bool(reader.is_encrypted)
            if reader.is_encrypted:
                try:
                    reader.decrypt("")
                except Exception:
                    pass
            info["pages"] = len(reader.pages)
            texts = []
            for page in reader.pages:
                try:
                    texts.append(page.extract_text() or "")
                except Exception:
                    texts.append("")
            if want_fields:
                try:
                    fields = reader.get_fields() or {}
                    info["fields"] = {k: ("" if v.get("/V") is None else str(v.get("/V")))
                                      for k, v in fields.items()}
                except Exception:
                    info["fields"] = {}
        except Exception as exc:
            info["problems"].append(f"cannot parse PDF with pypdf: {exc}")
    if texts is None:
        texts = pdftotext_pages(path)
        if shutil.which("pdfinfo"):
            parser = True
            try:
                res = poppler_run(["pdfinfo", str(Path(path).resolve())], timeout=30)
                out = res.stdout.decode("utf-8", "replace") if res.returncode == 0 else ""
                if res.returncode != 0 and b"password" in res.stderr.lower():
                    info["encrypted"] = True  # needs a password to open; pages stay unknown
                m = re.search(r"^Pages:\s+(\d+)", out, re.M)
                if m:
                    info["pages"] = int(m.group(1))
                    info["encrypted"] = bool(re.search(r"^Encrypted:\s+yes", out, re.M))
            except Exception:
                pass
    if texts is not None:
        info["text_pages"] = sum(1 for t in texts if len(t.strip()) > 20)
        if want_text:
            info["text"] = "\n\f\n".join(texts)
    if not parser and has_encrypt_marker(path):
        info["encrypted"] = True  # no parser: the /Encrypt marker is the only sign of a password-protected file
    if parser and info["pages"] is None and not info["encrypted"] and not any("cannot parse PDF" in pr for pr in info["problems"]):
        info["problems"].append("cannot read PDF structure (damaged file?)")
    if info["encrypted"]:
        info["problems"].append("PDF is encrypted/password-protected; the sede may reject it")
    if info["pages"] == 0:
        info["problems"].append("PDF has no pages")
    return info


def collect(paths):
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            files += sorted(x for x in p.iterdir() if x.is_file() and x.suffix.lower() == ".pdf")
            others = [x.name for x in p.iterdir() if x.is_file() and x.suffix.lower() != ".pdf"]
            if others:
                print(f"note: non-PDF files in {p} are ignored (sede wants PDF): {', '.join(others)}", file=sys.stderr)
            subdirs = sorted(x.name for x in p.iterdir() if x.is_dir())
            if subdirs:
                print(f"note: sub-folders of {p} are not scanned: {', '.join(subdirs)}", file=sys.stderr)
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(p)
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--max-mb", type=float, default=24.0, help="total size limit per application (default 24)")
    ap.add_argument("--fields", action="store_true", help="list AcroForm fields and values (form values are personal data; needs pypdf)")
    ap.add_argument("--text", action="store_true", help="print extracted text (contains personal data)")
    ap.add_argument("--hash", action="store_true", help="only print file name and SHA-256 (first 8 chars and full digest)")
    args = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # never die on a legacy console encoding
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(errors="backslashreplace")
            except Exception:
                pass

    try:
        files = collect(args.paths)
    except FileNotFoundError as exc:
        print(f"error: not found: {exc}", file=sys.stderr)
        return 2
    if not files:
        print("error: no PDF files found", file=sys.stderr)
        return 2

    if args.fields and PdfReader is None:
        print("note: --fields needs pypdf (pip install pypdf)", file=sys.stderr)

    if args.hash:
        for f in files:
            try:
                digest = sha256(f)
            except OSError as exc:
                print(f"error: cannot read {f.name}: {exc}", file=sys.stderr)
                return 2
            print(f"{digest[:8]}  {digest}  {f.name}")
        return 0

    problems = 0
    total = 0.0
    seen = {}
    for f in files:
        try:
            info = probe(f, args.fields, args.text)
        except OSError as exc:
            print(f"\n== {f.name}\n   PROBLEM: cannot read file: {exc}")
            problems += 1
            continue
        total += info["size_mb"]
        seen.setdefault(info["digest"], []).append(f.name)
        print(f"\n== {info['file']}")
        print(f"   size {info['size_mb']} MB | pages {info['pages']} | encrypted {info['encrypted']} | sha256[:8] {info['hash8']}")
        if info["text_pages"] is not None and info["pages"]:
            scanned = info["pages"] - info["text_pages"]
            note = "all pages have a text layer" if scanned == 0 else \
                f"{scanned} of {info['pages']} page(s) have no text layer (scanned): read them visually"
            print(f"   text: {note}")
        for pr in info["problems"]:
            print(f"   PROBLEM: {pr}")
            problems += 1
        if info["fields"] is not None:
            print(f"   form fields ({len(info['fields'])}):")
            for k, v in info["fields"].items():
                print(f"     {k} = {v!r}")
        if info["text"]:
            print("   --- text ---")
            print(info["text"])

    print(f"\nTotal: {len(files)} file(s), {round(total, 2)} MB (limit {args.max_mb} MB)")
    if total > args.max_mb:
        print(f"PROBLEM: total size exceeds {args.max_mb} MB; compress scans (150-200 dpi) or merge less")
        problems += 1
    for h, names in seen.items():
        if len(names) > 1:
            print(f"PROBLEM: identical content in {', '.join(names)} (duplicate upload?)")
            problems += 1
    if PdfReader is None and not shutil.which("pdftotext") and not shutil.which("pdfinfo"):
        print("note: neither pypdf nor poppler found; page count, text layer and PDF structure were NOT checked (install pypdf or poppler-utils)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
