# PA education data

This repo publishes the LEA browser at [pdenumbers.org](https://pdenumbers.org/). It reads citeable Parquet from the [pde-refined](https://github.com/bobruddy/pde-refined) production data service. Catalog, parsers, raw workbooks, and refined tables live in that other repo.

Source: [github.com/bobruddy/pa_education_data](https://github.com/bobruddy/pa_education_data) · License: GPL-3.0

## What you get

| Piece | Role |
| --- | --- |
| `python -m pa_edu.publish` | Read production parquet and write `pde_site/` |
| `python -m pa_edu.compare` | County comparison helper; listens on port 8095 |
| `pa_edu/web/` | Source of truth for the LEA browser UI |
| `pa_edu/portal.py` | Current `/download/` writer that still ships with this site |

Production data:

- Status: http://192.168.10.116:8094/
- Parquet: http://192.168.10.116:8094/refined/

The LEA browser covers EdNA LEAs, General Fund Budget, AFR actuals, enrollment, assessments, Act 1, millage, charter ADM, home education, and professional-staff salaries. Every figure cites the workbook URL stored on the `document` row.

## Run locally

Python 3.11+. Use the project venv.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest tests/
```

`python -m pa_edu.publish` reads `http://192.168.10.116:8094/refined` unless `PDE_REFINED_URL` is set to a test double. Do not run publish from an agent session. Jenkins publishes UAT.

`school_year` is the **four-digit start year** (`2024` = 2024–25).

`python -m pa_edu.portal` still writes a local `/download/` preview from `data/refined`. That preview is leftover. The intended later cutover is a reverse proxy of `/download/` to the pde-refined data site. Current portal inventory: [bobruddy/pde-refined#33](https://github.com/bobruddy/pde-refined/issues/33).

## Deploy

A push to `main` runs tests, waits for a stable `:8094` snapshot, publishes the site, and replaces UAT at http://192.168.10.116:8090/.

A daily cron at `H 9` republishes UAT after that day's production refresh. It does not install https://pdenumbers.org/.

`scripts/docker09.sh <sha>` pulls the site image and replaces `pdenumbers` on port 8090.

https://pdenumbers.org/ is the elm container. Jenkins job `pdenumbers-install` is the button that moves it. Leave the parameter at `latest` to install the newest push, or paste a 40-character git sha. `scripts/elm.sh` does the same thing from a shell on education.

This repo no longer builds or refreshes `pde-data`. The old `:8091` container stays up until that ops step is asked for.

## Site

Edit `pa_edu/web/`, not the generated `pde_site/` (gitignored). After JS/CSS changes, bump the `?v=` query on `pa_edu/web/index.html`.

The browser is county → LEA, with Overview, Financials, Staff, Enrollment, PSSA, and Keystone. The address bar holds the selection; Share copies that URL. Every figure cites the PDE workbook URL it came from.

`/download/` currently still ships with this site. It is a separate product. Do not treat this repo as the long-term owner of that portal.

## Design rules (short)

1. **Cite the source.** Published figures resolve to `document.source_url`.
2. **Consume production parquet.** Pipeline rebuilds happen in [pde-refined](https://github.com/bobruddy/pde-refined).
3. **Show published grain.** Budget ≠ AFR. Parent accounts are not summed with their children. Gender and race are not added to enrollment. School AFR is not added to LEA AFR. Empty is not zero.
4. **Identity stays text.** AUN is a 9-digit string. School numbers stay text.

Pipeline contract: [pde-refined docs](https://github.com/bobruddy/pde-refined/blob/main/docs/README.md). Agent guidance: [`AGENTS.md`](AGENTS.md). [`docs/refined-pipeline.md`](docs/refined-pipeline.md) is the copy that used to live in this repo.

This repo does not download PDE, EdNA, Census, or NCES files. Citation URLs already stored in published JSON may still point at those sites.
