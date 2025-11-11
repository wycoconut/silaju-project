import pandas as pd
import json
import os
from pathlib import Path

# File paths
INPUT_FILE = "email_scraping_results.xlsx"

# The column in your CSV that contains the text to be classified
TEXT_COLUMN = 'description'

if __name__ == "__main__":

    # Load the dataset
    df = pd.read_excel(INPUT_FILE)

    # --- Loop through the DataFrame and apply labels ---
    for index, row in df.head(1).iterrows():
        print(f"Processing row {index + 1}/{len(df)}...")
        text_to_label = str(row[TEXT_COLUMN]) # Ensure the text content is a string 
        print(f"Text to classify:\n---\n{text_to_label}\n---")






    
