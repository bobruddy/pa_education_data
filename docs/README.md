# Documentation

This repo publishes the LEA browser at [pdenumbers.org](https://pdenumbers.org/) from pde-refined production parquet.

## Current

| Doc | Role |
| --- | --- |
| [`AGENTS.md`](../AGENTS.md) | Working agreement for people and agents touching the website |
| [`.cursor/rules/`](../.cursor/rules/) | Enforceable Cursor rules |
| [pde-refined docs](https://github.com/bobruddy/pde-refined/blob/main/docs/README.md) | Live pipeline contract: catalog, schema, acquisition, deploy |
| [pde-refined#33](https://github.com/bobruddy/pde-refined/issues/33) | Current `/download/` inventory |

Commands that matter day to day:

```bash
pytest tests/
python -m pa_edu.compare
```

Do not run `python -m pa_edu.publish` from an agent session. Jenkins publishes UAT at http://192.168.10.116:8090/ from http://192.168.10.116:8094/refined/.

[`refined-pipeline.md`](refined-pipeline.md) is the pipeline write-up that used to live in this repo. It is not the live contract.

`/download/` currently still ships with this site. The intended later cutover is a reverse proxy to the pde-refined data site.

This repo does not download PDE, EdNA, Census, or NCES files. Citation URLs already stored in published JSON may still point at those sites.
