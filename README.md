# CliniTally

An open tracker of clinical trial results across Asian trial registries. For each registered trial, CliniTally searches the literature for a journal paper that cites the trial's registry ID.

**Pilot release:** trials registered in January 2020 in six registries: CTRI (India), ChiCTR (China), JPRN-UMIN and jRCT (Japan), TCTR (Thailand) and IRCT (Iran). A total of 917 trials were checked.

The site shows results by registry, sponsor, health area and ethics committee, flags trials registered after enrolment began, scores registry record quality, and offers the data as plain files under `/api`.

## Website

Live site: https://clinitally.vercel.app

The site is static: `index.html` plus the `assets/` folder. It reads `assets/data.json`.

To rebuild the data file after the CSVs change:

```
python3 scripts/build_site_data.py
```

## Data

- `data/pilot/ctri_india_jan2020.csv`
- `data/pilot/asia5_jan2020.csv`
- Method: `docs/pilot-method-jan2020.md`

## Author

Dr. Jaideep Rao M., MBBS, MD Community Medicine · ORCID [0009-0003-7421-8280](https://orcid.org/0009-0003-7421-8280)

## License

MIT License. See `LICENSE`.
