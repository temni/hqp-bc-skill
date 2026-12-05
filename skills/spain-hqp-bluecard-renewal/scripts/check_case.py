#!/usr/bin/env python3
"""Mechanical consistency checks for a Ley 14/2013 renewal case.

Reads an intake JSON (see assets/intake-template.json) describing one or
more applications (titular and family members) and reports findings with the
severities used by the skill: BLOCKER, WARN, NOTE.

It checks only what can be decided from the typed-in facts: filing window,
passport validity, name consistency (with transliteration tolerance), NRC
format/uniqueness/match, form date and signature method, salary vs threshold
and payslip arithmetic, contract flags, family-link evidence, representation
paperwork, required documents, file names and total size. It cannot read
documents; the judgement checks in references/pre-submission-review.md remain
the reviewer's job.

Usage:
  check_case.py intake.json [--today YYYY-MM-DD] [--json] [--no-mask]
Exit code: 0 no blockers, 1 at least one BLOCKER, 2 bad input.
Dates: YYYY-MM-DD, DD/MM/YYYY, DD.MM.YYYY or DD-MM-YYYY.
Standard library only. Identifiers are masked in the output (last 3 chars).
"""
import argparse
import difflib
import json
import math
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta

DEFAULT_THRESHOLD = 41356.36      # Blue Card reference, 2026 (volatile: confirm)
DEFAULT_FEE = 78.67               # renewal fee seen Dec 2026 (volatile: confirm)
MAX_MB = 24.0
NRC_RE = re.compile(r"^[0-9A-Z]{22}$")
REG_RE = re.compile(r"^REGAGE\d{2}e\d{11}$")
FILE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.(?i:pdf)\Z")  # only the extension is case-insensitive
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y")
SECTIONS = ("ids", "fee", "form", "employment", "documents", "family_link_evidence",
            "representation", "legal_representative", "names_in_documents")
EVIDENCE_TYPES = ("marriage_certificate", "birth_certificate", "sworn_declaration", "none")
# Latin letters that NFKD does not decompose
TRANSLIT = str.maketrans({
    "ø": "o", "ß": "ss", "æ": "ae", "œ": "oe", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "ı": "i",
    "Ø": "O", "ẞ": "SS", "Æ": "AE", "Œ": "OE", "Ł": "L", "Đ": "D", "Ð": "D", "Þ": "TH",
})
NAME_SIM = 0.8
LEGAL_FORMS = {"SAU", "SA", "SL", "SLU", "SLL", "SC", "SCP"}
LEGAL_NOISE = {"SOCIEDAD", "ANONIMA", "LIMITADA", "UNIPERSONAL", "SOC"}  # fragments of spelled-out forms, ignored
# spelled-out legal forms -> abbreviation (longest phrase first)
LEGAL_PHRASES = (
    ("SOCIEDAD DE RESPONSABILIDAD LIMITADA UNIPERSONAL", "SLU"),
    ("SOCIEDAD DE RESPONSABILIDAD LIMITADA", "SL"),
    ("SOCIEDAD ANONIMA UNIPERSONAL", "SAU"),
    ("SOCIEDAD LIMITADA UNIPERSONAL", "SLU"),
    ("SOCIEDAD LIMITADA LABORAL", "SLL"),
    ("SOCIEDAD ANONIMA", "SA"),
    ("SOCIEDAD LIMITADA", "SL"),
    ("SRL", "SL"),
)
YES = ("true", "yes", "y", "1")
NO = ("false", "no", "n", "0")
AMBIGUOUS_RE = re.compile(r"^[+-]?\d{1,3}[.,]\d{3}$")
MIN_PLAUSIBLE_ANNUAL = 1000.0
REQUIRED = {
    "titular": ["passport", "contract", "fee_receipt", "form_signed"],
    "family": ["passport", "fee_receipt", "form_signed", "family_link"],
}
RECOMMENDED = {
    "titular": ["tie", "payslips"],
    "family": ["tie"],
}
SEV_ORDER = {"BLOCKER": 0, "WARN": 1, "NOTE": 2}


def parse_date(text):
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(str(text).strip(), fmt).date()
        except ValueError:
            pass
    raise ValueError(f"cannot parse date {text!r}; use YYYY-MM-DD or DD/MM/YYYY")


def blank(value):
    return value is None or (isinstance(value, str) and not value.strip())


def pdate(value, what, findings=None):
    if blank(value):
        return None
    try:
        return parse_date(value)
    except ValueError:
        pass
    if findings is not None:
        findings.append(("BLOCKER", f"{what}: cannot parse date {value!r} (use YYYY-MM-DD)"))
    return None


def num(value, what, findings):
    """Number from int/float or a numeric string (decimal comma allowed).
    A lone separator followed by exactly three digits ("41,356") could be a decimal or a
    thousands separator: BLOCKER and None. Absent -> None silently; unusable -> BLOCKER and
    None (dependent check skipped)."""
    if blank(value):
        return None
    result = None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        result = float(value)
    elif isinstance(value, str):
        text = value.strip().replace(" ", "")
        if AMBIGUOUS_RE.match(text):
            findings.append(("BLOCKER", f"{what}: ambiguous number {value!r}; write it without thousands separators, e.g. 41356.36"))
            return None
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
        try:
            result = float(text)
        except ValueError:
            pass
    if result is None or not math.isfinite(result):
        findings.append(("BLOCKER", f"{what}: not a number ({value!r})"))
        return None
    return result


def as_obj(value):
    return value if isinstance(value, dict) else {}


def sval(value):
    return "" if value is None else str(value).strip()


def flag(value, what=None, findings=None):
    """True / False / None for a yes/no field. None = absent or not understood; a value that
    is present but not understood also adds a WARN when `findings` is given."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if value == 1:
            return True
        if value == 0:
            return False
    elif isinstance(value, str):
        text = value.strip().lower()
        if text in YES:
            return True
        if text in NO:
            return False
    if not blank(value) and findings is not None:
        findings.append(("WARN", f"{what}: expected true or false, got {value!r}"))
    return None


def ask(obj, key, what, findings, absent, unknown):
    """yes/no field `key` of `obj` as a bool: `absent` when missing, `unknown` (the cautious
    side for that check) when present but not understood (WARN added)."""
    raw = obj.get(key)
    value = flag(raw, what, findings)
    if value is not None:
        return value
    return absent if blank(raw) else unknown


def mask(value, on=True):
    s = str(value or "")
    if not on or len(s) <= 3:
        return s if not on else "***"
    return "*" * (len(s) - 3) + s[-3:]


def fold_name(name):
    """(tokens, latin_ok): upper-case ASCII tokens; latin_ok is False when the
    name has letters outside Latin (e.g. Cyrillic) or no letters at all."""
    s = unicodedata.normalize("NFKD", str(name or "").translate(TRANSLIT))
    s = "".join(c for c in s if not unicodedata.combining(c))
    foreign = any(c.isalpha() and ord(c) > 127 for c in s)
    tokens = re.sub(r"[^A-Za-z ]", " ", s).upper().split()
    return tokens, bool(tokens) and not foreign


def norm_tokens(name):
    return sorted(fold_name(name)[0])


def token_sim(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def all_matched(short, long_):
    """True if every token of `short` pairs with a distinct token of `long_` (similarity >= NAME_SIM).
    Exact bipartite matching (augmenting paths), so no valid pairing is missed."""
    if not short:
        return True
    ok = [[token_sim(x, y) >= NAME_SIM for y in long_] for x in short]
    owner = {}  # index in long_ -> index in short

    def augment(i, seen):
        for j, fits in enumerate(ok[i]):
            if fits and j not in seen:
                seen.add(j)
                if j not in owner or augment(owner[j], seen):
                    owner[j] = i
                    return True
        return False

    return all(augment(i, set()) for i in range(len(short)))


def is_rotation(a, b):
    return len(a) == len(b) and any(a[k:] + a[:k] == b for k in range(len(a) or 1))


def names_relation(a, b):
    """'same', 'reordered' (same parts, different order), 'variant' (transliteration-level
    difference), 'partial' (one name has extra parts), 'different' or 'unverifiable'
    (not Latin letters). Rotating the parts ("DOE JANE" / "JANE DOE") counts as 'same'."""
    (ta, ok_a), (tb, ok_b) = fold_name(a), fold_name(b)
    if not (ok_a and ok_b):
        return "unverifiable"
    if sorted(ta) == sorted(tb):
        return "same" if is_rotation(ta, tb) else "reordered"
    ra, rb = list(ta), list(tb)
    for t in ta:
        if t in rb:
            rb.remove(t)
            ra.remove(t)
    if len(ra) > len(rb):
        ra, rb = rb, ra
    if not all_matched(ra, rb):
        return "different"
    return "variant" if len(ta) == len(tb) else "partial"


def company_key(name):
    """(name without legal form, legal form); the legal form is normalised ("S.A.U." ->
    "SAU", "Sociedad Limitada" -> "SL") and '' when the name carries none."""
    # "S.A.U." and "SAU" must compare equal: drop dots before tokenising
    text = str(name or "").replace(".", "")
    tokens, latin = fold_name(text)
    if not latin:  # non-Latin company name: compare the raw words, never "everything matches"
        tokens = re.sub(r"[\W_]+", " ", text).upper().split()
    joined = []  # collapse runs of single letters: "S A U" -> "SAU"
    for t in tokens:
        if len(t) == 1 and joined and joined[-1][1]:
            joined[-1] = (joined[-1][0] + t, True)
        else:
            joined.append((t, len(t) == 1))
    words = " ".join(t for t, _ in joined)
    for phrase, abbr in LEGAL_PHRASES:
        words = re.sub(rf"\b{phrase}\b", abbr, words)
    tokens = words.split()
    form = " ".join(t for t in tokens if t in LEGAL_FORMS)
    return " ".join(sorted(t for t in tokens if t not in LEGAL_FORMS and t not in LEGAL_NOISE)), form


def nie_key(value):
    return re.sub(r"[\s.\-]", "", sval(value)).upper()


def check_window(app, filing, findings):
    expiry = pdate(app["ids"].get("tie_expiry"), "tie_expiry", findings)
    if not expiry:
        findings.append(("WARN", "cannot check the filing window: tie_expiry or filing_date missing"))
        return
    opens, grace = expiry - timedelta(days=60), expiry + timedelta(days=90)
    if filing < opens:
        findings.append(("BLOCKER", f"filing date {filing} is before the window opens ({opens}); wait or the application is premature"))
    elif filing <= expiry:
        findings.append(("NOTE", f"filing date {filing} is inside the window ({opens} .. {expiry}); {(expiry - filing).days} day(s) before expiry"))
    elif filing <= grace:
        findings.append(("WARN", f"permit expired {(filing - expiry).days} day(s) before the filing date; still accepted up to {grace} but with possible sanction proceedings"))
    else:
        findings.append(("BLOCKER", f"filing date {filing} is more than 90 days after expiry ({expiry}); out of scope, seek professional advice"))


def check_passport(app, filing, findings):
    exp = pdate(app["ids"].get("passport_expiry"), "passport_expiry", findings)
    if not exp:
        findings.append(("WARN", "passport expiry or filing date missing"))
        return
    if exp < filing:
        findings.append(("BLOCKER", f"passport expired on {exp}, before the filing date {filing}"))
    elif exp < filing + timedelta(days=183):
        findings.append(("WARN", f"passport expires on {exp} (under about 6 months after filing); consider renewing it soon, since the new TIE process will need a valid passport"))


def check_names(app, findings):
    docs = {k: v for k, v in app["names_in_documents"].items() if not blank(v)}
    if len(docs) < 2:
        findings.append(("WARN", "fewer than two documents have a recorded name; name consistency not checked"))
        return
    problems = 0
    latin = {}
    for k, v in docs.items():
        if fold_name(v)[1]:
            latin[k] = v
        else:
            findings.append(("WARN", f"name in {k} ({v!r}) is not written in Latin letters; record the Latin spelling printed in the document (passport machine-readable line); not compared"))
            problems += 1
    if len(latin) >= 2:
        # reference spelling: passport, else tie
        ref_key = "passport" if "passport" in latin else ("tie" if "tie" in latin else next(iter(latin)))
        ref = latin[ref_key]
        for k, v in latin.items():
            if k == ref_key:
                continue
            rel = names_relation(ref, v)
            if rel == "variant":
                findings.append(("WARN", f"name in {k} ({v!r}) differs in spelling from {ref_key} ({ref!r}); use the passport/TIE spelling in forms and check which documents differ"))
                problems += 1
            elif rel == "partial":
                more = "more" if len(fold_name(v)[0]) > len(fold_name(ref)[0]) else "fewer"
                findings.append(("WARN", f"name in {k} ({v!r}) has {more} name parts than {ref_key} ({ref!r}); forms must carry the full name exactly as in the passport/TIE"))
                problems += 1
            elif rel == "reordered":
                findings.append(("WARN", f"name in {k} ({v!r}) has the same parts as {ref_key} ({ref!r}) in a different order; confirm the order of surnames"))
                problems += 1
            elif rel == "different":
                findings.append(("BLOCKER", f"name in {k} ({v!r}) does not match {ref_key} ({ref!r})"))
                problems += 1
    if problems == 0:
        findings.append(("NOTE", f"name matches across {len(docs)} documents (reference: {ref_key})"))


def check_fee_and_form(app, filing, findings, m, expected_fee):
    ids, fee, form = app["ids"], app["fee"], app["form"]
    nrc = sval(fee.get("nrc"))
    if not nrc:
        findings.append(("BLOCKER", "no NRC recorded for the fee"))
    elif not NRC_RE.match(nrc):
        findings.append(("BLOCKER", f"NRC {mask(nrc, m)} is not 22 uppercase letters/digits (found {len(nrc)} chars); copy it from the receipt PDF"))
    form_nrc = sval(form.get("nrc_on_form"))
    if nrc and form_nrc and nrc != form_nrc:
        findings.append(("BLOCKER", f"NRC on the form ({mask(form_nrc, m)}) differs from the receipt ({mask(nrc, m)})"))
    elif nrc and not form_nrc:
        findings.append(("WARN", "NRC on the form not recorded; confirm it is filled and equals the receipt"))
    amt = num(fee.get("amount_eur"), "fee.amount_eur", findings)
    if amt is not None and abs(amt - expected_fee) > 0.005:
        findings.append(("WARN", f"fee amount {amt:.2f} differs from the expected renewal amount {expected_fee}; confirm the current amount and the concept (renewal, point 7)"))
    payer, nie = nie_key(fee.get("payer_nie")), nie_key(ids.get("nie"))
    rep = ask(fee, "paid_in_representation", "fee.paid_in_representation", findings, False, False)
    if payer and nie and payer != nie and not rep:
        findings.append(("BLOCKER", f"fee paid under NIE {mask(sval(fee.get('payer_nie')), m)} but the applicant is {mask(sval(ids.get('nie')), m)} and 'paid in representation' is not marked"))
    if rep:
        findings.append(("NOTE", "fee paid in representation: confirm the receipt shows the beneficiary's name and NIE correctly"))
    fdate = pdate(fee.get("date"), "fee.date", findings)
    if fdate and fdate > filing:
        findings.append(("BLOCKER", f"fee date {fdate} is after the filing date {filing}"))
    sdate = pdate(form.get("signed_date"), "form.signed_date", findings)
    if sdate and sdate > filing:
        findings.append(("BLOCKER", f"form signature date {sdate} is after the filing date {filing}; regenerate and re-sign"))
    elif sdate and (filing - sdate).days > 30:
        findings.append(("NOTE", f"form was signed {(filing - sdate).days} days before filing; fine if nothing changed, otherwise regenerate"))
    method = sval(form.get("signature_method")).lower()
    if method in ("", "none"):
        findings.append(("BLOCKER", "form is not signed (signature_method missing/none)"))
    elif method == "image":
        findings.append(("WARN", "signature is a pasted image; guides discourage it (risk of 'unreliable signature'); prefer certificate or wet ink"))
    elif method not in ("certificate", "wet_ink"):
        findings.append(("WARN", f"unknown signature_method {method!r}"))


def check_employment(app, filing, findings, threshold):
    emp = app["employment"]
    if not emp:
        findings.append(("BLOCKER", "no employment data recorded for the titular"))
        return
    if not ask(emp, "contract_signed_by_both", "employment.contract_signed_by_both", findings, False, False):
        findings.append(("BLOCKER", "contract is not confirmed as signed by both parties"))
    # employer names
    names = {k: emp.get(k) for k in ("employer_name_contract", "employer_name_payslips", "employer_name_form") if not blank(emp.get(k))}
    keys = {k: company_key(v) for k, v in names.items()}
    if len({name for name, _form in keys.values()}) > 1:
        findings.append(("WARN", f"employer name differs between documents: {names}; make the form and sede entries match the contract exactly"))
    elif len({form for _name, form in keys.values() if form}) > 1:
        findings.append(("WARN", f"employer legal form differs between documents: {names}; check which entity is the employer"))
    elif len(names) >= 2:
        findings.append(("NOTE", "employer name consistent across contract/payslips/form"))
    # salary
    gc = num(emp.get("gross_annual_contract_eur"), "employment.gross_annual_contract_eur", findings)
    raw_pay = emp.get("payslips")
    if raw_pay is not None and not isinstance(raw_pay, list):
        findings.append(("WARN", "employment.payslips must be a list of objects; ignored"))
    pay = [p for p in raw_pay if isinstance(p, dict)] if isinstance(raw_pay, list) else []
    if isinstance(raw_pay, list) and len(pay) != len(raw_pay):
        findings.append(("WARN", "employment.payslips: entries that are not objects were ignored"))
    if gc is None:
        if blank(emp.get("gross_annual_contract_eur")):
            findings.append(("WARN", "contract gross annual salary not recorded"))
    elif gc < MIN_PLAUSIBLE_ANNUAL:
        findings.append(("BLOCKER", f"employment.gross_annual_contract_eur {gc:g} is not a plausible annual figure (monthly amount or misplaced decimal?)"))
    elif gc < threshold:
        findings.append(("BLOCKER", f"contract gross annual salary {gc:,.2f} is below the threshold {threshold:,.2f}; eligibility doubtful, seek advice"))
    if pay:
        gross = []
        for i, p in enumerate(pay, 1):
            if blank(p.get("month")):
                findings.append(("WARN", f"payslip {i}: month not recorded"))
            g = num(p.get("gross_eur"), f"payslip {p.get('month') or i} gross_eur", findings)
            if g is None and blank(p.get("gross_eur")):
                findings.append(("WARN", f"payslip {p.get('month') or i}: gross_eur not recorded; left out of the annualisation"))
            elif g is not None:
                gross.append(g)
        extras = num(emp.get("annual_extras_not_in_payslips_eur"), "employment.annual_extras_not_in_payslips_eur", findings) or 0.0
        if gross:
            avg = sum(gross) / len(gross)
            annual = avg * 12 + extras
            findings.append(("NOTE", f"payslips annualise to about {annual:,.2f} (average {avg:,.2f} x 12 + extras {extras:,.2f})"))
            if annual < threshold:
                findings.append(("BLOCKER", f"annualised payslip pay {annual:,.2f} is below the threshold {threshold:,.2f}; if the salary is paid in 14 payments or includes bonuses not visible in these payslips, record them in annual_extras_not_in_payslips_eur"))
            if gc and gc > 0 and abs(annual - gc) / gc > 0.10:
                findings.append(("WARN", f"payslips annualise to {annual:,.2f} vs contract {gc:,.2f} (more than 10% apart); explain (bonus, pro-rated extras, partial month) or fix"))
        if len(pay) < 3:
            findings.append(("WARN", f"only {len(pay)} payslip(s) recorded; three consecutive recent payslips are recommended"))
        months = sorted(str(p["month"]) for p in pay if not blank(p.get("month")))
        if all(MONTH_RE.match(x) for x in months):
            idx = [int(x[:4]) * 12 + int(x[5:7]) for x in months]
            if any(b - a != 1 for a, b in zip(idx, idx[1:])):
                findings.append(("WARN", f"payslip months are not consecutive: {months}"))
            filing_idx = filing.year * 12 + filing.month
            if idx and filing_idx - idx[-1] > 2:
                findings.append(("WARN", f"latest payslip month {months[-1]} is more than two months before the filing date"))
            for month, k in zip(months, idx):
                if k > filing_idx:
                    findings.append(("WARN", f"payslip month {month} is after the filing date"))
        else:
            findings.append(("WARN", "payslip 'month' values should look like YYYY-MM"))
        provisional = [ask(p, "provisional", f"payslip {p.get('month') or i} provisional", findings, False, True)
                       for i, p in enumerate(pay, 1)]
        if any(provisional):
            findings.append(("NOTE", "at least one payslip is marked provisional; acceptable, mention it if asked"))
    else:
        findings.append(("WARN", "no payslips recorded"))
    cs = pdate(emp.get("contract_start"), "contract_start", findings)
    ce = pdate(emp.get("contract_end"), "contract_end", findings)
    if cs and cs > filing:
        findings.append(("WARN", f"contract starts on {cs}, after the filing date"))
    if ce:
        if ce < filing:
            findings.append(("BLOCKER", f"contract ended on {ce}, before the filing date"))
        elif ce < filing + timedelta(days=365):
            findings.append(("WARN", f"fixed-term contract ends on {ce} (within a year of filing); a renewal is normally for two years, check the officer's likely view and consider an extension"))
    elif blank(emp.get("contract_end")):
        findings.append(("NOTE", "contract has no end date (indefinite): leave 'Fecha fin de contrato' empty in the sede"))


def check_family(app, findings, m):
    form = app["form"]
    reg = sval(form.get("titular_registration_number"))
    if not reg:
        findings.append(("BLOCKER", "titular's application registration number is missing; file the titular first, then fill the family form"))
    elif not REG_RE.match(reg):
        findings.append(("BLOCKER", f"titular registration number {mask(reg, m)} does not look like REGAGE<yy>e<11 digits>"))
    ev = app["family_link_evidence"]
    etype = re.sub(r"[\s-]+", "_", sval(ev.get("type")).lower()) or "none"
    if etype == "none":
        findings.append(("BLOCKER", "no proof of family link recorded (marriage/birth certificate or sworn declaration)"))
    elif etype != "sworn_declaration":  # also an unknown type: a typo must not skip these checks
        if ask(ev, "foreign", "family_link_evidence.foreign", findings, False, True):
            if not ask(ev, "translated", "family_link_evidence.translated", findings, False, False):
                findings.append(("BLOCKER", "foreign-language certificate without a sworn translation"))
            if not ask(ev, "apostille_or_legalised", "family_link_evidence.apostille_or_legalised", findings, True, False):
                findings.append(("WARN", "foreign certificate has no apostille/legalisation recorded; check whether it is required for the issuing country"))
    if etype not in EVIDENCE_TYPES:
        findings.append(("WARN", f"unknown family_link_evidence.type {etype!r}; expected marriage_certificate, birth_certificate, sworn_declaration or none"))
    rep = app["representation"]
    if ask(rep, "used", "representation.used", findings, False, True):
        if not ask(rep, "designation_present", "representation.designation_present", findings, False, False):
            findings.append(("BLOCKER", "titular files for an adult relative but no designation of representative is recorded"))
        elif not ask(rep, "signed_by_both", "representation.signed_by_both", findings, False, False):
            findings.append(("BLOCKER", "designation of representative is not signed by both persons"))
        else:
            findings.append(("NOTE", "designation of representative present and signed; UGE may ask for a notarised power of attorney"))
    if ask(app, "is_minor", "is_minor", findings, False, True) and not sval(app["legal_representative"].get("name")):
        findings.append(("WARN", "minor applicant: legal representative's data not recorded"))


def check_documents_and_files(app, role, findings):
    docs = app["documents"]
    for key in REQUIRED.get(role, []):
        d = as_obj(docs.get(key))
        if not ask(d, "present", f"documents.{key}.present", findings, False, False):
            findings.append(("BLOCKER", f"required document missing: {key}"))
        elif not ask(d, "complete", f"documents.{key}.complete", findings, True, False):
            findings.append(("BLOCKER", f"required document incomplete: {key} ({d.get('note', 'see reviewer notes')})"))
    for key in RECOMMENDED.get(role, []):
        if not ask(as_obj(docs.get(key)), "present", f"documents.{key}.present", findings, False, False):
            findings.append(("NOTE", f"recommended document not included: {key}"))
    total = 0.0
    seen = set()
    raw_files = app.get("files")
    if raw_files is not None and not isinstance(raw_files, list):
        findings.append(("WARN", "files must be a list of objects; ignored"))
        raw_files = []
    for f in raw_files or []:
        if not isinstance(f, dict):
            findings.append(("WARN", "files: entries that are not objects were ignored"))
            continue
        name = sval(f.get("name"))
        size = num(f.get("size_mb"), f"file {name!r} size_mb", findings)
        if size is not None and size < 0:
            findings.append(("BLOCKER", f"file {name}: size_mb cannot be negative"))
        else:
            total += size or 0.0
        if not FILE_RE.match(name):
            findings.append(("BLOCKER", f"file name {name!r} breaks the upload rules (ASCII letters/digits/._- only, .pdf)"))
        if name.lower() in seen:
            findings.append(("WARN", f"two files are named {name!r} (names compared ignoring case); rename one"))
        seen.add(name.lower())
    if total > MAX_MB:
        findings.append(("BLOCKER", f"total upload size {total:.1f} MB exceeds {MAX_MB} MB"))
    elif total:
        findings.append(("NOTE", f"total upload size {total:.1f} MB (limit about {MAX_MB} MB)"))


def positive(raw, what, default):
    """Top-level numeric setting: absent -> default; unusable or ambiguous -> ValueError (exit 2)."""
    if blank(raw):
        return default, True
    errs = []
    value = num(raw, what, errs)
    if value is None or value <= 0:
        if errs and "ambiguous" in errs[0][1]:
            raise ValueError(errs[0][1])
        raise ValueError(f"{what} must be a positive number, got {raw!r}")
    return value, False


def run(data, today, mask_on=True):
    if not isinstance(data, dict):
        raise ValueError("the intake must be a JSON object (see assets/intake-template.json)")
    apps = data.get("applications")
    if not isinstance(apps, list) or not apps or not all(isinstance(a, dict) for a in apps):
        raise ValueError("'applications' must be a non-empty list of objects")
    threshold, thr_default = positive(data.get("threshold_eur"), "threshold_eur", DEFAULT_THRESHOLD)
    if threshold < MIN_PLAUSIBLE_ANNUAL:
        raise ValueError(f"threshold_eur {threshold:g} is not a plausible annual salary threshold")
    expected_fee, fee_default = positive(data.get("expected_fee_eur"), "expected_fee_eur", DEFAULT_FEE)
    global_notes = []
    if thr_default:
        global_notes.append(("NOTE", f"salary threshold defaulted to {DEFAULT_THRESHOLD:,.2f} (2026 Blue Card reference); confirm the current figure on the UGE page"))
    elif abs(threshold - DEFAULT_THRESHOLD) > 0.005:
        global_notes.append(("NOTE", f"salary threshold in use: {threshold:,.2f} (from the intake; confirm it is the current figure)"))
    if fee_default:
        global_notes.append(("NOTE", f"fee defaulted to {DEFAULT_FEE} (renewal, seen Dec 2026); confirm on the fee form"))
    raw_filing = data.get("filing_date")
    filing = pdate(raw_filing, "filing_date")
    if filing is None:
        filing = today
        if blank(raw_filing):
            global_notes.append(("NOTE", f"filing_date not set; using today ({today})"))
        else:
            global_notes.append(("WARN", f"filing_date {raw_filing!r} not understood; using today ({today})"))
    nrcs = {}
    out = []
    used_labels = set()
    for i, raw in enumerate(apps):
        app = dict(raw)
        for sec in SECTIONS:
            app[sec] = as_obj(app.get(sec))
        role = app.get("role", "titular")
        if not isinstance(role, str):
            role = str(role)
        label = sval(app.get("label")) or f"{role}-{i + 1}"
        base, n = label, 2
        while label in used_labels:
            label, n = f"{base}-{n}", n + 1
        used_labels.add(label)
        f = []
        if role not in ("titular", "family"):
            f.append(("BLOCKER", f"role must be 'titular' or 'family', got {role!r}"))
        check_window(app, filing, f)
        check_passport(app, filing, f)
        check_names(app, f)
        check_fee_and_form(app, filing, f, mask_on, expected_fee)
        if role == "titular":
            check_employment(app, filing, f, threshold)
        else:
            check_family(app, f, mask_on)
        check_documents_and_files(app, role, f)
        nrc = sval(app["fee"].get("nrc"))
        if nrc:
            nrcs.setdefault(nrc, []).append(i)
        out.append((label, f))
    for nrc, idxs in nrcs.items():
        if len(idxs) > 1:
            labels = ", ".join(out[i][0] for i in idxs)
            for i in idxs:
                out[i][1].append(("BLOCKER", f"NRC {mask(nrc, mask_on)} is used by more than one application ({labels}); each application needs its own payment"))
    return global_notes, out


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # never die on a legacy console encoding
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(errors="backslashreplace")
            except Exception:
                pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("intake")
    ap.add_argument("--today", help="override today's date (YYYY-MM-DD)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-mask", action="store_true", help="show identifiers in full")
    args = ap.parse_args(argv)
    try:
        with open(args.intake, encoding="utf-8-sig") as fh:
            data = json.load(fh)
        today = parse_date(args.today) if args.today else date.today()
        notes, results = run(data, today, not args.no_mask)
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    blockers = sum(1 for _, f in results for s, _m in f if s == "BLOCKER")
    if args.json:
        payload = {"blockers": blockers,
                   "global": [{"severity": s, "message": m} for s, m in notes],
                   "applications": [{"label": lab, "findings": [{"severity": s, "message": m}
                                    for s, m in sorted(f, key=lambda x: SEV_ORDER[x[0]])]} for lab, f in results]}
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        for s, m in notes:
            print(f"[{s}] {m}")
        for lab, f in results:
            print(f"\n=== {lab} ===")
            for s, m in sorted(f, key=lambda x: SEV_ORDER[x[0]]):
                print(f"[{s}] {m}")
        verdict = "STOP/fix first" if blockers else "no mechanical blockers"
        print(f"\n{blockers} BLOCKER(s): {verdict}. Mechanical checks only: finish the review in references/pre-submission-review.md.")
    return 1 if blockers else 0


if __name__ == "__main__":
    sys.exit(main())
