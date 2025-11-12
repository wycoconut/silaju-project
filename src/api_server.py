import joblib
import pandas as pd
import numpy as np
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Dict, List, Any
from supabase import create_client, Client
import json

# --- CONFIGURATION ---
# NOTE: Replace the timestamp placeholder with your actual timestamp
MODEL_TIMESTAMP = '20251112_093029'

MODEL_PATH = f'models/multi_label_classifier_{MODEL_TIMESTAMP}.joblib'
VECTORIZER_PATH = f'models/tfidf_vectorizer_{MODEL_TIMESTAMP}.joblib'
LABEL_COLUMNS = ['is_creative', 'is_enthusiast', 'is_business', 'is_ecomm', 'is_policy']

CREDENTIALS_FILE = ".config/credentials.json"
SUPABASE_TABLE_NAME = "email_data" 
# ---------------------

# --- GLOBAL ARTIFACTS ---
classifier = None
vectorizer = None
supabase_client: Client = None 
# ------------------------

# Initialize FastAPI app
app = FastAPI(
    title="SILAJU Multi-Label Text Classifier API",
    description="Serves predictions from the trained SILAJU OneVsRestClassifier model and retrieves data from Supabase.",
    version="1.0.0"
)

# --- Pydantic Data Structures ---

# Input structure for the prediction endpoint
class PredictionInput(BaseModel):
    """Input payload must contain a single description string."""
    description: str

# Output structure for the prediction endpoint (Dict of {label: value})
class PredictionOutput(BaseModel):
    """Output payload contains the predicted binary labels."""
    is_creative: int
    is_enthusiast: int
    is_business: int
    is_ecomm: int
    is_policy: int

class SupabaseConfig(BaseModel):
    URL: str
    KEY: str

def load_supabase_config():
    """Loads Supabase credentials from the configuration file."""
    try:
        with open(CREDENTIALS_FILE, 'r') as f:
            credentials = json.load(f)
            supabase_config = credentials.get("supabase", {})
            return SupabaseConfig(URL=supabase_config.get("URL"), KEY=supabase_config.get("KEY"))
    except Exception as e:
        print(f"Error loading Supabase config: {e}")
        return None

# --- Startup Event Handler ---

@app.on_event("startup")
async def load_model_and_clients():
    """Load the model, vectorizer, and initialize the Supabase client."""
    global classifier
    global vectorizer
    global supabase_client
    
    # 1. Load ML Artifacts
    try:
        classifier = joblib.load(MODEL_PATH)
        vectorizer = joblib.load(VECTORIZER_PATH)
        print(f"✅ Model and Vectorizer loaded successfully from {MODEL_TIMESTAMP} files.")
    except Exception as e:
        print(f"❌ ERROR: Failed to load ML artifacts: {e}")

    # 2. Initialize Supabase Client
    config = load_supabase_config()
    if config and config.URL and config.KEY:
        try:
            supabase_client = create_client(config.URL, config.KEY)
            print("✅ Supabase client initialized successfully.")
        except Exception as e:
            print(f"❌ ERROR: Failed to initialize Supabase client: {e}")
    else:
        print("❌ Supabase credentials missing or invalid. Data endpoints will be unavailable.")

# --- REST API Endpoint ---

@app.post("/predict", response_model=PredictionOutput)
def predict_label(input_data: PredictionInput):
    """
    Receives a single text description and returns the 5 predicted binary labels (0 or 1).
    """
    if classifier is None or vectorizer is None:
        raise HTTPException(status_code=500, detail="Model not initialized. Server startup failed to load artifacts.")

    # 1. Prepare data for the vectorizer (must be a list or Series)
    text_to_predict = [input_data.description]
    
    # 2. Transform the text using the trained vectorizer
    X_vectorized = vectorizer.transform(text_to_predict)
    
    # 3. Make prediction
    # Predict returns a NumPy array of shape (1, 5)
    prediction_array = classifier.predict(X_vectorized)[0] 
    
    # 4. Format the result into the Pydantic Output Model
    results = {}
    for i, label in enumerate(LABEL_COLUMNS):
        # Convert NumPy integer to standard Python integer for JSON serialization
        results[label] = int(prediction_array[i])
        
    return results

# --- ENDPOINT TO FETCH RANDOM DATA FROM SUPABASE ---

@app.get("/data/random")
def get_random_description():
    """Fetches a single random description and its ID from the Supabase table."""
    if supabase_client is None:
        raise HTTPException(status_code=500, detail="Supabase client not initialized.")

    try:
        # A simple query to fetch the first row, we'll rely on the client for randomness
        response = (
            supabase_client.table(SUPABASE_TABLE_NAME)
            .select("id, description") # Fetch only the ID and the text description
            .order("id", desc=False)   # Use order by ID (or a similar column) for determinism
            .limit(1)                  # Get only one record
            .execute()
        )
        
        if response.data:
            # Note: This is NOT truly random, but fetches a sample. For real randomness, 
            # you'd use ORDER BY RANDOM() in PostgreSQL.
            return response.data[0]
        else:
            raise HTTPException(status_code=404, detail="No data found in Supabase table.")

    except Exception as e:
        print(f"Supabase data fetch error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to query Supabase: {e}")


# --- NEW ENDPOINT TO FETCH RELATED ARTICLES BASED ON LABELS ---

@app.get("/data/relatedarticles")
def get_related_articles(
    is_creative: int = Query(0, description="Creative label (0 or 1)"),
    is_enthusiast: int = Query(0, description="Enthusiast label (0 or 1)"),
    is_business: int = Query(0, description="Business label (0 or 1)"),
    is_ecomm: int = Query(0, description="E-commerce label (0 or 1)"),
    is_policy: int = Query(0, description="Policy label (0 or 1)"),
    limit: int = Query(10, description="Maximum number of results to return")
) -> List[Dict[str, Any]]:
    """
    Fetches records from the Supabase table where the labels match the query parameters.
    Only includes filters for labels set to 1.
    """
    if supabase_client is None:
        raise HTTPException(status_code=500, detail="Supabase client not initialized.")

    # Start the base query, selecting all relevant columns
    query = supabase_client.table(SUPABASE_TABLE_NAME).select("*")

    # Dynamically apply 'eq' (equals) filters for any label set to 1
    # We use a dictionary to easily iterate through the input parameters and column names
    filters = {
        'is_creative': is_creative,
        'is_enthusiast': is_enthusiast,
        'is_business': is_business,
        'is_ecomm': is_ecomm,
        'is_policy': is_policy
    }

    is_any_filter_active = False
    for column, value in filters.items():
        if value == 1:
            query = query.eq(column, 1)
            is_any_filter_active = True
            
    # If no labels are set to 1, return an empty list or an error, 
    # as querying for "all 0s" might return too many generic results.
    if not is_any_filter_active:
        raise HTTPException(status_code=400, detail="Please set at least one label (e.g., is_creative=1) to filter results.")

    try:
        # Apply the limit and execute
        response = query.limit(limit).execute()
        
        if response.data:
            return response.data
        else:
            raise HTTPException(status_code=404, detail="No articles found matching the specified label combination.")

    except Exception as e:
        print(f"Supabase related articles fetch error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to query Supabase for related articles: {e}")

# --- Health Check Endpoint (Optional but Recommended) ---

@app.get("/health")
def health_check():
    """Simple health check to see if the server is running."""
    status = "OK" if classifier is not None else "Model_Error"
    return {"status": status, "model_timestamp": MODEL_TIMESTAMP}