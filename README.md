# TruthTrace

TruthTrace checks factual claims across topics against scholarly research. Gemini extracts and judges claims; OpenAlex supplies scholarly articles and reviews with abstracts. The evidence chart counts source-checked passages—it is not a probability or a measure of research quality.

Search is limited to scholarly abstracts, so everyday facts and breaking news may not have suitable evidence. See the **How it works** page in the app for details and limitations.

## Run locally

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export GEMINI_API_KEY="your-key"
# Optional: improves OpenAlex API access
export OPENALEX_API_KEY="your-key"

python -m uvicorn main:app --reload --port 8001
```

Open http://127.0.0.1:8001. Keep API keys out of source files and Git.
