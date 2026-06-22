# cement-3dp-mix-predictor

`cement-3dp-mix-predictor` is a Codex Skill for building task-specific mix-design and mechanical-property prediction workflows for cement-based 3D printing rock-like materials.

The Skill packages a reusable workflow:

```text
literature retrieval -> information extraction -> model selection -> forward prediction / inverse design
```

It does not bundle a fixed dataset or a fixed trained model. For each new material system or prediction target, the agent reuses the existing literature library when possible, supplements literature only when needed, extracts task-specific data, compares candidate models, and selects a model from the current data.

## Repository Layout

```text
.
├── README.md
├── LICENSE
├── requirements.txt
├── examples/
│   ├── keywords.csv
│   └── mini_dataset.csv
└── cement-3dp-mix-predictor/
    ├── SKILL.md
    ├── agents/openai.yaml
    ├── retrieve/
    ├── extract/
    └── model/
```

## Install

Copy the Skill folder into your Codex skills directory:

```bash
mkdir -p ~/.codex/skills
cp -R cement-3dp-mix-predictor ~/.codex/skills/
```

If you clone this repository, install from the repository root with:

```bash
mkdir -p ~/.codex/skills
cp -R ./cement-3dp-mix-predictor ~/.codex/skills/
```

Start a new Codex session after installation so the Skill metadata can be loaded.

## Python Dependencies

The Skill contains prompt templates and Python utility scripts. Install the script dependencies with:

```bash
python3 -m pip install -r requirements.txt
```

For open-access PDF retrieval through Unpaywall, set an email address:

```bash
export UNPAYWALL_EMAIL=you@example.com
```

Non-open-access items are not bypassed. They are written to `nonOA.csv` for manual download through legitimate access.

## How to Call the Skill

In Codex, ask explicitly:

```text
$cement-3dp-mix-predictor Build a cement-based 3D printing mix prediction workflow for my target material system.
```

Examples:

```text
$cement-3dp-mix-predictor I want to predict compressive strength and elastic modulus from cement-based 3D printing mix proportions.
```

```text
$cement-3dp-mix-predictor I have target compressive strength ranges and fixed water-binder ratio constraints. Help me inverse-design candidate mix proportions.
```

## Workflow Modules

| Module | Files | Main role | Input | Output |
|---|---|---|---|---|
| `retrieve` | `papersearch.txt`, `metaclean.txt`, `clean_index.py`, `paperchoose.txt`, `integrate_api.py` | Build and maintain a traceable literature corpus | Research topic, keywords, existing library, target databases | `index_clean`, `index_screened`, `corpus/`, `nonOA.csv` |
| `extract` | `textprep.py`, `paraseg.txt`, `keywords_prefilter.py`, `paracheck.txt`, `dataextract.txt` | Convert papers into structured mix-property data | Full texts, paragraph candidates, field list, examples | Candidate paragraphs and `dataset.csv` |
| `model` | `preprocess.py`, `predict.py --compare`, `modelselect.txt`, `predict.py`, `inverse_design.py` | Preprocess data, compare models, train the selected model, run prediction or inverse design | `dataset.csv`, target columns, constraints | `dataset.npz`, `meta.json`, `model.joblib`, predictions or candidate mixes |

## Minimal Script Check

The example dataset is only for checking that the model scripts run. It is not a scientific dataset.

```bash
python3 cement-3dp-mix-predictor/model/preprocess.py \
  -i examples/mini_dataset.csv \
  -o /tmp/cement_3dp_demo \
  --targets compressive_strength elastic_modulus

python3 cement-3dp-mix-predictor/model/predict.py \
  -d /tmp/cement_3dp_demo/dataset.npz \
  --compare \
  --cv 3

python3 cement-3dp-mix-predictor/model/predict.py \
  -d /tmp/cement_3dp_demo/dataset.npz \
  -m ridge \
  -o /tmp/cement_3dp_demo/model.joblib
```

## Design Principles

- **No fixed model**: model selection is performed per task from the current data and evaluation metrics.
- **Reuse before retrieval**: the literature workflow first checks the existing screened library and only performs new cross-database retrieval when the existing library is insufficient.
- **Forward and inverse workflows share the same model**: inverse design uses the selected forward prediction model as a scoring function.
- **Traceability**: extracted records should preserve source identifiers such as DOI, paper ID, table/figure number, page, or paragraph ID.
- **No fabrication**: missing values, inaccessible papers, unsupported predictions, and insufficient data must be reported rather than invented.

## License

MIT License. See [LICENSE](LICENSE).
