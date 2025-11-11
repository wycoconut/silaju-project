import os
import pickle
from datetime import datetime, timedelta
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import base64
import json

# If modifying these scopes, delete the file token.pickle.
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

class GmailEmailExtractor:
    def __init__(self, credentials_file='credentials.json', token_file='token.pickle'):
        self.credentials_file = credentials_file
        self.token_file = token_file
        self.service = None

    def authenticate(self):
        """Authenticate with Gmail API"""
        creds = None
        # The token.pickle file stores the user's access and refresh tokens.
        if os.path.exists(self.token_file):
            with open(self.token_file, 'rb') as token:
                creds = pickle.load(token)

        # If there are no (valid) credentials available, let the user log in.
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception as e:
                    print(f"Token refresh failed: {e}")
                    creds = None
            
            if not creds or not creds.valid:
                if not os.path.exists(self.credentials_file):
                    raise FileNotFoundError(
                        "credentials.json file not found. Please download it from Google Cloud Console."
                    )
                
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_file, SCOPES, redirect_uri='http://localhost:54293/')
                creds = flow.run_local_server(port=54293)

            # Save the credentials for the next run
            with open(self.token_file, 'wb') as token:
                pickle.dump(creds, token)

        try:
            self.service = build('gmail', 'v1', credentials=creds)
            return True
        except Exception as e:
            print(f"Failed to build Gmail service: {e}")
            return False

    def search_emails(self, query=None, max_results=100):
        """
        Search for emails using Gmail API
        
        Args:
            query: Custom search query (optional)
            max_results: Maximum number of results to return
            
        Returns:
            List of email message IDs
        """
        if not self.service:
            raise Exception("Not authenticated. Call authenticate() first.")

        try:
            # If no custom query, build a basic query
            if not query:
                query = "is:unread"  # Default to unread emails
            
            results = self.service.users().messages().list(
                userId='me',
                q=query,
                maxResults=max_results
            ).execute()
            
            messages = results.get('messages', [])
            return [msg['id'] for msg in messages]
            
        except HttpError as error:
            print(f"An HTTP error occurred: {error}")
            return []

    def build_search_query(self, subject_keyword=None, start_date=None, end_date=None, 
                          from_email_addresses=None, sender_names=None, 
                          labels=None, subject=None):
        """
        Build a Gmail search query with various filters
        
        Args:
            subject_keyword: keyword to search in subject
            start_date: datetime object for start date
            end_date: datetime object for end date
            email_addresses: list of email addresses to filter by
            sender_names: list of sender names to filter by
            labels: list of labels to filter by (e.g., 'INBOX', 'SPAM')
            subject: subject text to filter by
            
        Returns:
            Search query string
        """
        query_parts = []
        
        # Subject filtering
        if subject_keyword:        
            query_parts.append(f"subject:{subject_keyword}")

        # Date filtering
        if start_date or end_date:
            date_parts = []
            if start_date:
                # Format: YYYY-MM-DD
                formatted_start = start_date.strftime('%Y-%m-%d')
                date_parts.append(f"after:{formatted_start}")
            if end_date:
                # Format: YYYY-MM-DD
                formatted_end = end_date.strftime('%Y-%m-%d')
                date_parts.append(f"before:{formatted_end}")
            query_parts.append(" ".join(date_parts))
        
        # Email address filtering (FROM)
        if from_email_addresses:
            addresses = " OR ".join(from_email_addresses)
            query_parts.append(f"from:({addresses})")
        
        # Sender name filtering
        if sender_names:
            sender_parts = []
            for name in sender_names:
                # This matches the sender's name field
                sender_parts.append(f"from:{name}")
            query_parts.append(" ".join(sender_parts))
        
        # Label filtering
        if labels:
            label_parts = []
            for label in labels:
                label_parts.append(f"label:{label}")
            query_parts.append(" ".join(label_parts))
        
        # Subject filtering
        if subject:
            query_parts.append(f"subject:{subject}")
        
        # Combine all parts with AND logic
        if query_parts:
            return " ".join(query_parts)
        else:
            return "is:unread"  # Default query

    def fetch_emails(self, email_ids, include_body=True):
        """
        Fetch email details by IDs
        
        Args:
            email_ids: List of email message IDs
            include_body: Whether to fetch full body content
            
        Returns:
            List of email dictionaries
        """
        if not self.service:
            raise Exception("Not authenticated. Call authenticate() first.")

        emails = []
        
        for email_id in email_ids:
            try:
                # Fetch email metadata
                message = self.service.users().messages().get(
                    userId='me',
                    id=email_id,
                    format='metadata' if not include_body else 'full'
                ).execute()
                
                # Parse email details
                email_info = self._parse_email_message(message)
                emails.append(email_info)
                
            except HttpError as error:
                print(f"An HTTP error occurred while fetching email {email_id}: {error}")
                continue
            except Exception as e:
                print(f"Failed to parse email {email_id}: {e}")
                continue
                
        return emails

    def _parse_email_message(self, message):
        """Parse Gmail API message into dictionary"""
        # Extract basic information
        email_data = {
            'id': message['id'],
            'threadId': message.get('threadId', ''),
            'labelIds': message.get('labelIds', []),
            'snippet': message.get('snippet', ''),
            'sizeEstimate': message.get('sizeEstimate', 0)
        }
        
        # Extract headers
        headers = {}
        for header in message.get('payload', {}).get('headers', []):
            name = header.get('name', '')
            value = header.get('value', '')
            headers[name] = value
        
        # Extract subject, sender, recipient
        email_data['subject'] = headers.get('Subject', '')
        email_data['from'] = headers.get('From', '')
        email_data['to'] = headers.get('To', '')
        email_data['cc'] = headers.get('Cc', '')
        email_data['bcc'] = headers.get('Bcc', '')
        email_data['date'] = headers.get('Date', '')
        
        # Extract body content if available
        email_data['body'] = self._extract_body(message)
        
        # Extract attachments
        email_data['attachments'] = self._extract_attachments(message)
        
        return email_data

    def _extract_body(self, message):
        """Extract body content from message"""
        body = ""
        
        payload = message.get('payload', {})
        
        # Get the first part of the message (usually text/plain or text/html)
        if 'parts' in payload:
            # Handle multipart messages
            for part in payload['parts']:
                if part.get('mimeType', '').startswith('text/'):
                    # Get the body content
                    if 'body' in part and 'data' in part['body']:
                        raw_data = part['body']['data']
                        # Decode base64 data
                        try:
                            decoded_data = base64.urlsafe_b64decode(raw_data)
                            body = decoded_data.decode('utf-8', errors='ignore')
                        except Exception as e:
                            print(f"Failed to decode body: {e}")
        else:
            # Single part message
            if 'body' in payload and 'data' in payload['body']:
                raw_data = payload['body']['data']
                try:
                    decoded_data = base64.urlsafe_b64decode(raw_data)
                    body = decoded_data.decode('utf-8', errors='ignore')
                except Exception as e:
                    print(f"Failed to decode body: {e}")
        
        return body

    def _extract_attachments(self, message):
        """Extract attachment information"""
        attachments = []
        
        payload = message.get('payload', {})
        
        # Handle multipart messages
        if 'parts' in payload:
            for part in payload['parts']:
                if part.get('filename'):
                    attachment_info = {
                        'filename': part['filename'],
                        'size': part.get('body', {}).get('size', 0),
                        'mimeType': part.get('mimeType', '')
                    }
                    attachments.append(attachment_info)
        
        return attachments

    def extract_filtered_emails(self, subject_keyword=None, start_date=None, end_date=None,
                              from_email_addresses=None, sender_names=None,
                              labels=None, subject=None, max_results=100):
        """
        Main method to extract filtered emails using Gmail API
        
        Returns:
            List of email dictionaries
        """
        # Build search query
        query = self.build_search_query(
            subject_keyword=subject_keyword,
            start_date=start_date,
            end_date=end_date,
            from_email_addresses=from_email_addresses,
            sender_names=sender_names,
            labels=labels,
            subject=subject
        )
        
        # Search for emails
        email_ids = self.search_emails(query, max_results)
        
        # Fetch email details
        emails = self.fetch_emails(email_ids)
        
        return emails

# Example usage with Google API
if __name__ == "__main__":
    # Initialize the extractor
    extractor = GmailEmailExtractor()
    
    try:
        # Authenticate with Google
        if not extractor.authenticate():
            print("Authentication failed")
            exit(1)
        
        # Example filter criteria
        subject_keyword = "AI"
        start_date = datetime(2023, 1, 1)
        end_date = datetime(2023, 12, 31)
        email_addresses = ["john@example.com", "jane@example.com"]
        sender_names = ["John Doe", "Jane Smith"]
        labels = ["INBOX"]  # Filter by label
        
        # Extract emails with filters
        emails = extractor.extract_filtered_emails(
            start_date=start_date,
            end_date=end_date,
            email_addresses=email_addresses,
            sender_names=sender_names,
            labels=labels,
            max_results=50
        )
        
        # Display results
        print(f"Found {len(emails)} emails")
        for i, email in enumerate(emails[:10]):  # Show first 10 emails
            print(f"\n--- Email {i+1} ---")
            print(f"Subject: {email['subject']}")
            print(f"From: {email['from']}")
            print(f"Date: {email['date']}")
            print(f"Snippet: {email['snippet'][:100]}...")
            if email['attachments']:
                print(f"Attachments: {len(email['attachments'])}")
        
    except Exception as e:
        print(f"Error occurred: {e}")
