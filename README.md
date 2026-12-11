# CliniTally

**Asia's first live tracker of unreported clinical trial results.**

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25099724.svg)](https://doi.org/10.5281/zenodo.25099724)

CliniTally follows 128,589 trials registered in five Asian registries and searches the literature every week for a journal paper that cites each trial's registry ID.

Searches made in December 2026 in English, Chinese, Japanese and Korean, and on GitHub, found no other open tracker of result reporting across Asian trial registries that is updated on a schedule.

**Pilot release:** trials registered in January 2020 in six registries: CTRI (India), ChiCTR (China), JPRN-UMIN and jRCT (Japan), TCTR (Thailand) and IRCT (Iran). A total of 917 trials were checked.

**Registry history:** 128,589 trials, every trial ID registered from 2015 to 2022 in CTRI (India), UMIN-CTR (Japan), CRiS (Korea) and TCTR (Thailand), and from 2018 to 2022 in ChiCTR (China).

**Weekly re-check:** every Monday, a scheduled GitHub Actions run searches Europe PMC again for every trial with no paper found yet (`scripts/refresh_papers.py`, `.github/workflows/refresh.yml`). New finds are saved with the date found in `data/paper_updates.json`, and the run's progress in `data/paper_check_state.json`.

The site shows results by registry, sponsor, health area and ethics committee, flags trials registered after enrolment began, scores registry record quality, and offers the data as plain files under `/api`.

## Website

Live site: https://clinitally.jaideeprao.com

The site is static: `index.html` plus the `assets/` folder. It reads `assets/data.json`.

To rebuild the data file after the CSVs change:

```
python3 scripts/build_site_data.py
```

## Data

- `data/pilot/ctri_india_jan2020.csv`
- `data/pilot/asia5_jan2020.csv`
- `data/history/` — registry history records, one file per collection batch (`scripts/collect_history.py`)
- `data/paper_updates.json` — papers found by the weekly re-check
- Method: `docs/pilot-method-jan2020.md`

## Author

Dr. Jaideep Rao M., MBBS, MD Community Medicine · ORCID [0009-0003-7421-8280](https://orcid.org/0009-0003-7421-8280)

## License

MIT License. See `LICENSE`.
