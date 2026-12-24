# Agent instructions

This repo publishes the LEA browser at https://pdenumbers.org. It consumes refined Parquet from [bobruddy/pde-refined](https://github.com/bobruddy/pde-refined). Catalog, parsers, `refine`, `personnel`, `check`, and the data service live in that repo.

Pipeline questions go to https://github.com/bobruddy/pde-refined. [`docs/refined-pipeline.md`](docs/refined-pipeline.md) is the copy that used to live here; it is not the live contract.

Production data service:

| | |
| --- | --- |
| Status | http://192.168.10.116:8094/ |
| Parquet | http://192.168.10.116:8094/refined/ |

UAT for this site is http://192.168.10.116:8090/. Data status for agents is `:8094`, not `:8091`.

## Goals

1. **Cite the source.** Published figures resolve to `document.source_url`.
2. **Publish from production parquet.** `python -m pa_edu.publish` reads `http://192.168.10.116:8094/refined` unless `PDE_REFINED_URL` is a test double.
3. **Show published grain, not invented rollups.** Budget and AFR stay apart. Do not add parent and child accounts. Do not add gender or race to enrollment. Do not add school AFR to LEA AFR. Do not sum `professional_assignment.annual_salary`.
4. **Keep identity as text.** AUN is a 9-digit string. School numbers stay text. Empty is not zero.

## Architecture

```text
pa_edu/publish.py        production parquet → pde_site/ JSON + download portal
pa_edu/compare.py        county comparison payloads; local helper on port 8095
pa_edu/portal.py         current /download/ writer that still ships with this site
sql/portal.sql           convenience views for that portal
pa_edu/web/              LEA browser UI; download.css is the portal stylesheet
scripts/require_refined_ready.py  Jenkins gate on :8094 status and inventory
```

`school_year` is the **four-digit start year** (`2024` = 2024–25).

Commands (always use `.venv/bin/python`):

| Command | Role |
| --- | --- |
| `python -m pa_edu.publish` | Build `pde_site/` from production parquet, or from `PDE_REFINED_URL` |
| `python -m pa_edu.compare` | Local Chester comparison helper |
| `python -m pa_edu.portal` | Local `/download/` preview from `data/refined` |
| `pytest tests/` | Publish, compare, and portal tests |

Do not run `python -m pa_edu.publish` from an agent session.

## Download portal

`/download/` currently still ships with this site. It is a separate product. The intended later cutover is a reverse proxy of `/download/` to the `pde-refined` data site. Current portal inventory: [bobruddy/pde-refined#33](https://github.com/bobruddy/pde-refined/issues/33). Do not document this repo as the long-term owner of `/download/`, and do not expand `TABLES` as part of ordinary site work.

Until that reverse proxy exists:

- `TABLES` in `pa_edu/portal.py` stays the current 31-name list. Extra production parquet is left off the portal.
- A table with `aun` is packed into the LEA's directory county. A table with no `aun` is a lookup copied whole into every county zip: `LOOKUP_TABLES`.
- Convenience views live in `sql/portal.sql`. Keep published grain.
- Links from the LEA browser to `download/` use class `site-link`.
- `python -m pa_edu.portal` is a local preview. The database `publish` writes reads `https://pdenumbers.org/download/tables/`.

## Site

- Edit `pa_edu/web/`, not the generated `pde_site/` (gitignored).
- Live URL: https://pdenumbers.org/
- After JS/CSS changes, bump the `?v=` query on `pa_edu/web/index.html`.
- Keep the source-code footnote in `index.html` (`site-foot`).
- Sidecar series (Act 1, millage) attach only onto years that already exist from enrollment / budget / actuals.

## Issues

GitHub issues are the tickets. One status label at a time.

| Label | Who sets it | Meaning |
| --- | --- | --- |
| `status:unplanned` | The person or agent who opens the issue | A short ask. No plan yet. |
| `status:planned` | The planning session, after Robert accepts the plan | The body is a plan another agent can implement with nobody in the room. |
| `status:ready` | Robert, by hand | The coder host may build it. An agent does not set this. |
| `status:implementing` | The coder host | Build is in progress. |
| `status:ready-for-test` | After merge to `main` | Robert tests it. An agent does not set this yet. |
| `status:blocked` | The coder host | It stopped. A person has to look. |

Opening an issue files a short ask with `status:unplanned`. A fix mentioned in that request goes in the body and is not implemented.

Planning an unplanned issue is a session with Robert. Read the code first. Ask him, in the chat, every question that would change the implementation. Then `gh issue edit` the body so it has these sections, in order: Request, Confirmed understanding, Goals, Non-goals, Success criteria, Approach, Phased plan, Testing, Open questions.

Success criteria are the spec the coder host will follow. Each one says what will be true when the work is done, in a way that can be checked. Name the files, the command, and the behavior. Do not leave "use your judgment" or a question for the implementer. Open questions is empty before the label changes to `status:planned`. A remaining question keeps `status:unplanned`. Planning does not set `status:ready` and does not edit code.

The coder host implements `status:ready` issues. Success criteria win when they disagree with the approach. It does not add scope, does not ask new product questions, and does not change labels. If a success criterion cannot be carried out as written, it stops and names the gap. The harness commits and opens the pull request. `main` only accepts pull requests.

## Agent working agreements

- Do only what Robert asked for. "Can we…", "could we…", "would that work…", and "same as we did for…" are questions: answer whether the method fits, what it would change, and what it would leave, then stop. Do not edit code, tests, or config until he asks for the change. If he objects that you did something he did not ask for, apologize and stop. Do not revert or otherwise undo the work unless he explicitly says to undo it.
- Do not commit or push unless Robert asks.
- Do not edit `docs/` unless he asks (this `AGENTS.md` and `.cursor/rules/` are the standing exception for agent guidance).
- Prefer proving numbers from live JSON or the cited workbook URL over asserting the UI “should” show them.
- A push to `main` runs the education job: `pytest`; then the `:8094` ready gate; then `python -m pa_edu.publish` with `PDE_REFINED_URL=http://192.168.10.116:8094/refined`; then push `pdenumbers:<sha>` and `pdenumbers:latest`; then `scripts/docker09.sh`. A daily cron at `H 9` republishes the site after production refresh. Do not run publish from an agent session, do not rsync to elm, and do not copy `data/` from the laptop. A push does not change https://pdenumbers.org/. That container moves only from Jenkins job `pdenumbers-install` or `scripts/elm.sh`. UAT is http://192.168.10.116:8090/; data status is http://192.168.10.116:8094/.
- This repo no longer builds or refreshes `pde-data`. Leave the old `:8091` container running unless Robert asks to stop it.
- When a change must be checked on UAT, push to `main`, wait for the education job, and verify http://192.168.10.116:8090/. Bump `index.html`’s `?v=` before that push when JS or CSS changed. https://pdenumbers.org/ stays on the installed tag until Robert runs `pdenumbers-install`. Do not run that job unless he asks.
