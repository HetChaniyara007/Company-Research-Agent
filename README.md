# Fieldnote — Company Research Agent

Fieldnote is a Python-based company research agent with a FastAPI backend and a clean web interface. Given a company name, it gathers structured facts, official URLs, recent news, and suggested research questions, returning both a formatted brief in the browser and structured JSON via the API.

The research engine uses a rule-based pipeline with local TF-IDF news ranking (`scikit-learn`), requiring no external LLM or API keys.

## How It Works

1. **Profile & Website Discovery**: Searches English Wikipedia for a matching business infobox and extracts key company details. If an official website is missing, it falls back to search discovery and brand-domain verification.
2. **Public Page Extraction**: Fetches public HTTPS pages (including relevant about, leadership, and contact links) to extract company descriptions, office locations, workforce info, executive names, and business contact channels. Each extracted field retains its source URL.
3. **News Ranking**: Filters Google News RSS results by company name and recency (90-day window), then uses TF-IDF vectorization to rank articles by business relevance and filter out near-duplicate stories.
4. **Question Generation**: Builds targeted follow-up questions based on the company's profile, sector, location, and latest headlines.
5. **Web UI & API**: FastAPI (`server.py`) serves both the static frontend (`index.html`, `app.js`) and the JSON API, with a concurrency limit of four simultaneous research requests.

## Deployment (Vercel)

This project is intended to be deployed on [Vercel](https://vercel.com/):

1. Push this repository to GitHub.
2. Import the repository in your Vercel dashboard.
3. Vercel will detect the Python FastAPI app (`server:app` in `server.py`) and install dependencies from `requirements.txt`.
4. Once deployed, the same Vercel URL serves both the UI and the API:
   - **Web UI**: `https://<your-project>.vercel.app/`
   - **API Docs**: `https://<your-project>.vercel.app/docs`
   - **Research Endpoint**: `GET /api/research?company=Infosys`

## Testing

Run the offline unit test suite with:

```bash
python -m unittest test_agent
```
