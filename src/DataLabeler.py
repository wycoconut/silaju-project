import pandas as pd
import json
import time
import os
from openai import OpenAI
from pathlib import Path

# --- 1. CONFIGURATION ---

# --- API MODE SELECTION ---
# Set to True to use LM Studio (requires LM Studio server running).
# Set to False to use OpenRouter.
USE_LOCAL_AI = True 

# --- FILE PATHS ---
# File paths
CREDENTIALS_FILE = ".config/credentials.json"
INPUT_FILE = "data/raw/email_scraping_results.xlsx"
OUTPUT_FILE = "data/processed/silaju_train_labeled_300.xlsx"

# --- OPENROUTER CONFIG ---
# This is used ONLY when USE_LOCAL_AI is False
OPENROUTER_MODEL_NAME = "openai/gpt-oss-20b:free"
# Other options: "z-ai/glm-4.5-air:free", "mistralai/mistral-small-3.2-24b-instruct:free"

# --- LOCAL AI (LM STUDIO) CONFIG ---
# This is used ONLY when USE_LOCAL_AI is True
# LM Studio's default port is 1234. We use /v1 for OpenAI compatibility.
LOCAL_AI_BASE_URL = "http://localhost:1234/v1"
LOCAL_AI_MODEL_NAME = "llama-3.2-3b-instruct"

# -----------------------------------

# --- GENERAL CONFIG ---
TEXT_COLUMN = 'description'
TIME_DELAY_SECONDS = 1 # Set lower for local AI (e.g., 1 sec) or higher for rate-limited external APIs (e.g., 4 sec).

# Define the classification schema and instructions
CLASSIFICATION_LABELS = {
    "is_creative": "Creative Industry - Implies workflows that involve AI Models, particularly in Image & Video Models (e.g., Midjourney, video generation, content creation tools).",
    "is_enthusiast": "AI Enthusiasts - Implies content that is free, ready to be tried and tested, or related to the latest research, benchmarks, and model releases (e.g., open-source models, new benchmarks, free tools).",
    "is_business": "Business Owners - Implies useful AI Tools For General Productivity, enterprise solutions, or general business application (e.g., productivity suites, project management AI, enterprise adoption).",
    "is_ecomm": "E-commerce/Marketing - Implies AI Tools that can handle 'voluminous' problems, marketing, and workflows involving communications (email, WhatsApp, voice, virtual avatars, advertising tech).",
    "is_policy": "Compliance and Policy Makers - Implies content relating to Governance, Regulation, Safety, Ethics, and Case Studies on AI's impact on society or law."
}

# --- 2. KEY LOADING FUNCTION ---

def load_openrouter_key(file_path):
    """
    Loads the OpenRouter API key from the credentials.json file,
    handling the nested structure under the 'web' key.
    """
    try:
        with open(file_path, 'r') as f:
            credentials = json.load(f)
            
            # FIX: Access the 'web' dictionary and get the key from inside
            web_config = credentials.get("web", {})
            key = web_config.get("OPENROUTER_API_KEY")

            if not key or key == "YOUR_OPENROUTER_API_KEY_HERE":
                print("!!! ERROR: 'OPENROUTER_API_KEY' not found in the 'web' object or is still the placeholder value.")
                print("         Please ensure you have replaced 'YOUR_OPENROUTER_API_KEY_HERE' with your actual key in credentials.json.")
                return None

            return key

    except FileNotFoundError:
        print(f"!!! ERROR: The credentials file '{file_path}' was not found. Please ensure it is in the same folder. !!!")
        return None
    except json.JSONDecodeError:
        print(f"!!! ERROR: Could not decode JSON from '{file_path}'. Check file format. !!!")
        return None
    except Exception as e:
        print(f"An unexpected error occurred while loading credentials: {e}")
        return None

# --- 3. LABELING FUNCTION ---

# Define the expected JSON structure using a schema
LABEL_SCHEMA = {
    "type": "object",
    "properties": {
        "is_creative": {"type": "string", "enum": ["0", "1"], "description": "1 if related to creative AI (image/video/content creation), 0 otherwise."},
        "is_enthusiast": {"type": "string", "enum": ["0", "1"], "description": "1 if related to open-source models, benchmarks, or free tools, 0 otherwise."},
        "is_business": {"type": "string", "enum": ["0", "1"], "description": "1 if related to general productivity, enterprise, or business application tools, 0 otherwise."},
        "is_ecomm": {"type": "string", "enum": ["0", "1"], "description": "1 if related to e-commerce, marketing, or communications workflow tools, 0 otherwise."},
        "is_policy": {"type": "string", "enum": ["0", "1"], "description": "1 if related to governance, regulation, safety, or ethics, 0 otherwise."}
    },
    "required": ["is_creative", "is_enthusiast", "is_business", "is_ecomm", "is_policy"]
}

def get_labels_from_llm(client, model_name, text_content, time_delay):
    """Calls the LLM API (OpenRouter or Local) to classify the text."""
    
    # Dynamic system prompt based on the classification labels
    system_prompt = f"""You are an expert multi-label text classifier. Your task is to analyze the user-provided text content and classify it into the following five categories.
    For each category, you MUST output '1' if the text strongly aligns with the description, and '0' otherwise. A single text can belong to multiple categories.

    The categories and their definitions are:
    {json.dumps(CLASSIFICATION_LABELS, indent=4)}

    You MUST return ONLY a single JSON object. DO NOT include any explanatory text, markdown outside the JSON, or preambles.
    The keys of the JSON must be the exact column names: {list(CLASSIFICATION_LABELS.keys())}.
    The values must be strings '0' or '1'.
    """

    # Manually construct the response_format dictionary to correctly place the schema 
    # This bypasses the unnecessary wrapping done by the older OpenAI library versions.
    correct_response_format = {
        "type": "json_schema",
        "json_schema": {
            "name": "label_schema",
            "schema": LABEL_SCHEMA
        }
    }    

    # Retry logic for handling temporary 429 errors (mainly for external APIs)
    for attempt in range(3):
        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Text to classify:\n---\n{text_content}\n---"}
                ],
                response_format=correct_response_format,                
                temperature=0.0
            )

            json_string = response.choices[0].message.content
            return json.loads(json_string)

        except Exception as e:
            error_msg = str(e)
            if "Error code: 429" in error_msg and attempt < 2:
                print(f"Rate limit hit. Retrying in {time_delay * 2} seconds...")
                time.sleep(time_delay * 2) # Wait longer if a 429 occurs
            else:
                print(f"Error classifying text: {error_msg}")
                # For non-429 or persistent errors, break and return failure
                break
    
    # Return failure result after all attempts
    return {k: '0' for k in CLASSIFICATION_LABELS.keys()}


# --- 4. MAIN PROCESSING LOGIC ---
if __name__ == "__main__":

    client = None
    current_model = None

    if USE_LOCAL_AI:
        # --- LOCAL AI MODE ---
        print(f"🛠️ LOCAL AI MODE ACTIVE: Base URL set to {LOCAL_AI_BASE_URL}")
        print("    Ensure your LM Studio server is running with an appropriate model loaded.")
        client = OpenAI(
            base_url=LOCAL_AI_BASE_URL,
            api_key="lm-studio-key-placeholder" # Key is ignored by LM Studio but required by OpenAI client
        )
        current_model = LOCAL_AI_MODEL_NAME
        # Often local models are faster, so we can reduce the delay here
        TIME_DELAY_SECONDS = 0.5 
    else:
        # --- OPENROUTER MODE ---
        OPENROUTER_API_KEY = load_openrouter_key(CREDENTIALS_FILE)

        if not OPENROUTER_API_KEY:
            print("\nScript aborted. Cannot proceed without a valid OpenRouter key.")
            exit()
        
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=OPENROUTER_API_KEY
        )
        current_model = OPENROUTER_MODEL_NAME
        print(f"✅ OPENROUTER MODE ACTIVE: Using model {current_model}")
        # External APIs require a longer delay to prevent rate limits
        TIME_DELAY_SECONDS = 4

    try:
        # Load the dataset
        df = pd.read_excel(INPUT_FILE)
        print(f"Successfully loaded {len(df)} rows from {INPUT_FILE}.")

        # Initialize the new label columns with '0'
        for col in CLASSIFICATION_LABELS.keys():
            df[col] = '0'

        # --- Loop through the DataFrame and apply labels ---
        print(f"Starting labeling process. Waiting {TIME_DELAY_SECONDS} seconds between calls...")
        for index, row in df.iterrows():
            print(f"Processing row {index + 1}/{len(df)}...")
            text_to_label = str(row[TEXT_COLUMN])

            labels = get_labels_from_llm(client, current_model, text_to_label, TIME_DELAY_SECONDS)

            for col, value in labels.items():
                df.at[index, col] = str(value)

            # Apply the time delay
            time.sleep(TIME_DELAY_SECONDS)

        print("\nLabeling complete.")
        print("--- Example of Labeled Data ---")
        print(df.head()[['headline'] + list(CLASSIFICATION_LABELS.keys())].to_markdown(index=False))

        df.to_excel(OUTPUT_FILE, index=False)
        print(f"\n✅ Success! The labeled data has been exported to '{OUTPUT_FILE}'.")

    except FileNotFoundError:
        print(f"!!! ERROR: Input file '{INPUT_FILE}' not found. Check the file name and path. !!!")
    except Exception as e:
        print(f"An unexpected error occurred during data processing: {e}")

        