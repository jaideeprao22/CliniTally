# CliniTally pilot: trials registered in January 2020

Pilot run, 5 December 2026. This is a first pass. The hand-check of trials marked "no paper found" is still to come, so these figures are upper bounds on the true unpublished rate.

## What was measured

For each trial, we searched Europe PMC for journal papers (PubMed or PubMed Central records) that cite the trial's registry ID. A trial with no such paper is marked "no paper found".

## Trials included

| Registry | Country | Trials | How chosen |
|---|---|---|---|
| CTRI | India | 497 | All CTRI/2020/01 serials 22590–23088 found on the WHO ICTRP portal |
| ChiCTR | China | 150 | Random sample (fixed seed) of 694 ChiCTR records registered January 2020 |
| JPRN-UMIN | Japan | 125 | Random sample, kept only UMIN IDs 000038900 and higher |
| JPRN-jRCT | Japan | 51 | All jRCT records returned for January 2020 |
| TCTR | Thailand | 68 | All TCTR records returned for January 2020 |
| IRCT | Iran | 26 | Random sample, kept only IDs dated December 2019 or later |
| CRiS | Korea | 0 | The WHO portal returned no CRiS records for this month; another route is needed |

Source of trial lists: WHO ICTRP Search Portal (trialsearch.who.int), advanced search, registration date 01/01/2020–31/01/2020. The portal's date filter also returned older Iranian and UMIN records, so those were removed by ID date.

## Search

- Europe PMC REST API, exact-phrase query on the registry ID.
- Second pass for "no paper found" trials, with hyphen and space spelling variants of the ID (plus "UMIN-CTR" forms for Japan). This found one extra paper (Thailand).

## Results

| Registry | Trials | Paper cites the ID | Share with paper | No paper found |
|---|---|---|---|---|
| CTRI (India) | 497 | 79 | 15.9% | 84.1% |
| ChiCTR (China) | 150 | 32 | 21.3% | 78.7% |
| JPRN-UMIN (Japan) | 125 | 22 | 17.6% | 82.4% |
| JPRN-jRCT (Japan) | 51 | 9 | 17.6% | 82.4% |
| TCTR (Thailand) | 68 | 12 | 17.6% | 82.4% |
| IRCT (Iran) | 26 | 8 | 30.8% | 69.2% |

## Known limits

- Papers that never print the registry ID are missed.
- Chinese- and Japanese-language journals are only partly indexed in Europe PMC.
- Results posted on the registry itself are not yet counted.
- Some trials registered in January 2020 may still be running, so not every trial is yet "due" to report.

## Next step

Hand-check a random sample of "no paper found" trials per registry by title and investigator search, and publish the miss rate for each registry.

## Data files

- `data/pilot/ctri_india_jan2020.csv`: columns `ctri_id, n_hits, journal_hits, preprint_hits, first_year, example_title`
- `data/pilot/asia5_jan2020.csv`: columns `country, id, n_hits, journal_hits, preprint_hits, first_year, example_title, err, variant_hits, pub_any`
