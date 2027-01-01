# TruthTrace

TruthTrace investigates factual claims by extracting statements, retrieving scholarly evidence, comparing each abstract to the claim, and returning a citation-backed assessment with a claim-to-source graph.

## MVP pipeline

1. Submit text or a JPEG, PNG, or WebP screenshot.
2. Gemini extracts up to three testable factual claims and translates them into English. Compound political or viral narratives are split into checkable propositions; opinions and claims about hidden motives are not treated as facts.
3. OpenAlex retrieves up to 50 scholarly article/review abstracts per claim. Searches for up to three extracted claims run concurrently; duplicate normalized abstracts are removed before Sentence Transformers ranks them, and the five closest are sent for evidence comparison.
4. When `FACT_CHECK_TOOLS_API_KEY` is configured, Google Fact Check Tools is searched for existing reviews. Those publisher ratings are displayed as references and do not determine TruthTrace's verdict.
5. Gemini returns support/contradiction labels and quotes for scholarly abstracts. The API counts only quotes verified against the retrieved abstract.
6. The configured database (SQLite locally or PostgreSQL when configured) persists extracted claims, findings, and fact-check references. Original messages and uploaded images are not stored.

Gemini `503 UNAVAILABLE` responses are reported as temporary unavailability; requests are not retried automatically.
Backend logs include elapsed time for Gemini extraction, OpenAlex search, embedding ranking, and Gemini evidence judgment to help identify the slow stage. Gemini evidence-judgment calls remain sequential.

Reports show counts of quote-verified supporting and contradicting abstracts instead of presenting an uncalibrated 0–100 confidence score. Search is limited to indexed scholarly abstracts; everyday facts and breaking news may not have suitable sources. See the in-app **Methodology** page.

## Requirements

- Python 3.11+
- Node.js 20+
- A Gemini API key (defaults to `gemini-3.8-flash`; override with `GEMINI_MODEL`)
- PostgreSQL is optional for deployment; SQLite is the default local database
- Sentence Transformers downloads its default embedding model on first investigation; set `EMBEDDING_MODEL` to a local model path if needed

OpenAlex works without a key for light use. Set `OPENALEX_API_KEY` to raise API access limits.
Prior fact-check lookup is optional and requires a Google Fact Check Tools API key with that API enabled. It searches previously published ClaimReview results; it is not a substitute for checking primary election, legislative, or government records.

## Configure and run

From the repository root, create a virtual environment and install backend packages:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On macOS with zsh, enter the Gemini key at a hidden prompt. Start the API in this same terminal so it inherits the key:

```zsh
read -s "GEMINI_API_KEY?Paste Gemini API key (hidden): "
export GEMINI_API_KEY
printf '\n'
```

Optional credentials:

To enable prior fact-check lookup, enable the Google Fact Check Tools API for a Google Cloud project, then enter its API key at a hidden prompt in the API terminal:

```zsh
read -s "FACT_CHECK_TOOLS_API_KEY?Paste Fact Check Tools API key (hidden): "
export FACT_CHECK_TOOLS_API_KEY
printf '\n'
```

```sh
# Optional:
export OPENALEX_API_KEY="your-key"
# Optional PostgreSQL connection:
export DATABASE_URL="postgresql+psycopg://user:password@localhost:5432/truthtrace"
```

Start the API from the repository root:

```sh
uvicorn backend.app.main:app --reload --port 8001
```

In another terminal:

```sh
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The API defaults to http://localhost:8001. Set `NEXT_PUBLIC_API_URL` if it runs elsewhere.

## Test

```sh
python -m unittest discover -s backend/tests -v
cd frontend && npm run lint && npx tsc --noEmit
```

## Data and source limitations

Submissions are sent to Gemini for claim extraction; generated research queries are sent to OpenAlex. If configured, extracted English claims are also sent to Google Fact Check Tools to search for published reviews. Extracted claims and findings are stored in the configured database and have no automatic expiry in this MVP. Uploaded image bytes and original message text are not stored. Treat investigation links as private because they allow access to a saved report.
