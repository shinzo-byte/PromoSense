# Data directory

This directory separates source evidence from every derived dataset.

## Directory contract

| Directory | Purpose | Git policy |
|---|---|---|
| `raw/` | Exact files downloaded from the Dunnhumby Complete Journey source | Contents ignored; only a placeholder may be tracked |
| `processed/` | Cleaned and typed data created in Phase 2 | Large/generated contents ignored unless a small artifact is explicitly approved |
| `features/` | Model-ready features created in later phases | Generated contents ignored by default |
| `sample/` | Small, intentionally created examples when license and privacy rules allow | Reviewed case by case |

Do not edit a raw file in place. If a correction is required, write a new processed file and record the transformation.

## Dataset source

- Dataset: **Dunnhumby — The Complete Journey**
- Kaggle identifier: `frtgnn/dunnhumby-the-complete-journey`
- Page: <https://www.kaggle.com/datasets/frtgnn/dunnhumby-the-complete-journey>

The source dataset's terms apply to the data. The repository's software license applies to project code and does not grant new rights over the dataset.

## Download

From the repository root, with the project environment active:

```bash
python scripts/download_dataset.py --output-dir data/raw
```

The script is designed to be idempotent: valid existing files should not be downloaded again unless an explicit refresh option is used. It supports KaggleHub and a documented public Kaggle download path. If Kaggle later requires authentication, configure it outside the repository and never paste credentials into source files.

After download, build the metadata reports:

```bash
python scripts/build_dataset_inventory.py --data-dir data/raw
```

## Jupyter Notebook

Start JupyterLab from the repository root:

```bash
source .venv/bin/activate
jupyter lab
```

Open `notebooks/01_dataset_understanding.ipynb` and run all cells from top to bottom. The notebook uses repository-relative paths and explains how to download data if `data/raw/` is empty.

## Google Colab

1. Open the notebook using the Colab badge in the project README.
2. Clone or download the GitHub repository into the Colab session.
3. Install `requirements.txt`.
4. Run the dataset download step inside the temporary Colab environment.
5. Run the remaining cells in order.

Colab storage is temporary. Do not upload Kaggle tokens into a public notebook or save them in Google Drive without appropriate protection.

## Security and privacy

- Never commit `.env`, `kaggle.json`, tokens, passwords, raw archives, or raw CSV files.
- Treat household identifiers as analytical identifiers, not public profile information.
- Prefer aggregate documentation. Do not publish unnecessary household-level sample rows.
- Verify `git status` and `git ls-files data/` before every push.

## Troubleshooting

- **No raw files:** rerun the download script and read its exact error message.
- **Memory error:** use the inventory script's chunk option; do not increase memory usage blindly.
- **Notebook cannot find the repository:** launch it from the repository root or run its root-discovery cell first.
- **Kaggle authentication error:** follow Kaggle's current credential instructions and store credentials outside this repository.
