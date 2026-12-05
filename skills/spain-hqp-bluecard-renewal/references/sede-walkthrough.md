# Filing in the sede (titular and family)

Source tags: **[Official]**, **[Guide]**, **[Observed]** (live screens, Dec
2026). The sede changes without notice: if a screen differs from this text,
trust the screen, tell the person what changed, and continue with the intent
of the step. Ask for a screenshot after each section on the first filing.

## 0. Before opening the sede

- Desktop browser; certificate installed (test it); Autofirma installed if
  the sede asks for it; stable connection; 45–60 minutes free.
- All final PDFs in one folder with final names; total size per application
  within the limit.
- The intake sheet open: names, NIE, passport, address, employer data, NRC,
  contract data.
- Know your target: the titular first. A family form needs the titular's
  registration number.

## 1. Start

1. Open the Ministry's "Presentación de solicitudes de autorización de
   residencia" page (see `sources.md`) → "Accede al Procedimiento".
2. Choose the first menu entry, "Alta de solicitudes, subsanaciones,
   aportaciones documentales, recursos y comunicaciones de variación de
   situación" (guides shorten it to "Alta Solicitud").
3. Identify with the certificate (or the method the screen offers).
4. Choose "Solicitud (Inicial, Renovada o Prorrogada)".

[Guide, Observed]. The form rebuilds itself as you pick values and validates
on submit, so changing an early dropdown can erase later answers: choose the
request type fields first and re-check everything after any change.

## 2. Request type

Titular: Solicitante **TITULAR**, Tipo **RENOVACIÓN**, Subtipo "Titular de
autorización de residencia en movilidad internacional".
Family: Solicitante **FAMILIAR**, Tipo **RENOVACIÓN**, Subtipo "…como familiar
en movilidad internacional".
Then "Solicitud de autorización de residencia": Tipo de autorización per
`scenarios.md` §2.

## 3. Person expressly authorised to file

The contact data of whoever is filing (the titular if the titular files).
For a relative's application filed by the titular, these are the titular's
data.

## 4. Reference number (fee)

Enter the **NRC** from *this* application's receipt. One NRC per application.

## 5. Applicant data ("Datos del extranjero" / "Datos del solicitante")

Same as the form, character by character. Observed validation rules:

- Several address sub-fields accept **letters only**: "Domicilio" and "Letra"
  rejected apostrophes and digits. Write the street name without the
  apostrophe (e.g. `EXEMPLE` instead of `D'EXEMPLE`), leave "Letra" **empty**
  if the address has none, and put floor/door in "Piso" (e.g. `PISO 02`), with
  staircase in "Escalera". Select "Tipo de vía" (e.g. CALLE) and the postcode
  [Observed].
- Fields that look inactive may be locked to the certificate (NIF). Never
  unlock by editing the page.
- Accents may be rejected in some fields; use plain capitals if so.
- If a mandatory field has no counterpart (for example a second surname),
  stop and apply the workaround rules in `fee-790-038.md` and the ground
  rules in `SKILL.md`.

## 6. Employer block ("Datos de la empresa/entidad en España") — titular only

Company legal name and NIF as in the contract (without punctuation if the
field rejects it, e.g. `COMPANY NAME SAU`); address and contact from the
contract/payslips. "Fecha fin de contrato" stays empty for an indefinite
contract. Some paths ask for annual gross salary and occupation
type/subtype/code; others do not (none appeared on the Blue Card path)
[Observed]. If asked: salary as in the contract; occupation code from the
previous resolution (the first digit = type, first two/three = subtype)
[Guide]. Occupations are classified by CNO-2011; CNAE is the code of the
company's activity, so check which of the two the field asks for.

## 7. Family block ("Datos del familiar que da derecho") — family only

The titular's NIE, name, and the titular's **application registration number**
(`REGAGE…`), plus the relationship (e.g. CÓNYUGE). For a minor, the
"Representante legal" fields carry the parent's data.

## 8. Electronic notifications ("Notificaciones electrónicas por comparecencia")

Enter the data of the person who will actually read the notifications
(normally the titular, even for a family member's file filed by the titular),
a reachable email and phone, and tick "Estoy de acuerdo". Tell the person that
this channel is the official one and must be watched (see `after-filing.md`).

## 9. Documents

Upload each file to its slot ("Obligatorio documento" marks required slots);
put the rest under "Otra documentación". After each upload confirm the file
name and size listed. Slot names in `document-checklists.md` §3.

## 10. Save and sign the summary

"Guardar" generates a summary PDF (called `ficheroFirma…pdf`) and a signing
prompt (Autofirma/certificate). **Before signing**, have the person send the
summary PDF to you, and check:

- Names, NIE, passport number, address, company block, request type.
- The NRC.
- The list of attached documents and their **hashes** (first characters of a
  SHA-256 per file). Compute your own for the files you reviewed:
  `sha256sum file.pdf` (or `scripts/pdf_probe.py --hash file.pdf`) and compare
  the leading characters. A mismatch means the sede holds a different version
  (often an older dated form) than the one reviewed.
- That the summary matches the intake. If a block (for example the address) is
  blank in the printout even though the screen showed it, note it; one family
  printout lacked the address block even after re-entry [Observed], but do
  not sign if the data page of the sede itself is wrong or empty.

Downloading the summary more than once creates duplicates with `_1`, `_2`
suffixes; the content is the same unless data changed: compare them.

## 11. Result

After signing, a success screen shows the **registration number**
(`REGAGE` + two-digit year + `e` + 11 digits, e.g. `REGAGE26e00000000000`)
with date and time [Observed]. Download both:

- `acuseSolicitudREGAGE….pdf` (acknowledgement of receipt)
- `firmaSolicitudREGAGE….pdf` (signed application)

Send them for verification (Phase 8): right person, procedure, date, number,
documents listed. Save them together with the receipts in a folder that is
backed up.

## 12. Status lookup

Via "Consultar Estado Solicitud y Acuses de Recibo" in the same procedure
[Guide]. Same login. Re-download acuses there if lost.

## 13. Family filings in the same sitting

Repeat sections 1–11 with the family selections. Use the titular's
registration number. Pay and file one family member at a time, verify each
acknowledgement, then continue.

## When something goes wrong

| Symptom | First response |
|---|---|
| Validation error naming a field | Read it literally; fix that field (see address rules above); do not retry blindly more than twice |
| Session expires / blank page | Log in again; check whether the draft exists in the status area before starting a new one; never create a duplicate filing without checking |
| Upload rejected | Size, name characters, or password protection; recompress/rename |
| Certificate not recognised | Browser, Autofirma, certificate validity; try another browser; do not use someone else's certificate |
| Filed with an error (wrong NRC, wrong name) | Do not file a second application. Note the registration number, see `after-filing.md` (adding documentation/correcting), and consider professional advice |
