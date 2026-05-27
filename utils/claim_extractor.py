import json
import google.generativeai as genai

SYSTEM = """You are a precise claim-extraction engine.

Extract ONLY specific, verifiable factual claims from the document.

INCLUDE: statistics, percentages, financial figures, dates, market sizes,
user/customer counts, technical specs, company facts with numbers,
research findings with specific data.

EXCLUDE: opinions, vague predictions, marketing fluff, subjective statements.

Return ONLY a valid JSON array of strings. No markdown, no preamble.
Example: ["GPT-4 was released in March 2023.", "OpenAI raised $10 billion from Microsoft."]
"""


def extract_claims(text: str, api_key: str, max_claims: int = 10) -> list[str]:
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-3.5-flash", system_instruction=SYSTEM)

    trimmed = text[:8000]
    prompt  = f"Extract up to {max_claims} verifiable factual claims.\n\nDOCUMENT:\n{trimmed}"

    response = model.generate_content(prompt)
    raw = response.text.strip()

    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    try:
        claims = json.loads(raw)
    except json.JSONDecodeError:
        lines = [l.strip().strip('",[]') for l in raw.split("\n") if l.strip().strip('",[]')]
        claims = [l for l in lines if len(l) > 15]

    seen, unique = set(), []
    for c in claims:
        if isinstance(c, str) and c.strip() and c not in seen:
            seen.add(c)
            unique.append(c.strip())

    return unique[:max_claims]
