# Study 66 protocol: do generic drug labels carry the boxed warning of the reference label?

Status: DRAFT for freeze. Written 18 December 2026 by an AI assistant. Nothing here is registered or timestamped yet. The main sample has not been analysed (see section 11 for exactly what was looked at).

## 1. Question

For US prescription drugs whose reference (brand) label carries a boxed warning, does every current generic label of the same ingredient, dosage form and route carry it too?

## 2. Prior work (searched 17-18 December 2026; repeat on the day of freezing)

Searched: PubMed (several queries), Consensus, web search, bioRxiv/medRxiv via web search, and OSF (search API, registrations, projects and preprints). Scholar, Embase and OpenAlex were not searched.

| Source | What it did | Why it does not answer this question |
|---|---|---|
| Duke et al., Pharmacoepidemiol Drug Saf 2013, PMID 23042584, doi 10.1002/pds.3351 | 9,105 DailyMed labels (2010); counted adverse reactions in two sections; 68% of multi-maker drugs differed | Not boxed warnings; counts of listed reactions, not presence of a box; 2010 data |
| Thoenes et al., Drugs Real World Outcomes 2020 (identifier to be resolved) | 31 UK drugs; originator vs generic SmPCs, all safety sections | UK, 31 drugs, no boxed-warning focus |
| First Databank poster, 2012 (the "database-vendor poster"); read in full on 18 December | All DailyMed SPLs on 3 July 2012: 35% of approved human prescription SPLs had a valid boxed warning, 3% an invalid one; 617 of 1,621 ingredients (38%) had a box | No brand-versus-generic comparison. It does show that the boxed-warning section code is also used for text that is not a warning, which this study had to handle |
| OSF registration osf.io/vfk84 (23 Nov 2026) | Time for US generic capecitabine ANDAs to adopt one boxed-warning change (Oct 2025) | One drug, one change, days-to-update. Related timing question; cite and distinguish |
| Zenodo dataset doi 10.5281/zenodo.25049643 (10 Dec 2026; data and code only, no paper found) | Time from FDA Drug Safety Communications to the text appearing in generic and repackager labels | Different exposure (communications, text propagation), no boxed-warning presence comparison. Closest relative; re-check for a paper before freezing |
| OSF osf.io/qhe96 | Language models and new boxed warnings | Unrelated |

No study of boxed-warning concordance between reference and generic labels across drugs was found. Decision: proceed. A referee may know of one we did not find.

## 3. Primary estimand

Unit: group = (set of ingredient names, dosage form, route) as written in Drugs@FDA.
Eligible group (direction A): the group has a current marketed reference label that carries a boxed warning, and at least one current marketed generic label.
Primary estimate: proportion of eligible groups in which at least one generic label lacks the boxed warning, counting only groups where the reference label has shown that state for at least 365 days before the snapshot date (section 6).
Interval: Wilson 95% (primary), cluster bootstrap by ingredient set (5,000 resamples, seed 66; reported alongside).
Co-reported: label-level proportion (lacking labels / generic labels in eligible groups), with the same clustering.

Direction B (a generic label carries a boxed-warning section and the reference does not) cannot be a proportion, because eligibility already requires such a section on some side. It is reported as a count of groups, after adjudication of whether the section is a real warning.

## 4. Data and snapshot

Inputs, all CC0, snapshot date 2026-12-16 (openFDA export date): drug label (266,000 records), NDC directory (138,961), Drugs@FDA (29,518). Compact extracts and SHA-256 of every downloaded part are in `data/manifest.json`. DailyMed SPL XML is read live for confirmation (public, CC0 labels); the date of each read is the run date.
Code: `code/fetch_extract.py` (one zip part on disk at a time, deleted after reading).

## 5. Linkage and eligibility (frozen in `code/boxlib.py`)

1. Group reference set: NDA applications with a product flagged "reference drug = Yes" in that group. Group generic set: ANDA applications with a product in that group. BLA products and "NDA authorized generic" listings are outside the study.
2. A label counts only if: latest version of its set id; product on the NDC directory as finished, category NDA or ANDA, application matching the label, not past its marketing end date or listing expiry; its route fits the group route (parenteral and inhalation vocabularies mapped); it contains an Indications section (this removes carton-only listings, section 10).
3. Original packagers only for generic labels (repackager labels copy older text and are not the application holder's responsibility). Reference labels use original packagers if any exist.
4. Excluded and counted: no NDA reference product; no marketed reference label (discontinued brand); no marketed generic label; reference labels that disagree with each other or carry a text signal only ("ambiguous").
5. Candidate boxed-warning state comes from the openFDA boxed-warning section. Every reference label and every generic label not matching the reference state is then re-read on the DailyMed XML (section code 34066-1 with text, or a "WARNING: CAPS" / "BOXED WARNING" heading). Labels missing from DailyMed or without prescribing information are dropped; a group left without a generic label is dropped and counted.

## 6. Timing lag (decision made before the main run)

FDA has no fixed deadline for ANDA holders to follow a reference-label change. A generic label that lags a recent change is not the same finding as one that has been wrong for years. Primary: the reference label must have shown its current boxed-warning state for at least 365 days (from DailyMed version history; capped at 730). Sensitivity: 0, 182 and 730 days. Reference age is taken from the longest-stable reference label of the group.

## 7. Decision rule

Applied to the primary proportion with its Wilson interval:
- "Common": lower limit above 5%.
- "Rare": upper limit below 2%.
- "Intermediate": otherwise.

Justification. FDA requires the same boxed warning on generic and reference labels, so the expected value is 0% and any positive value is non-conformance. The thresholds were written in the shortlist on 17 December before any label data were opened; they are kept, not tuned to the pilot. 5% means about one drug in twenty (about 12 of 236 groups): frequent enough that a prescriber reading generic labels for boxed-warning drugs would meet it regularly. 2% means about 5 groups. These are judgements, not standards. With the expected 236 groups, "common" needs 19 or more groups (8.1%); "rare" needs 0 (upper limit 1.6%); with fewer than about 190 groups "rare" cannot be reached. The pilot (3 of 66, 4.5%) predicts "intermediate"; that outcome is a legitimate finding and will be reported under the same title.

## 8. Secondary (descriptive)

- Both directions by label, direction B adjudicated counts.
- Groups excluded for discontinued reference brands: among generics only, do labels disagree with each other? (descriptive, no reference).
- Warning text similarity where both sides have a box: product and ingredient names masked, numbers and cross-references removed, spaces removed, character-level ratio. Exact and "equal after normalisation" counts and the distribution. Pilot: exact equality 5 of 546 pairs; equal after normalisation 108 of 546 (20%); median ratio 0.97; the distribution is bimodal. No pass/fail threshold is claimed.
- Days since each lacking generic label's effective date (openFDA effective time).
- Repackager labels (sensitivity: add them).

## 9. Human check (under 1.5 hours)

`code/human_sheet.py` builds at most 40 rows from the result file: all direction-A discordant groups, all direction-B groups, then random concordant groups, seed 66. For each: open the reference and generic label on DailyMed and answer two yes/no questions (real box on the reference? box on the generic?). About 2 minutes a row. Reported: agreement with the automated call and the error rate; if any direction-A call is wrong it is corrected in the final table and the rate is stated. The person checking must not be shown the automated call first (the sheet hides it).

## 10. Pilot (names excluded from the main sample)

Split rule, fixed before any data were read: SHA-256 of "c66-split-v1|" plus the first word of each ingredient name, modulo 10. Digit 0 = development, digit 1 = held-out test, 2-9 = main; a combination goes to the lowest bucket among its ingredients. Development 356 groups, held-out 499, main 3,064.

What the pilot found and changed (development names first, held-out afterwards):
1. Route vocabularies differ: Drugs@FDA "INJECTION" and "INHALATION" against NDC "INTRAVENOUS", "RESPIRATORY (INHALATION)". Fixed; 14 groups had lost their reference label.
2. Carton-only listings. Six of seven apparent groups "generic lacks" cases in development were DailyMed entries with 600-2,500 characters, no prescribing information. Now excluded; 1 real case remained (tranexamic acid, reference box added about 464 days before the snapshot, 7 of the 8 flagged generic labels confirmed without it on the XML, the eighth no longer on DailyMed).
3. The boxed-warning section code holds non-warnings: "PHARMACY BULK PACKAGE - NOT FOR DIRECT INFUSION", inhalation instructions. All three "generic adds" groups in the held-out names were of this kind. Hence direction B is adjudication only, and direction A is primary. No automatic content test works: a rule "contains the word warning" misclassifies about 10% of real boxes (109 of 1,159 development and 91 of 838 held-out box labels).
4. Combination products are handled by the ingredient set (sacubitril/valsartan, hydrochlorothiazide/valsartan, piperacillin/tazobactam were all linked). Biologics (BLA) are out.
5. Discontinued brands: 77 of 356 development and 94 of 499 held-out groups have no marketed reference label; 76 of the 77 have no marketed NDA listing at all. They are excluded from the primary analysis and counted.
6. Reference "ambiguous": one Drugs@FDA reference group can contain a product with a box and a product without (everolimus Zortress and Afinitor; alprostadil). Set aside and counted.
7. Text comparison: exact match is useless; brand-name substitution dominated the differences, and line-break splits ("you ng"). Name masking and space removal fixed most of it.

Held-out precision of the openFDA detector against the SPL XML (before the direction restructure, which did not change the detector): in eligible groups 397 labels, 396 agreed, 1 label had a box on the XML but no section on openFDA (the "signal" class, now resolved by XML confirmation); 0 of 149 sampled labels from "no box on either side" groups had a box on the XML (one of the 150 was no longer on DailyMed). Upper 95% limit for a missed box in those groups about 2.5%.
Pilot estimates (development 1 of 33, held-out 2 of 33; 3 of 66 pooled, Wilson 1.6-12.5%) are descriptive. The held-out names were run through the final pipeline after the restructure, so they are not a clean test of the final rules; the detector precision above is.

Counts expected in the main sample (structure only): 3,064 groups; 236 eligible by openFDA before XML confirmation (a second, independent implementation of the count gives 236); 717 no marketed reference label; 484 no NDA reference; 1,023 no ANDA product in Drugs@FDA; 478 reference without box section; 115 no marketed generic; 11 ambiguous.

## 11. What was looked at before freezing (for the pre-specification statement)

Development and held-out names: everything. Main sample: only the structural counts in section 10, which include how many groups have a reference label with a boxed-warning section. No generic label's state, and no agreement, was computed in the main sample. The main snapshot (labels of all names) is on disk, as the one-time download had to include every name; `run.py` refuses to run the main sample without `--protocol-frozen`. Rules changed after seeing development and held-out names are listed in section 10.

## 12. Limits (to be copied into the paper)

- openFDA and DailyMed describe the current state; a label found lacking may be mid-update. The 365-day rule reduces this; it cannot remove it.
- Original-packager generic labels only; repackager labels are a sensitivity analysis.
- Groups with discontinued brands (about a quarter of groups) are outside the primary estimate.
- Group definition follows Drugs@FDA; a manufacturer may market a different strength list or a different presentation under one group.
- The boxed-warning section is a structured field that is also used for non-warnings; the human check and XML confirmation reduce but do not remove misclassification.
- A group is discordant when any one label lacks the box. Groups with many generics are more likely to contain one lacking label; the label-level proportion is co-reported.
- Reference labels that carry a box for a narrow population (for example one strength) may legitimately differ.
- One snapshot, one country.

## 13. Order of work after freeze

1. Owner registers this protocol (for example on OSF) with `PROTOCOL.sha256`; that is the external timestamp.
2. `python code/run.py data main results/main.json --protocol-frozen` (about 1-2 hours of DailyMed requests, 0.25 s apart).
3. `python code/recompute.py data main results/main.json` must give the same eligible count and interval.
4. `python code/human_sheet.py results/main.json results/human_sheet.md`; the owner or an independent person fills it.
5. Draft the paper from the result file; verify every number by script.

Owner facts needed: authors, funding, competing interests, registration. None are supplied here.
