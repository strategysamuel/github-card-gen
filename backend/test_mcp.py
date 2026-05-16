import asyncio
import json
import os
import sys
from mcp_server import scrape_github, generate_card_html
from google.genai import Client

# Ensure API keys are in environment
# These should be set in the environment or .env file
# os.environ["GOOGLE_API_KEY"] = "your_key"
# os.environ["GITHUB_TOKEN"] = "your_token"

async def analyze_profile_test(github_data):
    client = Client()
    
    prompt = f"""
    Analyze the following GitHub profile data and return a JSON object.
    Data: {json.dumps(github_data)}
    
    Return format:
    {{
        "developer_vibe": "1 sentence personality",
        "top_skills": ["skill1", "skill2", "skill3"],
        "fun_fact": "something clever inferred from their repos",
        "card_theme": "one of: hacker, builder, researcher, designer, open-source-hero"
    }}
    """
    
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    
    content = response.text.strip()
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0].strip()
    elif content.startswith("```"):
        content = content.split("```")[1].strip()
        if content.startswith("json"):
            content = content[4:].strip()
    
    if "{" in content and "}" in content:
        start = content.find("{")
        end = content.rfind("}") + 1
        content = content[start:end]

    return json.loads(content)

async def main():
    try:
        print("--- Step 1: Scrape GitHub ---")
        github_data = scrape_github("torvalds")
        if "error" in github_data:
            print(f"FAILURE: {github_data['error']}")
            return
        print("SUCCESS: Data fetched.")

        print("\n--- Step 2: Analyze Profile ---")
        analysis = await analyze_profile_test(github_data)
        print("SUCCESS: Analysis complete.")

        print("\n--- Step 3: Generate Card HTML ---")
        html = generate_card_html("torvalds", github_data, analysis)
        print("SUCCESS: HTML generated.")

        print("\n--- Step 4: Final Results ---")
        print(f"Card Theme: {analysis.get('card_theme')}")
        print(f"Developer Vibe: {analysis.get('developer_vibe')}")
    except Exception as e:
        print(f"\nCRITICAL ERROR: {str(e)}")

if __name__ == "__main__":
    asyncio.run(main())
