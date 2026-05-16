import os
import traceback
import logging
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import uvicorn
import sys

# Add backend directory to path to import mcp_server tools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcp_server import scrape_github, analyze_profile, generate_card_html, save_card

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="GitHub Dev Card Generator API")

# Enable CORS for frontend interaction
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure static directory exists and mount it
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
CARDS_DIR = os.path.join(STATIC_DIR, "cards")
os.makedirs(CARDS_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

class GenerateRequest(BaseModel):
    username: str

@app.get("/", response_class=HTMLResponse)
async def read_index():
    """Serve the frontend index.html."""
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            content = f.read()
            # Replace $BACKEND_URL for local development if not already replaced
            return content.replace("$BACKEND_URL", "http://localhost:8080")
    return "index.html not found in static directory"

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.post("/generate")
async def generate_card(request: GenerateRequest):
    """Endpoint to trigger card generation by directly calling MCP tools."""
    username = request.username
    if not username:
        raise HTTPException(status_code=400, detail="Username is required")

    try:
        logger.info(f"Starting card generation for user: {username}")
        
        # Step 1: Scrape GitHub
        logger.info(f"Step 1: Scraping GitHub for {username}")
        github_data = scrape_github(username)
        
        if "error" in github_data:
            logger.error(f"GitHub scraping error: {github_data['error']}")
            raise HTTPException(status_code=400, detail=github_data["error"])
        
        logger.info(f"Step 1 Complete: GitHub data retrieved")
        
        # Step 2: Analyze Profile
        logger.info(f"Step 2: Analyzing profile for {username}")
        analysis = analyze_profile(github_data)
        logger.info(f"Step 2 Complete: Profile analyzed")
        
        # Step 3: Generate HTML Card
        logger.info(f"Step 3: Generating HTML card for {username}")
        html_content = generate_card_html(username, github_data, analysis)
        logger.info(f"Step 3 Complete: HTML generated")
        
        # Step 4: Save Card
        logger.info(f"Step 4: Saving card for {username}")
        card_path = save_card(username, html_content)
        logger.info(f"Step 4 Complete: Card saved to {card_path}")
        
        logger.info(f"Successfully generated card for {username}")
        
        return {
            "username": username,
            "card_url": card_path,
            "html": html_content,
            "agent_message": f"Successfully generated dev card for {username}"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in generate_card: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

@app.get("/card/{username}", response_class=HTMLResponse)
async def get_card(username: str):
    """Serve the saved HTML card."""
    full_path = os.path.join(CARDS_DIR, f"{username}.html")
    if os.path.exists(full_path):
        with open(full_path, "r", encoding="utf-8") as f:
            return f.read()
    raise HTTPException(status_code=404, detail="Card not found")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
