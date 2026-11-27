# Dataset: original sources and cleaning

## Original source material (`source_pages/`)

All pages were accessed on 13 November 2026. The full list with URLs is in `clean/sources.csv`.

| Authority | Pages | Saved as |
|---|---|---|
| ICT Administration (ictadministration.gov.pk, cfc-ict.gov.pk) | services list, domicile (x2), birth, death, marriage, divorce, International Driving Permit, vehicle registration, vehicle transfer | `ict_*.html`, `cfc_domicile_info.html` |
| DGI&P (dgip.gov.pk) | General requirements for passport (requirements, validity, e-passport fees, offices) | `dgip_ordinary-passport.html` |
| NADRA (nadra.gov.pk) | new CNIC, CNIC renewal, CRC / Juvenile Card, FRC, fee structure | `nadra_pages.txt` (the site blocks automated downloads, so the text was copied from a browser) |
| Islamabad Police (islamabadpolice.gov.pk) | character certificate (with the 11 Police Khidmat Markaz), general verification, tenant, servant, lost report, ITP news of 18 Oct 2026 | `police_*.html` |
| Islamabad Traffic Police (Internet Archive copies) | learner permit, motorcycle/car licence, renewal and duplicate, fee table 2024 | `itp_archived_*.html`, `itp_archived_img_*` (Urdu images), `itp_archived_translation.txt` (our transcription and translation) |

## Cleaned dataset (`clean/`)

| File | Rows | One row per |
|---|---|---|
| `services.csv` | 26 | service: category, authority, fees, processing days, age limits, Islamabad-address rule, validity, sources |
| `requirements.csv` | 86 | (service, document) requirement, mandatory or if_applicable, with the wording from the page |
| `documents.csv` | 67 | document type: category, issuing service, the groups it counts as |
| `offices.csv` | 21 | service point: category, operator, area, address or URL, hours, 24/7 flag, phone |
| `service_offices.csv` | 69 | (service, service point) pair |
| `authorities.csv` | 8 | authority and the authority it is part of |
| `areas.csv` | 18 | sector or locality of Islamabad |
| `citizens.csv` | 10 | synthetic citizen profile (clearly labelled synthetic) |
| `sources.csv` | 26 | official page: title, URL, access date, kind, saved copy |
| `aliases.csv` | 124 | everyday name people use for a service, document, authority or office (becomes `skos:altLabel`) |

## Cleaning and transformation (summary)

1. Every fact was taken from a saved official page and linked to its source ID.
2. Fees: integers in PKR. Ranges keep the lowest value as the normal fee and the highest as the maximum fee; "free" is 0; unpublished fees are left empty and never guessed.
3. Durations in days (4 weeks = 28); ages as integers (a CRC is for under 18, so maximum age 17).
4. Requirements split into mandatory and conditional ("in case of", "if") using the page wording.
5. "Either/or" lists became document groups linked with `countsAs` (one group per service-specific list).
6. Each document is linked to its main issuing service only; renewals and duplicates use `renews`.
7. Conflicts and errors on official pages were recorded, not silently fixed (see the report, section 1.3).
8. `RDF_Knowledge_Graph/build_kg.py` checks every cross-reference and converts the tables to RDF/Turtle.
9. The wording of each requirement on the official page (`requirements.csv`, column `note`) is kept as an OWL 2 axiom annotation (`owl:Axiom` with `rdfs:comment`) on the `requiresDocument` triple, so the application can quote it.
