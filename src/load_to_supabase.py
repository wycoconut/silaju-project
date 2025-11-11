import pandas as pd
import json
from supabase import create_client, Client

# --- CONFIGURATION ---
CREDENTIALS_FILE = ".config/credentials.json"
INPUT_DATA_PATH = "data/processed/silaju_train_labeled_300.xlsx"
SUPABASE_TABLE_NAME = "email_data" 
# ---------------------

def load_config(file_path):
    """Loads Supabase credentials from the configuration file."""
    try:
        with open(file_path, 'r') as f:
            credentials = json.load(f)
            supabase_config = credentials.get("supabase", {})
            
            url = supabase_config.get("URL")
            key = supabase_config.get("KEY")

            if not url or not key:
                print("!!! ERROR: Supabase 'URL' or 'KEY' not found in .config/credentials.json !!!")
                return None, None

            return url, key

    except FileNotFoundError:
        print(f"!!! ERROR: Credentials file '{file_path}' not found. !!!")
        return None, None
    except json.JSONDecodeError:
        print("!!! ERROR: Could not decode JSON from credentials file. !!!")
        return None, None


def upload_data_to_supabase(supabase: Client, df: pd.DataFrame):
    """Inserts DataFrame rows into the specified Supabase table."""
    
    # Convert DataFrame to a list of dictionaries (required format for Supabase insert)
    data_to_insert = df.to_dict('records')

    print(f"Attempting to insert {len(data_to_insert)} records into '{SUPABASE_TABLE_NAME}'...")

    # NOTE: The insert method will fail if the table structure is not correct or if
    # the table does not exist. Ensure your Supabase table is created first!
    try:
        response = supabase.table(SUPABASE_TABLE_NAME).insert(data_to_insert).execute()
        
        # Supabase Python client returns a response object with data
        if response.data:
             print(f"✅ Successfully inserted {len(response.data)} records.")
        else:
             print(f"⚠️ Insertion returned no data. Check response error: {response.error}")


    except Exception as e:
        print(f"❌ Supabase insertion failed: {e}")
        print("Make sure your table exists and the columns match your Excel file.")


if __name__ == "__main__":
    
    # Load configuration
    SUPABASE_URL, SUPABASE_KEY = load_config(CREDENTIALS_FILE)

    if not SUPABASE_URL:
        print("Script aborted due to missing credentials.")
    else:
        # 1. Initialize Supabase client
        supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
        print("Supabase client initialized.")
        
        # 2. Load data from the processed Excel file
        try:
            df = pd.read_excel(INPUT_DATA_PATH)
            # Ensure the label columns are integers for clean insertion
            LABEL_COLUMNS = ['is_creative', 'is_enthusiast', 'is_business', 'is_ecomm', 'is_policy']
            df[LABEL_COLUMNS] = df[LABEL_COLUMNS].fillna(0).astype(int)
            print(f"Successfully loaded {len(df)} rows from {INPUT_DATA_PATH}.")

            # 3. Upload the data
            upload_data_to_supabase(supabase, df)

        except FileNotFoundError:
            print(f"!!! ERROR: Input file '{INPUT_DATA_PATH}' not found. Check the file name and path. !!!")
        except Exception as e:
            print(f"An unexpected error occurred: {e}")