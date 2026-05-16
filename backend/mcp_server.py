import os
from typing import Dict, List
import requests
import json
import logging
import traceback
from dotenv import load_dotenv
from google import genai
from google.genai import types
from mcp.server.fastmcp import FastMCP

# Setup logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Initialize Google GenAI client
api_key = os.getenv("GOOGLE_API_KEY")
client = None
if not api_key or (api_key.startswith("AIza") and len(api_key) < 20): # Simple check for placeholder
    logger.warning("Valid GOOGLE_API_KEY not found. Gemini features will be disabled.")
else:
    try:
        client = genai.Client(api_key=api_key)
        logger.info("Google GenAI client initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize GenAI client: {e}")

# Initialize FastMCP server
mcp = FastMCP("github-card-generator")
logger.info("FastMCP server initialized")

@mcp.tool()
def scrape_github(username: str) -> Dict:
    """Fetch GitHub statistics and top repositories for a given user."""
    try:
        logger.info(f"Scraping GitHub for user: {username}")
        base_url = f"https://api.github.com/users/{username}"
        headers = {}
        github_token = os.getenv("GITHUB_TOKEN")
        if github_token:
            headers["Authorization"] = f"token {github_token}"
            logger.info("Using GitHub token for authentication")
            
        user_response = requests.get(base_url, headers=headers)
        
        if user_response.status_code != 200:
            logger.error(f"GitHub API error for {username}: {user_response.status_code}")
            return {"error": f"User {username} not found (Status: {user_response.status_code})"}
        
        user_data = user_response.json()
        
        # Fetch repos
        repos_url = f"{base_url}/repos?sort=stars&direction=desc&per_page=10"
        repos_response = requests.get(repos_url, headers=headers)
        repos = repos_response.json() if repos_response.status_code == 200 else []
        
        top_6_repos = []
        languages = {}
        
        for repo in repos[:6]:
            top_6_repos.append({
                "name": repo.get("name"),
                "stars": repo.get("stargazers_count"),
                "language": repo.get("language"),
                "description": repo.get("description")
            })
            lang = repo.get("language")
            if lang:
                languages[lang] = languages.get(lang, 0) + 1

        # Sort languages by usage
        sorted_langs = sorted(languages.items(), key=lambda x: x[1], reverse=True)
        top_langs = [lang[0] for lang in sorted_langs[:5]]

        result = {
            "name": user_data.get("name") or username,
            "bio": user_data.get("bio"),
            "location": user_data.get("location"),
            "public_repos": user_data.get("public_repos"),
            "followers": user_data.get("followers"),
            "avatar_url": user_data.get("avatar_url"),
            "top_6_repos": top_6_repos,
            "top_languages": top_langs
        }
        logger.info(f"Successfully scraped GitHub data for {username}")
        return result
    except Exception as e:
        logger.error(f"Error scraping GitHub: {e}")
        return {"error": str(e)}

@mcp.tool()
def analyze_profile(github_data: Dict) -> Dict:
    """Analyze GitHub data using Gemini to determine developer vibe, skills, and theme."""
    def fallback_analysis() -> Dict:
        top_languages = github_data.get("top_languages", [])
        repos = github_data.get("top_6_repos", [])
        bio = github_data.get("bio") or ""
        name = github_data.get("name") or "This developer"
        top_skills = top_languages or [repo.get("language") for repo in repos if repo.get("language")][:3]
        top_skills = [skill for skill in top_skills if skill] or ["Python", "JavaScript"]
        repo_names = [repo.get("name") for repo in repos if repo.get("name")]
        repo_languages = [repo.get("language") for repo in repos if repo.get("language")]
        primary_language = repo_languages[0] if repo_languages else (top_skills[0] if top_skills else "software")
        summary_bits = [
            f"{name} ({github_data.get('location')})" if github_data.get("location") else name,
            f"builds around {primary_language}" if primary_language else None,
            f"with projects like {', '.join(repo_names[:3])}" if repo_names else None,
        ]
        summary_bits = [bit for bit in summary_bits if bit]
        profile_summary = ". ".join(summary_bits).strip()
        if not profile_summary:
            profile_summary = f"{name} is a developer building practical projects on GitHub."
        return {
            "developer_vibe": bio if isinstance(bio, str) and bio.strip() else f"A developer who builds with {primary_language}.",
            "profile_summary": profile_summary,
            "top_skills": top_skills,
            "fun_fact": f"Top projects include {', '.join(repo_names[:2])}" if repo_names else f"Focused on {primary_language} and shipping steadily.",
            "card_theme": "builder"
        }

    try:
        logger.info("Analyzing GitHub profile")
        
        # Check if there's an error in the github_data
        if "error" in github_data:
            logger.warning(f"GitHub data contains error: {github_data['error']}")
            fallback = fallback_analysis()
            fallback["developer_vibe"] = "Unable to analyze - GitHub profile not accessible"
            fallback["profile_summary"] = "Profile is private or doesn't exist"
            fallback["fun_fact"] = "Profile is private or doesn't exist"
            return fallback

        if not client:
            logger.warning("No Google GenAI client available, using fallback analysis")
            return fallback_analysis()
        
        prompt = f"""
        Analyze the following GitHub profile data and return a JSON object.
        Data: {json.dumps(github_data)}
        
        Return format:
        {{
            "developer_vibe": "1 sentence personality based on repos and bio",
            "profile_summary": "a short plain-English summary of the user based on their repos and bio",
            "top_skills": ["skill1", "skill2", "skill3"],
            "fun_fact": "something clever inferred from their repos",
            "card_theme": "one of: 'hacker', 'builder', 'researcher', 'designer', 'open-source-hero'"
        }}
        """
        
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            )
        )
        
        try:
            result = json.loads(response.text)
            result.setdefault("profile_summary", fallback_analysis()["profile_summary"])
            result.setdefault("top_skills", github_data.get("top_languages", ["Python", "JavaScript", "Unknown"]))
            result.setdefault("fun_fact", "Consistently building and iterating on projects.")
            result.setdefault("card_theme", "builder")
            logger.info("Successfully analyzed profile with Gemini")
            return result
        except json.JSONDecodeError as json_error:
            logger.error(f"Failed to parse Gemini response as JSON: {json_error}")
            return fallback_analysis()
    except Exception as e:
        logger.error(f"Error analyzing profile: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        return fallback_analysis()

@mcp.tool()
def generate_card_html(username: str, github_data: Dict, analysis: Dict) -> str:
    """Generate a self-contained HTML string for a beautiful dev card."""
    try:
        logger.info(f"Generating HTML card for {username}")
        
        # Validate inputs
        if not isinstance(github_data, dict):
            logger.warning(f"github_data is not a dict: {type(github_data)}")
            github_data = {}
        if not isinstance(analysis, dict):
            logger.warning(f"analysis is not a dict: {type(analysis)}")
            analysis = {}
        
        theme = analysis.get("card_theme", "builder")
        
        themes = {
            "hacker": {"bg": "#0d1117", "text": "#58a6ff", "accent": "#238636"},
            "builder": {"bg": "#f6f8fa", "text": "#24292f", "accent": "#0969da"},
            "researcher": {"bg": "#fff", "text": "#1a1a1a", "accent": "#6e40c9"},
            "designer": {"bg": "#fafafa", "text": "#333", "accent": "#bf3989"},
            "open-source-hero": {"bg": "#f0f9ff", "text": "#075985", "accent": "#0ea5e9"}
        }
        
        t = themes.get(theme, themes["builder"])
        
        skills_html = "".join([f'<span class="badge" style="background: {t["accent"]}; color: white;">{skill}</span>' for skill in analysis.get("top_skills", [])])
        
        repos_html = "".join([
            f'<div class="repo"><strong>{r["name"]}</strong> ★{r["stars"]} ({r["language"]})</div>' 
            for r in github_data.get("top_6_repos", [])[:3]
        ])

        html = f"""
        <div class="card" style="background: {t["bg"]}; color: {t["text"]}; border: 1px solid {t["accent"]}; border-radius: 12px; padding: 20px; width: 350px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif;">
            <div style="display: flex; align-items: center; margin-bottom: 15px;">
                <img src="{github_data.get('avatar_url')}" style="width: 60px; height: 60px; border-radius: 50%; border: 2px solid {t['accent']}; margin-right: 15px;">
                <div>
                    <h2 style="margin: 0; font-size: 1.2rem;">{github_data.get('name', username)}</h2>
                    <div style="font-size: 0.8rem; opacity: 0.8;">@{username}</div>
                </div>
            </div>
            <p style="font-size: 0.9rem; line-height: 1.55; margin: 0 0 12px 0; opacity: 0.98; font-weight: 500;">{analysis.get('profile_summary', github_data.get('bio') or 'GitHub profile summary unavailable.')}</p>
            <p style="font-style: italic; font-size: 0.9rem; margin-bottom: 10px;">{analysis.get('developer_vibe', 'A developer')}</p>
            <div style="margin-bottom: 15px;">{skills_html}</div>
            <div style="display: flex; justify-content: space-between; font-size: 0.8rem; margin-bottom: 15px; border-top: 1px solid #ccc; border-bottom: 1px solid #ccc; padding: 5px 0;">
                <span><strong>{github_data.get('public_repos', 0)}</strong> Repos</span>
                <span><strong>{github_data.get('followers', 0)}</strong> Followers</span>
            </div>
            <div style="font-size: 0.85rem;">
                <div style="margin-bottom: 5px; font-weight: bold;">Top Projects:</div>
                {repos_html}
            </div>
            <div style="margin-top: 15px; font-size: 0.75rem; opacity: 0.7; text-align: center;">{analysis.get('fun_fact', 'Great developer')}</div>
            <style>
                .badge {{ display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 0.7rem; margin-right: 5px; }}
                .repo {{ margin-bottom: 3px; font-size: 0.8rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
            </style>
        </div>
        """
        logger.info(f"Successfully generated HTML for {username}")
        return html
    except Exception as e:
        logger.error(f"Error generating card HTML: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise

@mcp.tool()
def save_card(username: str, html: str) -> str:
    """Save the HTML card to a static file and return the relative path."""
    try:
        if not isinstance(username, str) or not isinstance(html, str):
            raise ValueError(f"Invalid input types: username={type(username)}, html={type(html)}")
        
        logger.info(f"Saving card for {username}")
        path = f"static/cards/{username}.html"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        logger.info(f"Successfully saved card to {path}")
        return f"/static/cards/{username}.html"
    except Exception as e:
        logger.error(f"Error saving card: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise

if __name__ == "__main__":
    mcp.run()
