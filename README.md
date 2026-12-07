# Fieldnote | Python Company Research Agent

The research engine runs independently of the web interface. It accepts a company name and returns structured JSON containing facts, URLs, news, questions and a research log. The default policy is rule-based. Scikit-learn ranks news locally. No LLM, accounts or API keys are required.

## Windows quick start

Extract the entire ZIP. Double-click Start Fieldnote.bat and keep the console open. It checks dependencies, installs missing ones and opens a browser on the first available port from 8188 to 8197. Use Python 3.12 or newer on PATH.

## Manual setup

Use Python 3.12 or newer. From the extracted directory on Windows run

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python agent.py "Infosys"
    .venv\Scripts\python server.py

Open http://127.0.0.1:8000 and enter a name. Expand Research log to see which tools ran. Save PDF opens the print dialog. Choose Save as PDF, A4, default scale and disable headers and footers. For API documentation open http://127.0.0.1:8000/docs. Direct requests use GET /api/research?company=Infosys.

On Linux or macOS use .venv/bin/python instead of .venv\Scripts\python. Run python -m unittest test_agent inside the environment to execute four offline tests.

## Deployment

Upload the extracted source files to the repository root. Choose a Python web service with outbound internet access, e.g. Render. GitHub Pages alone cannot run the backend. Use Python 3.12 or 3.13, build with pip install -r requirements.txt and start with

    python -m uvicorn server:app --host 0.0.0.0 --port $PORT

The same service serves both UI and API. Test the deployed URL and /docs before sending. Protect a public production installation with rate limits. The included server limits concurrent research requests to four.

## Interview walkthrough

1. The CLI and FastAPI call the same research(company) function in agent.py. A thread pool starts the profile lookup and the news search together.
2. wiki searches English Wikipedia and reads the first matching business infobox. References use the revision ID. A missing website triggers Bing discovery and brand-domain checks. A guessed domain needs a matching page title. This is a heuristic, so verify that similarly named companies are correctly identified.
3. public_page restricts website retrieval to public HTTPS addresses and checks redirects. extract reads the description, office, workforce, executive labels and business contact links. The agent checks the gaps and follows up to three relevant contact, leadership and about links. It stops after this round. Each extracted field keeps its own URL.
4. headlines filters Google News RSS by name and date. TF-IDF measures which words and word pairs distinguish each headline. The dot product of normalized vectors estimates relevance to business topics. A recency bonus helps recent items. A similarity cutoff prevents repeating nearly identical stories.
5. questions uses the profile, sector, location and headline to build three prompts. The browser renders the JSON using escaped text. Printing hides the controls and research log.
6. For a live change, edit the 90-day window in headlines and the label in app.js together. To add a field, update the labels dictionary in wiki and display it through cite in app.js.

## Evidence limits

News and search engines may throttle requests. The log distinguishes tool failures from empty results. Missing fields stay unresolved. Business contact links can be general department channels. Three previously checked company contact sources and one Tata Motors executive filing are fallback records in agent.py. Recheck these periodically. Website metadata can be promotional, and title matching cannot prove ownership. No matching article or website means no brief. Names are sent to external search services. Do not use confidential queries.

## Search shortcuts

Hover over or focus the search box to see suggestions. Type to filter, use arrow keys and Enter to choose, or Escape to close. Fieldnote remembers up to ten successful company searches in this browser's local storage. Click the Fieldnote logo to return home. Any other company name can still be submitted directly.
