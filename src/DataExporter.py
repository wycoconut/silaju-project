import pandas as pd
from typing import List, Any

# Define the type for the data array for better type hinting
ArrayType = List[List[Any]]

def export_to_excel(data: ArrayType, columns: List[str], filename: str = 'exported_data.xlsx') -> None:
    """
    Exports a 2D array (list of lists) with corresponding column headers 
    to a specified Excel (.xlsx) file using the Pandas library.

    Args:
        data: The data to export, structured as a list of rows (e.g., [[val1, val2], [val3, val4]]).
        columns: A list of column names (headers).
        filename: The desired name for the output Excel file. Defaults to 'exported_data.xlsx'.
    
    Raises:
        ValueError: If the number of columns does not match the width of the data rows.
    """
    
    if data and len(columns) != len(data[0]):
        raise ValueError("The number of column headers must match the number of elements in each data row.")

    try:
        # 1. Convert the array-like data into a Pandas DataFrame
        df = pd.DataFrame(data, columns=columns)

        # 2. Export the DataFrame to an Excel file
        # index=False prevents Pandas from writing the internal row numbers (0, 1, 2...)
        df.to_excel(filename, index=False)
        
        print(f"✅ Success: Data exported to '{filename}'")

    except Exception as e:
        print(f"❌ Error during Excel export: {e}")
        # Optionally re-raise the exception if the application needs to handle it further
        # raise

if __name__ == '__main__':
    # --- Example Usage when running the script directly ---
    print("--- Running example usage ---")

    # 1. Define the columns
    report_columns = ['Block Header', 'Block Description', 'Status']

    # 2. Define the array data (list of lists, or list of tuples)
    # This simulates the data you collected in your loop
    report_data = [
        ['The Rundown', 'OpenAI CFO Sarah Friar reversed course...', 'Completed'],
        ['Market Update', 'Stocks closed slightly lower after Fed minutes.', 'Pending'],
        ['Tech News', 'Apple released a new chip architecture.', 'Completed']
    ]

    # 3. Call the export function
    export_to_excel(report_data, report_columns, 'data_export_sample.xlsx')

    # Example of invalid data (will raise a ValueError)
    invalid_data = [['Test', 'Value', 'Extra'], ['Short']]
    # export_to_excel(invalid_data, report_columns, 'error.xlsx')
    
    print("-----------------------------")

    