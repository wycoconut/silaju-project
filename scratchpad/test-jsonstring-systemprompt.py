import pandas as pd
import json
import os
from pathlib import Path

# Define the classification schema and instructions
CLASSIFICATION_LABELS = {
    "is_creative": "Creative Industry - Implies workflows that involve AI Models, particularly in Image & Video Models (e.g., Midjourney, video generation, content creation tools).",
    "is_enthusiast": "AI Enthusiasts - Implies content that is free, ready to be tried and tested, or related to the latest research, benchmarks, and model releases (e.g., open-source models, new benchmarks, free tools).",
    "is_business": "Business Owners - Implies useful AI Tools For General Productivity, enterprise solutions, or general business application (e.g., productivity suites, project management AI, enterprise adoption).",
    "is_ecomm": "E-commerce/Marketing - Implies AI Tools that can handle 'voluminous' problems, marketing and workflows involving communications (email, WhatsApp, voice, virtual avatars, advertising tech).",
    "is_policy": "Compliance and Policy Makers - Implies content relating to Governance, Regulation, Safety, Ethics, and Case Studies on AI's impact on society or law."
}

if __name__ == "__main__":

    """Calls the OpenRouter API to classify the text."""
    # Create the detailed instruction prompt for the model
    system_prompt = f"""You are an expert multi-label text classifier. Your task is to analyze the user-provided text content and classify it into the following five categories.
    For each category, you MUST output '1' if the text strongly aligns with the description, and '0' otherwise. A single text can belong to multiple categories.

    The categories and their definitions are:
    {json.dumps(CLASSIFICATION_LABELS, indent=4)}

    You MUST return ONLY a single JSON object. DO NOT include any explanatory text, markdown outside the JSON, or preambles.
    The keys of the JSON must be the exact column names: {list(CLASSIFICATION_LABELS.keys())}.
    The values must be strings '0' or '1'.
    """

    print(system_prompt)



    
