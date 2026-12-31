# TruthTrace

    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    export GEMINI_API_KEY=your_key                     # PowerShell: $env:GEMINI_API_KEY="your_key"
    export OPENALEX_API_KEY=your_key                   # Optional; improves OpenAlex API access
    uvicorn main:app --reload

Open http://127.0.0.1:8000. The checker searches scholarly articles and reviews through OpenAlex; visit **How it works** for coverage and limitations. Keep API keys out of Git.
git remote add origin https://github.com/abinash0214/tracedemo
git push -u origin main
