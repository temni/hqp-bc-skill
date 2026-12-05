# Pre-submission review (the gate)

Run this after documents, fee and forms exist and **before** anything is
uploaded. The aim is to find, while it is cheap, everything a case officer
would notice. Work through sections A–F, then write the report
(`assets/review-report-template.md`).

Severity words:

- **BLOCKER** — will probably cause a refusal or a *requerimiento*, or makes the
  filing invalid. Fix before filing.
- **WARN** — probable error or something an officer is likely to question.
  Fix if possible; otherwise prepare an explanation.
- **NOTE** — worth knowing; no action needed.

Verdict: **GO** (no blockers, warns understood), **GO after fixes** (blockers
that are quick to fix), **STOP** (an eligibility condition fails or is
unclear; seek professional advice).

For every finding quote the evidence: file, page, value A vs value B.

## A. Eligibility re-check (renewal = conditions still hold)

| # | Check | How | Fails if |
|---|---|---|---|
| A1 | **Window**: filing date between 60 days before and 90 days after expiry | `scripts/renewal_window.py` | Before the window opens → wait (premature). More than 90 days after expiry → STOP |
| A2 | **Same employer and job** as behind the current permit | Compare current resolution, contract, payslips | Different employer, role or contract type → STOP (not a plain renewal) |
| A3 | **Salary at or above the current threshold** | Annualise: take the contract's gross annual figure; cross-check with payslips = sum of all annual payments, including extra payments and pro-rated extras (monthly pro-rated pay × 12; otherwise 12 payslip months + each extra payment). Compare with the threshold in `sources.md` (volatile: confirm on the UGE page) | Either figure below threshold → STOP. A gap above ~10 % between contract and payslips → WARN and ask why (bonus? pro-rating?) |
| A4 | **Contract in force** and covering continuity | Start date, term; indefinite is simplest; a fixed term should cover a meaningful part of the new period | Expired or ending very soon without extension → WARN/BLOCKER |
| A5 | **Qualification** still evidenced | Degree level/duration or experience evidence per permit type | Evidence missing or contradicted by the contract → WARN (add degree + sworn translation) |
| A6 | **Social-security cover** | Payslip shows contributions; employer registered | No contributions visible → WARN |
| A7 | **Passport valid** at filing | Expiry date | Expired → BLOCKER; expiring within about 6 months → WARN (renewal of passport may be needed before the TIE is issued) |
| A8 | **Family**: link evidence matches, same titular permit type | Names, dates, box ticked on MI-F | Mismatch → BLOCKER |
| A9 | **Fee paid** per application | Receipts, NRCs unique | Missing or shared NRC → BLOCKER |
| A10 | **Nothing unusual**: refusals, sanctions, long stays abroad, criminal record | Ask | Any yes → STOP and advise a lawyer |

## B. Per-document quality (read the actual pages)

Passport: all pages incl. blank; data page legible; expiry; number; surname
and given names exactly as printed.
TIE: both sides; NIE; expiry; type; no cut-off edges.
Resolution: reference/expediente number; permit type; validity dates; names.
Contract: both signatures present (or e-signature completion certificate);
employer legal name and NIF; position; start date; term; salary clause;
working hours; place of work; attached clauses; clerical errors (education,
job title, salary, dates, name spelling).
Payslips: three consecutive months ending just before filing; employer and
employee match contract; gross pay; social-security lines; mark "provisional"
ones.
Fee receipt: payer NIE; applicant/beneficiary; concept (renewal, point 7);
amount; date and time; **NRC with 22 characters**; one receipt per
application; PDF not screenshot-cropped.
Degree/marriage/birth: original + sworn translation present; apostille where
needed; translator's stamp/signature; names and dates equal to the passport.
Padrón: issue date recent; address equal to the forms; person's full name.
Designation form: both parties identified; signed by both; date.

How: render pages to images and look (`pdftoppm -r 80 -png file.pdf out`),
and extract text with `scripts/pdf_probe.py` to compare numbers. A scan with
no text layer is fine, but you must read it visually.

## C. Cross-document consistency matrix

Fill one row per fact and compare across every document that shows it.
Mismatches are the most common cause of avoidable requerimientos.

| Fact | Compare across |
|---|---|
| Full name (spelling and order of surnames) | Passport, TIE, resolution, contract, payslips, forms, fee receipt, sede entries |
| Transliteration variants (e.g. "-ii" vs "-iy", "y" vs "i", "ch" vs "ts") | Same set. Choose the spelling printed in the **passport/TIE** for forms; where documents differ, note it. Email addresses and addresses may keep their own spelling |
| Passport number | Passport, TIE, forms, designation |
| NIE / TIE number | TIE, resolution, receipt, forms, designation |
| Date and place of birth, nationality | Passport, TIE, forms, marriage/birth certificate |
| Home address and postcode | Padrón, forms, sede, designation, contract |
| Employer legal name, NIF | Contract, payslips, forms, sede company block |
| Gross salary | Contract, payslips, any sede salary field |
| Position / occupation | Contract, resolution, sede fields |
| Dates: TIE expiry vs window; signature dates; payslip months vs filing date | All |
| NRC | Receipt vs the number typed into the form vs the sede field |
| Titular registration number (family form) | Titular's *acuse* vs MI-F |
| Marriage/birth details | Certificate vs passports vs MI-F |

## D. Form checks (MI-T / MI-F PDFs)

- Latest official version; all mandatory fields filled; text in Spanish
  (toponyms, nationality, civil status).
- Correct checkbox for permit type, renewal, and relationship; no stray ticks.
- NRC typed exactly; amount/date consistent with the receipt.
- Signature date equals or precedes the filing day; if the filing day moves,
  regenerate the form with the new date rather than leaving an older date
  unexplained. A date that is *after* filing is a BLOCKER.
- Signature: certificate-based or hand-signed; a pasted picture of a
  signature is risky and discouraged [Guide]. Check the signature is inside
  its box and legible.
- The visible page matches the stored form values (open the output in a
  second viewer, or render to image).
- Printouts of some templates omit sections (for example a missing address
  block on a generated family-form PDF). If a section is blank, do not
  assume it is lost; check what the *sede* shows and what the signed
  summary contains [Observed].

## E. Packaging checks

Run `scripts/pdf_probe.py` over the upload folder: all PDFs, names within the
rules, total size within limit, text layer present or consciously scanned,
pages count plausible (passport complete), duplicates absent. Confirm each
upload slot has the right file, and that the **signed form** is the final
dated version, not an older draft.

## F. Red flags that deserve a pause

- Any new name spelling the person has not used before.
- A contract signed *after* the current permit expired, or with a different
  start date than the payslips imply.
- A payslip for a month in which the person was abroad on unpaid leave.
- A receipt paid in the name of someone else without a representation flag.
- A fee receipt older than the form's date by weeks (fine, but confirm the
  concept is renewal and the amount is current).
- Someone suggests "just editing the page" or "just typing a dash" to get
  past a validation — explain the risk and the proper alternative first.

## G. Report

Use `assets/review-report-template.md`. Keep it short enough to act on:
verdict, blockers with exact fixes, warnings, what you could not verify,
and the next step. Mask identifiers (last 3 characters).
