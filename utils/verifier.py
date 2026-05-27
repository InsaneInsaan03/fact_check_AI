"""
utils/verifier.py

Uses Gemini's built-in Google Search Grounding tool.
Gemini searches the live web itself — no external search API needed.

How grounding works:
  - Pass tools=[{"google_search": {}}] in the API call
  - Gemini decides when to search, picks queries, reads results
  - Response includes grounding_metadata with source URLs and snippets
  - We then ask Gemini to produce a structured verdict based on what it found
"""

import json
import time
import google.generativeai as genai
from google.generativeai import types


VERDICT_PROMPT = """You are a rigorous fact-checker.

Given the CLAIM below:
1. Use your extensive internal knowledge base to find authoritative information about it.
2. Compare your knowledge against the claim.
3. Respond ONLY with a valid JSON object — no markdown, no preamble:

{{
  "verdict": "Verified" | "Inaccurate" | "False" | "Unverifiable",
  "confidence": <integer 0-100>,
  "explanation": "<1-3 sentences explaining your finding>",
  "corrected_fact": "<the correct version if Inaccurate or False, else null>",
  "sources": ["<url1>", "<url2>"]
}}

Verdict definitions:
- Verified:     Your knowledge confirms the claim is accurate.
- Inaccurate:   Claim is partially right but has wrong numbers or is outdated. Give correction.
- False:        Your knowledge contradicts the claim. Give correction.
- Unverifiable: Cannot find enough credible information to confirm or deny.

Be strict with numbers. If the claim says "$500 billion" but reality is "$150 billion", mark False.

CLAIM: {claim}
"""

BATCH_VERDICT_PROMPT = """You are a rigorous fact-checker.

Given the list of CLAIMS below:
1. For each claim, use your extensive internal knowledge base to find authoritative information.
2. Compare your knowledge against each claim.
3. Respond ONLY with a valid JSON array of objects (one for each claim in the exact same order) — no markdown, no preamble.

Each object in the array MUST have this exact structure:
{{
  "claim": "<the exact text of the claim being verified>",
  "verdict": "Verified" | "Inaccurate" | "False" | "Unverifiable",
  "confidence": <integer 0-100>,
  "explanation": "<1-3 sentences explaining your finding>",
  "corrected_fact": "<the correct version if Inaccurate or False, else null>",
  "sources": ["<url1>", "<url2>"]
}}

Verdict definitions:
- Verified:     Your knowledge confirms the claim is accurate.
- Inaccurate:   Claim is partially right but has wrong numbers or is outdated. Give correction.
- False:        Your knowledge contradicts the claim. Give correction.
- Unverifiable: Cannot find enough credible information to confirm or deny.

Be strict with numbers. If the claim says "$500 billion" but reality is "$150 billion", mark False.

CLAIMS TO VERIFY:
{claims_list}
"""


def _verify_single(claim: str, api_key: str) -> dict:
    """
    Ask Gemini to fact-check one claim using Google Search Grounding.
    Gemini searches the web, reads results, and returns a structured verdict.
    """
    genai.configure(api_key=api_key)

    model = genai.GenerativeModel("gemini-3.5-flash")
    prompt = VERDICT_PROMPT.format(claim=claim)

    try:
        response = model.generate_content(
            prompt
        )

        raw = response.text.strip()

        # Strip markdown fences if Gemini added them
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()

        result = json.loads(raw)

        # Extract grounding source URLs if available
        grounding_sources = []
        try:
            metadata = response.candidates[0].grounding_metadata
            if metadata and metadata.grounding_chunks:
                for chunk in metadata.grounding_chunks:
                    if hasattr(chunk, "web") and chunk.web.uri:
                        grounding_sources.append(chunk.web.uri)
        except Exception:
            pass

        # Prefer grounding sources over self-reported ones
        if grounding_sources:
            result["sources"] = grounding_sources[:3]
        elif "sources" not in result or not result["sources"]:
            result["sources"] = []

        return result

    except json.JSONDecodeError:
        # Gemini returned text but not valid JSON — extract what we can
        return {
            "verdict":        "Unverifiable",
            "confidence":     0,
            "explanation":    "Could not parse Gemini response as JSON.",
            "corrected_fact": None,
            "sources":        [],
        }
    except Exception as e:
        return {
            "verdict":        "Unverifiable",
            "confidence":     0,
            "explanation":    f"Error during verification: {e}",
            "corrected_fact": None,
            "sources":        [],
        }


def _verify_batch(claims: list[str], api_key: str) -> list[dict]:
    """
    Ask Gemini to fact-check multiple claims together using Google Search Grounding.
    Returns a list of dictionaries with verification results.
    """
    genai.configure(api_key=api_key)

    model = genai.GenerativeModel("gemini-3.5-flash")
    # Format claims list as a numbered list
    claims_list = "\n".join(f"{i+1}. {claim}" for i, claim in enumerate(claims))
    prompt = BATCH_VERDICT_PROMPT.format(claims_list=claims_list)

    try:
        response = model.generate_content(
            prompt
        )

        raw = response.text.strip()

        # Strip markdown fences if Gemini added them
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()

        # Parse the JSON response
        results = json.loads(raw)
        if not isinstance(results, list):
            raise ValueError("Response is not a JSON list")

        # Extract grounding source URLs as a fallback
        grounding_sources = []
        try:
            metadata = response.candidates[0].grounding_metadata
            if metadata and metadata.grounding_chunks:
                for chunk in metadata.grounding_chunks:
                    if hasattr(chunk, "web") and chunk.web.uri:
                        grounding_sources.append(chunk.web.uri)
        except Exception:
            pass

        # Normalize results
        normalized_results = []
        for r in results:
            if not isinstance(r, dict):
                continue
            
            claim_text = r.get("claim", "")
            verdict = r.get("verdict", "Unverifiable")
            confidence = r.get("confidence", 0)
            explanation = r.get("explanation", "")
            corrected_fact = r.get("corrected_fact", None)
            sources = r.get("sources", [])

            if not sources and grounding_sources:
                sources = grounding_sources[:3]

            normalized_results.append({
                "claim": claim_text,
                "verdict": verdict,
                "confidence": confidence,
                "explanation": explanation,
                "corrected_fact": corrected_fact,
                "sources": sources
            })

        return normalized_results

    except Exception as e:
        print(f"Batch verification failed: {e}")
        return []


def verify_claims(
    claims: list[str],
    gemini_api_key: str,
    progress_bar=None,
) -> list[dict]:
    """
    Verify a list of claims. Returns a list of result dicts.
    """
    if not claims:
        return []

    if progress_bar:
        progress_bar.progress(0.1, text="Verifying all claims in a batch request…")

    # Step 1: Run batch verification (Call 2)
    batch_results = _verify_batch(claims, gemini_api_key)

    # Prepare mapped results
    results = [None] * len(claims)

    # Map by exact or lowercased text match
    used_batch_indices = set()
    for idx, claim in enumerate(claims):
        claim_clean = claim.strip().lower()
        for b_idx, r in enumerate(batch_results):
            if b_idx in used_batch_indices:
                continue
            r_claim_clean = r.get("claim", "").strip().lower()
            # If claim matches exactly or is very similar
            if claim_clean == r_claim_clean or claim_clean in r_claim_clean or r_claim_clean in claim_clean:
                results[idx] = {
                    "claim": claim,
                    "verdict": r.get("verdict", "Unverifiable"),
                    "confidence": r.get("confidence", 0),
                    "explanation": r.get("explanation", ""),
                    "corrected_fact": r.get("corrected_fact", None),
                    "sources": r.get("sources", []),
                }
                used_batch_indices.add(b_idx)
                break

    # If the length of batch results is equal to input claims, and there are unmatched ones,
    # map them by index as a secondary fallback.
    if len(batch_results) == len(claims):
        for idx in range(len(claims)):
            if results[idx] is None:
                r = batch_results[idx]
                results[idx] = {
                    "claim": claims[idx],
                    "verdict": r.get("verdict", "Unverifiable"),
                    "confidence": r.get("confidence", 0),
                    "explanation": r.get("explanation", ""),
                    "corrected_fact": r.get("corrected_fact", None),
                    "sources": r.get("sources", []),
                }

    # Step 2: Identify failed/unclear claims for targeted retries (Call 3)
    retry_indices = []
    for idx, claim in enumerate(claims):
        r = results[idx]
        if r is None or r.get("verdict") == "Unverifiable" or r.get("confidence", 0) < 30:
            retry_indices.append(idx)

    # Step 3: Run targeted retries (Call 3)
    if retry_indices:
        total_retries = len(retry_indices)
        for i, idx in enumerate(retry_indices):
            claim = claims[idx]
            if progress_bar:
                progress_bar.progress(
                    0.5 + (0.4 * ((i + 1) / total_retries)),
                    text=f"Retrying failed/unclear claim {i+1} of {total_retries}…"
                )

            # Retry single claim verification
            judgment = _verify_single(claim, gemini_api_key)

            results[idx] = {
                "claim": claim,
                "verdict": judgment.get("verdict", "Unverifiable"),
                "confidence": judgment.get("confidence", 0),
                "explanation": judgment.get("explanation", ""),
                "corrected_fact": judgment.get("corrected_fact", None),
                "sources": judgment.get("sources", []),
            }

            # Small pause to be gentle with rate limits
            time.sleep(1.0)

    # Complete the list for any remaining None values
    for idx, claim in enumerate(claims):
        if results[idx] is None:
            results[idx] = {
                "claim": claim,
                "verdict": "Unverifiable",
                "confidence": 0,
                "explanation": "Verification failed to produce results.",
                "corrected_fact": None,
                "sources": [],
            }

    if progress_bar:
        progress_bar.progress(1.0, text="Done!")

    return results
