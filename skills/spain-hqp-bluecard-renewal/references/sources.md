# Sources, volatile values and re-verification

Last full verification of this reference set: **2026-12**. The Ministry's pages
carry their own "last updated" dates; if the date on a page is later than this
file's verification date, re-read it before relying on this skill for that
topic.

## Official sources (primary)

| Topic | Page / instrument |
|---|---|
| Renewal sheet (requirements, documents, window, effects) | Ministerio de Inclusión, Seguridad Social y Migraciones, Migraciones: "Hoja 67 – Renovación de la autorización de residencia temporal y trabajo de profesionales altamente cualificados" (`inclusion.gob.es` → Migraciones → hojas informativas) |
| Initial HQP sheet (conditions of original grant) | "Hoja 66 – Autorización inicial de residencia y trabajo de profesionales altamente cualificados" |
| UGE-CE: authorisations, requirements, document guidance, salary threshold links | `inclusion.gob.es/web/unidadgrandesempresas/` (pages "Autorizaciones y requisitos", "Solicitudes", "Otra información de interés") |
| Request models MI-T / MI-F | Ministry page "Modelos de solicitudes de la Ley 14/2013" (`inclusion.gob.es/web/migraciones/modelos-de-solicitudes-de-la-ley-14/2013`) |
| Filing | Electronic sede, "Presentación de solicitudes de autorización de residencia" (`sede.inclusion.gob.es`; filing application served from `expinterweb.inclusion.gob.es`) |
| Fee 790-038 | Sede page "Tasa 038" (`sede.inclusion.gob.es/tramites/tasa-038/`); electronic-payment procedure: Resolución de 25 de mayo de 2022 de la Subsecretaría (BOE-A-2022-9028); amounts: Orden ESS/1571/2014 (BOE-A-2014-9064), updated each year by the budget laws |
| TIE fee and appointments | Police sede (`sede.policia.gob.es`, "Tasa 790-012") and the police appointment system |
| Law | Ley 14/2013, de 27 de septiembre, de apoyo a los emprendedores y su internacionalización (arts. 61, 62, 71, 71 bis; art. 71.3 renewal window; art. 76 procedure: 20-day resolution, positive silence, effect of filing) |
| Regulation | Real Decreto 1155/2024 (new Reglamento de extranjería, in force since 20 May 2025); Blue Card and HQP are regulated by Ley 14/2013 rather than the Reglamento |
| Salary threshold | Orden PJC/44/2026, de 27 de enero (BOE-A-2026-2142): sets the Blue Card threshold as a formula (1,4 × the INE average gross annual salary; coefficient 0,8 in two cases), no euro amounts. The euro figures are in the UGE note "Actualización del umbral salarial" (June 2026) |
| Skill format | Agent Skills specification, `agentskills.io/specification` |

## Volatile values (check before use)

| Item | Value last seen | Where to confirm |
|---|---|---|
| Fee 790-038, renewal | 78,67 € (read on the live form, Dec 2026) | The fee form |
| Fee 790-012, TIE for a renewed permit | 19,30 € (secondary sources, 2026) | Police sede form |
| Blue Card salary threshold 2026 | 41 356,36 € gross per year (1,4 × the INE average of 29 540,26 € published on 28 May 2026); reduced figure 33 085,09 € (coefficient 0,8: certain shortage occupations in CNO-2011 groups 1–2, or a qualification obtained in the last 3 years). Figures from the UGE note of June 2026; they change when INE publishes a new survey | UGE note "Umbral salarial" and Orden PJC/44/2026 |
| Threshold for national HQP | The UGE note of June 2026 states a single threshold of 41 356,36 € and no reduced figure. This is UGE's administrative position: the Orden and art. 71 bis of the law set a threshold only for the Blue Card | UGE page / note |
| Filing window | 60 days before … 90 days after expiry [Official: Ley 14/2013 arts. 71.3 and 76.3; "días naturales" per Hoja 67] | Hoja 67 |
| Resolution time | 20 days, positive silence [Official: art. 76.1]; neither the law nor Hoja 67 says working or calendar days, so the default rule applies (working days, Ley 39/2015 art. 30.2) | Hoja 67 |
| Upload size limit | About 24 MB per application [Guide] | Upload screen |
| Sede field names and options | See `sede-walkthrough.md` | The screen |

## Secondary sources used for [Guide] statements

Law-firm and relocation guides (for example articles on Blue Card renewal,
HQP permits and MI-F), a Barcelona city-council page on TIE forms, university
international-office fingerprint guides, and a community HR guide to HQP renewal.
They agree with each other on the points tagged [Guide] but are not
authoritative. If a [Guide] statement matters to a decision (a document the
person cannot get, a deadline), verify it on the ministry page or ask the
office.

## Re-verification routine (do this when asked for the latest, or when something looks off)

1. Open Hoja 67 and the UGE "Autorizaciones y requisitos" and "Solicitudes"
   pages; note "last updated" dates.
2. Open the 038 fee page and read the renewal amount.
3. Open the models page: confirm MI-T and MI-F are still the current names and
   download fresh copies.
4. Check the Orden/Note with the salary threshold.
5. Update the tables above; set `last_verified` in `SKILL.md` metadata.

## Reporting changes

If a person finds a step that no longer matches (new screen, new document),
tell them to correct the reference and share it (issue or pull request in the
repository where this skill is published), without including any personal data
or real identifiers.
