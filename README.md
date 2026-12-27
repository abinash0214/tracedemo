# TruthTrace (MVP)

    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    export GEMINI_API_KEY=your_key                     # PowerShell: $env:GEMINI_API_KEY="your_key"
    uvicorn main:app --reload

Open http://127.0.0.1:8000. Keep the key out of Git.
git remote add origin https://github.com/abinash0214/tracedemo
git push -u origin main
