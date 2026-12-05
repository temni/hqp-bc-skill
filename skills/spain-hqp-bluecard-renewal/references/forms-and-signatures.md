# Forms (MI-T, MI-F, designation of representative) and signatures

Always download the **current** form from the Ministry's page of Ley 14/2013
request models (see `sources.md`); old copies circulate in chats and mailboxes
and some are outdated. Check the version string/date in the footer.

## MI-T (titular)

One generic form "Movilidad Internacional – Titular". For a renewal:

- Tick the box for the permit type the person *holds* (Blue Card vs HQP vs
  others). Tick renewal, not initial.
- Applicant data exactly as on the TIE/passport: surnames, given name, sex,
  date and place of birth, nationality, civil status, parents' names (if
  asked), passport number and expiry, NIE, address (street, number,
  floor/door, postcode, municipality, province), phone, email.
- Spanish for toponyms, nationality and civil status (e.g. "ARGENTINA",
  "BARCELONA", "CASADO/A") [Guide].
- Company block: legal name and NIF exactly as in the contract and payslips.
- Fee block: the **NRC** from the receipt.
- Date and place of signature; signature.

## MI-F (family)

- Tick the box matching the **titular's** permit; for example, a Blue Card
  titular → the Blue Card family box, not "highly qualified professional"
  merely because the TIE looks similar.
- Family member's data as above; relationship (e.g. spouse).
- Block for the person who gives the right (the titular): NIE, name, and the
  **registration number of the titular's application** (`REGAGE…`), available
  only after the titular has filed. Therefore file the titular first, fill the
  MI-F afterwards (dated on or before the day the family application itself is
  filed).
- The NRC of this family member's own fee.
- Minors: the parent fills the legal-representative block and signs.

## Designation of representative (when the titular files for an adult relative)

The official form "Designación de representante" (cited with RD 240/2007 and
RD 557/2011) identifies the represented person and the representative, names
the procedure ("renewal of residence authorisation as a family member in
international mobility") and is signed by both. Notes [Guide]:
- A plain signed designation is usually accepted; UGE may ask for a notarised
  power of attorney, so keep the person reachable.
- The date and the procedure wording must be coherent with the MI-F.
- Upload it with the family application (usually "Otra documentación").
- The form is not listed on the UGE-CE pages. The routes the sede itself
  documents are an electronic power of attorney in the Registro Electrónico de
  Apoderamientos (REAP) and "Cambiar Representante" inside the filing
  application; mention them when the person can use them or when UGE does not
  accept the plain designation.

## Filling the PDFs

- Fill in a PDF editor or programmatically. If you use a script
  (`scripts/pdf_probe.py --fields file.pdf` lists the field names and their
  current values, which are personal data), check the result by **rendering to
  an image** (`pdftoppm -r 80 -png`) because a viewer may show stale
  appearances; flatten (draw the text onto the page and drop the form layer)
  if one viewer shows different values than another.
- Use the "Check" boxes as the form defines them; do not leave stray ticks.
- Dates: `dd/mm/yyyy`; if the form has day/month/year boxes, the month may be
  written in words (e.g. "DICIEMBRE").
- Keep one canonical name and email spelling per person across all forms.
- If the filing date changes, **regenerate and re-sign** with the new date;
  never edit a signed PDF.

## Signing

Preferred, in order:
1. **Electronic signature with a certificate** (e.g. in Adobe Reader or
   Autofirma) — unambiguous, and the PDF keeps its text layer because nothing
   has to be printed and scanned.
2. **Wet-ink signature** on the printed form, scanned in colour at modest
   resolution.
3. **A pasted picture of a signature** is discouraged: guides warn it can be
   treated as an unreliable signature and refused [Guide]. If a person already
   used it, do not alarm them; note that the sede also has its own
   electronic-signature step on the generated application summary, and advise
   them to keep the original for the case that the office asks for a re-signed
   form. Offer to redo it properly if time allows.

Who signs: the applicant. Adult dependants sign for themselves (with their own
certificate, or by hand). A parent signs for minors. A representative does not
sign the form on the applicant's behalf.

## After filling: verification list

- Every field has the intended value (compare with the intake).
- Boxes/ticks as intended; no cut text in narrow fields (shrink font or
  abbreviate legally accepted words, e.g. "ESC." for escalera).
- NRC equals the receipt.
- Signature present, inside its box; date is not after the filing day.
- File name follows `document-checklists.md` §0 and is final.
