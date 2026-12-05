# Scenarios and triage

Labels used across the references: **[Official]** = stated on a ministry page
(see `sources.md`); **[Guide]** = from community/HR/lawyer guides, consistent
across sources but not on a ministry page; **[Observed]** = seen on the live
sede during a real filing in Dec 2026 — screens change, so treat as "expect
this, but trust the screen".

## 1. Triage questions

Ask these in as few messages as possible; read the answers from documents
where you can instead of asking.

| Question | Why it matters | Where to read it |
|---|---|---|
| Who is renewing? Titular, spouse, children, other | Decides forms (MI-T / MI-F), fees (one per application), documents | Person |
| Blue Card or HQP-national? | Different "Tipo de autorización" in the sede; salary threshold nuances | Current resolution or TIE ("Tarjeta azul-UE" vs "profesional altamente cualificado") |
| Expiry date of each TIE | Filing window (60 days before … 90 days after) | TIE, resolution |
| Same employer, same job as in the current permit? | A change is not a plain renewal | Person + contract vs resolution |
| Does the titular have a digital certificate (FNMT/DNIe) or Cl@ve? | The sede requires electronic identification and signature | Person |
| Does each *adult* family member have their own certificate? | If not, titular files for them with a designation of representative | Person |
| Minor children? | Parent files and signs as legal representative; no certificate needed [Guide] | Person |
| Does the employer's HR/immigration provider file, or the person? | Who holds the certificate; who gets notifications | Person |
| Anything unusual: long stays abroad, gaps in employment, previous refusal, criminal record, changed marital status | Out-of-scope triggers | Person |

## 2. Scenario table: sede selections

Observed/guide values; the dropdown wording can change. Always compare with
the screen.

| Scenario | Solicitante | Tipo | Subtipo (de solicitud) | Tipo de autorización | Subtipo de autorización |
|---|---|---|---|---|---|
| Blue Card holder renews | TITULAR | RENOVACIÓN | Titular de autorización de residencia en movilidad internacional | Profesional altamente cualificado Tarjeta Azul UE [Observed] | none shown [Observed] |
| HQP-national holder renews | TITULAR | RENOVACIÓN | Titular de autorización de residencia en movilidad internacional | Profesional altamente cualificado (nacional) [Guide] | Graduados/Postgraduados/Especialistas [Guide] |
| Family of a Blue Card holder | FAMILIAR | RENOVACIÓN | Titular de autorización de residencia como familiar en movilidad internacional | Familiar de profesional altamente cualificado Tarjeta Azul UE [Observed] | none shown [Observed]; parentesco CÓNYUGE etc. |
| Family of an HQP-national holder | FAMILIAR | RENOVACIÓN | same as above | Familiar de profesional altamente cualificado [Guide] | company-size category, e.g. "+250 trabajadores en plantilla" [Guide] |

Notes:
- The "Subtipo" of the request is about the kind of permit held (Ley 14/2013
  "movilidad internacional" regime), not about whether the person moved from
  another EU state. Do not read extra meaning into the word "movilidad".
- Fields differ by path. On the HQP-national path guides report extra fields
  (annual gross salary, occupation type/subtype/code taken from the previous
  resolution; occupations follow the CNO-2011 classification, not the CNAE
  activity code); on the Blue Card path none appeared [Observed]. Fill
  whatever the screen shows; do not skip a field because a guide did not
  mention it.
- The family form asks for the titular's data and the titular's application
  registration number (`REGAGE…`). File the titular first.

## 3. Who files and who needs what

| Applicant | Identification/signature in sede | Notes |
|---|---|---|
| Titular, own certificate | Titular's certificate | Standard path |
| Adult family member with own certificate | Their own certificate | They can file themselves |
| Adult family member without certificate | Titular files on their behalf; attach the **designación de representante** signed by both [Guide] | UGE may ask for a notarised power of attorney instead [Guide]; see `forms-and-signatures.md` |
| Minor child | Parent/legal guardian files; fill "Representante legal" fields [Guide] | No certificate or representation form needed for the minor [Guide] |
| Employer files for the titular | Company's representative certificate | Person still needs consistent data; notification routing differs |

Cl@ve Permanente is reported to work for login and payment in some guides
[Guide]; the application is *signed* with a certificate in the sede flow
[Observed]. Say "check at the login screen what is accepted" rather than
promising.

## 4. Edge cases (state the limits honestly)

- **Unmarried partner**: guides say a Spanish *pareja de hecho* certificate is
  needed instead of a marriage certificate; not verified in detail [Guide].
  Recommend checking the UGE document list or asking a lawyer.
- **Adult dependent child**: dependency must be proven; requirements are not
  covered by the guides in this skill. Do not improvise: point to the UGE
  family documents page and professional advice.
- **Permit already expired**: within 90 days after expiry the filing is still
  accepted [Official], with possible sanction proceedings; beyond that, out of
  scope.
- **Change of employer / new contract**: not a plain renewal. If the contract
  differs from the one behind the current permit, ask exactly what changed
  and recommend professional advice before filing.
- **Salary below threshold or unclear** (variable pay, 14 payments, partial
  year): compute carefully (`pre-submission-review.md` A3); if still below or
  borderline, stop.
- **Previous requerimiento/refusal on this file**: treat as a legal matter.
- **Two or more family members**: each has their own application, fee, NRC,
  forms and registration number.
- **Names originally written in a non-Latin alphabet**: the transliteration
  must follow the identity documents; see consistency rules in
  `pre-submission-review.md`.
