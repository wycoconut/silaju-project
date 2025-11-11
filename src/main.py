from datetime import datetime
from GmailEmailExtractor import GmailEmailExtractor
from ContentParser import process_therundownai_email_content
from email.utils import parseaddr
from DataExporter import export_to_excel

def main():
    print("Hello from silaju-project!")

    # Initialize extractor
    extractor = GmailEmailExtractor()

    # Define the headers for the Excel file
    COLUMN_HEADERS = ['headline', 'description']
    scraped_data_rows = []   

    # Authenticate (this will open a browser for first-time setup)
    extractor.authenticate()

    # Define filters
    subject_keyword = ""  # subject_keyword = "China\'s open-source AI closes the gap"
    start_date = datetime(2025, 5, 9)
    end_date = datetime(2025, 11, 9)
    email_addresses = ["news@daily.therundown.ai"]
    sender_names = []
    labels = ["Inbox"]

    # Extract filtered emails
    emails = extractor.extract_filtered_emails(
        subject_keyword=subject_keyword,
        start_date=start_date,
        end_date=end_date,
        from_email_addresses=email_addresses,
        sender_names=sender_names,
        labels=labels,
        max_results=50
    )

    # Process results
    for email in emails:
        print(f"Subject: {email['subject']}")
        print(f"From: {email['from']}")
        print(f"Date: {email['date']}")
        print(f"Body: {email['body'][:100]}...")

        # Parse the from header
        name, email_address = parseaddr(email['from'])
        target_email = "news@daily.therundown.ai"

        # Show the Content Blocks
        if email_address == target_email:
            data_blocks = process_therundownai_email_content(email['body'])
            # print(blocks)
            
            # Add to temporary store before Export to excel file
            for block in data_blocks:
                header = block['header']
                description = block['description']
                
                # Append the row data: [value_for_col_1, value_for_col_2]
                scraped_data_rows.append([header, description])

        print("-" * 50)

    # After processing all emails, export the collected data to Excel
    if scraped_data_rows:
        export_to_excel(
            data=scraped_data_rows,
            columns=COLUMN_HEADERS,
            filename='data/raw/email_scraping_results.xlsx'
        )
    else:
        print("No data was collected to export.")

if __name__ == "__main__":
    main()

