# Run and deploy PromoSense

## Local Python and React

Use Python 3.12, Node 24, pnpm 11, MySQL Community Server 8.4 and several GiB of free space. The Phase 2 snapshot writes both CSV and Parquet by default. The MySQL staging and fact tables require additional disk.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt -r requirements-analytics.txt -r requirements-app.txt
python scripts/download_dataset.py
python scripts/clean_dataset.py
python scripts/run_analytics.py
python scripts/run_retail_statistics.py
python scripts/train_models.py
python scripts/evaluate_rolling_cv.py
python scripts/export_segmentation_model.py
python scripts/train_deep_learning.py
python scripts/train_recommender.py
python scripts/explain_models.py
python scripts/build_business_reports.py
python scripts/build_learning_notebooks.py
```

On Apple Silicon, provide a trusted OpenMP runtime if XGBoost or LightGBM fails on import. The local test used conda-forge LLVM OpenMP in the project environment. These training commands write model files to an ignored directory.

## MySQL and Workbench

1. Start MySQL 8.4 on your machine. Use a separate local database connection for administrative loads and set the `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_HOST`, and `MYSQL_PORT` environment variables. For a Unix socket set `MYSQL_UNIX_SOCKET`. In Workbench select Standard TCP/IP or Local Socket/Pipe as applicable.
2. Enable `local_infile` on the private MySQL server for the CSV load. The Python loader enables it only during loading. Keep the SQL assistant's connection read-only.
3. Run `python scripts/load_mysql.py`. It creates the schema and dimensions, validates loads, and materializes the weekly aggregate. The loader can resume tables with matching row counts. For Workbench inspection open `sql/01_create_database.sql`, `02_create_tables.sql`, `03_import_data.sql`, `13_materialize_weekly.sql`, and `11_powerbi_views.sql`. Standard Workbench Table Data Import can import the cleaned CSVs, but the provided bulk loader is faster and validates every imported table.
4. Run `python scripts/run_sql_cases.py` to reproduce the 41 questions. Use `sql/12_indexes_optimization.sql` once after bulk import if you need the promotion-state product/week index.
5. Generate a strong secret in your environment as `MYSQL_RO_PASSWORD`, then run `python scripts/create_mysql_reader.py` using the admin connection. Run the application with the view-only user in `MYSQL_RO_USER` and its secret. Three aggregate views are granted. The API does not need permission on the household or transaction facts.

In Google Colab use the processed Parquet and reports. Keep the local MySQL port private. The notebooks in the README use the evidence outputs and describe commands for regenerating them.

## Retrieval and LLM

```bash
python -m rag.index
ollama pull qwen2.5:1.5b
ollama serve
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

If Ollama already runs on your machine, use its existing local endpoint. Set `OLLAMA_BASE_URL` and `OLLAMA_MODEL` to match it. Set `LLM_PROVIDER=gemini` and supply `GEMINI_API_KEY` to use Gemini. The local verification used Ollama. `HF_HOME` controls the embedding download cache and `PROMOSENSE_INDEX_DIR` selects the generated index.

In a second terminal:

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm run dev
```

Open [the local React console](http://localhost:5173) or [Swagger for the local API](http://127.0.0.1:8000/docs). The Vite proxy sends `/api` to FastAPI. For an externally hosted API, configure the exact allowed frontend origin and a server-side API key. Do not put keys in a Vite build variable.

## Containers

Use the Dockerfiles and Compose configuration in this repository. Set MySQL secrets in a local `.env`. Keep the generated snapshot and model artifacts in the mounted directories. Build the service images, start MySQL, use the API image to run the administrative load with local credentials, and provision the view-only service account. In an isolated container network use `scripts/create_mysql_reader.py --host %`; the Compose database does not publish a host port. Pull the Ollama model using `docker compose exec ollama ollama pull qwen2.5:1.5b`. Build the RAG index in the API container. The Nginx frontend serves the SPA and proxies `/api/` to the API service.

```bash
docker compose build
docker compose up -d mysql ollama
# Export MYSQL_PASSWORD as the same value as MYSQL_ROOT_PASSWORD in this shell.
docker compose run --rm -e MYSQL_USER=root -e MYSQL_PASSWORD api python scripts/load_mysql.py
docker compose run --rm -e MYSQL_USER=root -e MYSQL_PASSWORD api python scripts/create_mysql_reader.py --host %
docker compose run --rm api python -m rag.index
docker compose up -d
```

The local Nginx URL is [localhost:8080](http://localhost:8080). Docker was unavailable on the verification machine. MySQL, Ollama, API and React were separately tested natively.

## Netlify and a hosted backend

The root `netlify.toml` builds a static, read-only portfolio dashboard from measured aggregate reports. The static option excludes trained inference and chat, which require a running API. The export script includes approved aggregate report files only.

For a live full-stack deployment, set a public HTTPS endpoint in `VITE_API_URL`, switch `VITE_STATIC_REPORTS` off, and deploy the FastAPI container with a private MySQL connection and persistent model/vector volumes. Connect a funded or independently approved LLM provider only if appropriate. The current workspace had Netlify team access through the connector, but its deployment operation requires an authenticated CLI or Git-linked deploy. No hosted FastAPI/MySQL connection was available during verification.

## Smoke checks

- Compare the React overview with `reports/analytics_overview.json`.
- Confirm `GET /health` and a fitted prediction return data.
- Ask for total recorded sales and compare SQL output with $8,057,463.08.
- Ask an unsupported identity question and confirm that evidence retrieval abstains.
- Run `python scripts/evaluate_assistant.py --live-sql` to measure retrieval, routing and SQL correctness.
