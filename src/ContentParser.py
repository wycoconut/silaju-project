import base64
from bs4 import BeautifulSoup
import re

def parse_body(body_data):
    """Decode base64 body data"""
    if 'data' in body_data:
        return base64.urlsafe_b64decode(body_data['data']).decode('utf-8', errors='ignore')
    return ''

def parse_parts(parts):
    """
    Parse email parts and return both plain text and HTML
    """
    plain_text = ''
    html_content = ''
    
    for part in parts:
        mime_type = part.get('mimeType', '')
        
        # Handle nested parts
        if 'parts' in part:
            pt, ht = parse_parts(part['parts'])
            plain_text += pt
            html_content += ht
        
        # Plain text
        elif mime_type == 'text/plain':
            plain_text += parse_body(part.get('body', {}))
        
        # HTML
        elif mime_type == 'text/html':
            html_content += parse_body(part.get('body', {}))
    
    return plain_text, html_content

def get_email_content(service, msg_id):
    """
    Get email content with BeautifulSoup HTML parsing
    """
    try:
        message = service.users().messages().get(
            userId='me', 
            id=msg_id,
            format='full'
        ).execute()
        
        payload = message['payload']
        headers = payload.get('headers', [])
        
        # Extract headers
        subject = ''
        sender = ''
        date = ''
        for header in headers:
            name = header['name']
            if name == 'Subject':
                subject = header['value']
            elif name == 'From':
                sender = header['value']
            elif name == 'Date':
                date = header['value']
        
        # Extract body content
        plain_text = ''
        html_content = ''
        
        if 'parts' in payload:
            plain_text, html_content = parse_parts(payload['parts'])
        else:
            body_data = payload.get('body', {})
            if 'data' in body_data:
                content = parse_body(body_data)
                # Check if it's HTML
                if payload.get('mimeType') == 'text/html':
                    html_content = content
                else:
                    plain_text = content
        
        # Parse HTML with BeautifulSoup
        parsed_content = {
            'id': msg_id,
            'subject': subject,
            'sender': sender,
            'date': date,
            'plain_text': plain_text,
            'html_raw': html_content
        }
        
        # If we have HTML, parse it
        if html_content:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Get clean text from HTML
            parsed_content['text_from_html'] = soup.get_text(separator='\n', strip=True)
            
            # Extract specific elements (examples)
            parsed_content['links'] = extract_links(soup)
            parsed_content['images'] = extract_images(soup)
            
        return parsed_content
    
    except Exception as e:
        print(f'Error parsing email: {e}')
        return None

def extract_links(soup):
    """Extract all links from HTML"""
    links = []
    for link in soup.find_all('a', href=True):
        links.append({
            'text': link.get_text(strip=True),
            'url': link['href']
        })
    return links

def extract_images(soup):
    """Extract all images from HTML"""
    images = []
    for img in soup.find_all('img'):
        images.append({
            'src': img.get('src', ''),
            'alt': img.get('alt', '')
        })
    return images


def parse_email_html_advanced(html_content):
    """
    Advanced HTML parsing examples
    """
    soup = BeautifulSoup(html_content, 'html.parser')
    
    result = {}
    
    # Get clean text
    result['text'] = soup.get_text(separator='\n', strip=True)
    
    # Remove script and style tags before getting text
    for script in soup(['script', 'style']):
        script.decompose()
    result['clean_text'] = soup.get_text(separator='\n', strip=True)
    
    # Extract all links
    result['links'] = [{'text': a.get_text(strip=True), 'url': a.get('href')} 
                       for a in soup.find_all('a', href=True)]
    
    # Extract all images
    result['images'] = [{'src': img.get('src'), 'alt': img.get('alt')} 
                        for img in soup.find_all('img')]
    
    # Extract tables (useful for invoice emails, reports, etc.)
    result['tables'] = extract_tables(soup)
    
    # Find specific content by class or id
    # Example: Extract unsubscribe link
    unsubscribe = soup.find('a', string=lambda text: text and 'unsubscribe' in text.lower())
    if unsubscribe:
        result['unsubscribe_link'] = unsubscribe.get('href')
    
    # Extract email body (often in a specific div)
    body_div = soup.find('div', class_='email-body')  # Adjust based on actual structure
    if body_div:
        result['main_content'] = body_div.get_text(strip=True)
    
    return result

def extract_tables(soup):
    """Extract data from HTML tables"""
    tables = []
    for table in soup.find_all('table'):
        rows = []
        for tr in table.find_all('tr'):
            cells = [td.get_text(strip=True) for td in tr.find_all(['td', 'th'])]
            rows.append(cells)
        tables.append(rows)
    return tables

# ---------------------------------------
# Custom Parsers for Specific Email Types
# ---------------------------------------

#Case 1 : rundownai newsletter

def process_therundownai_email_content(email_html):
    """
    Process email and extract structured content blocks
    """
    blocks = extract_therundownai_content_blocks(email_html)
    
    print(f"Found {len(blocks)} content blocks\n")
    
    for i, block in enumerate(blocks, 1):
        print(f"{'='*80}")
        print(f"Block {i}")
        print(f"{'='*80}")
        print(f"\nHEADER:\n{block['header']}\n")
        print(f"DESCRIPTION:\n{block['description']}\n")
    
    return blocks


def extract_therundownai_content_blocks(html_content):
    """
    Extract content blocks between LATEST DEVELOPMENTS and QUICK HITS
    """
    soup = BeautifulSoup(html_content, 'html.parser')
    content_blocks = []

    # 1. Find all H4 tags in the document
    h4_tags = soup.find_all('h4')

    found_tables = []

    # 2. For each H4, navigate up its parents until you hit a 'table' tag
    for h4 in h4_tags:

        # .find_parents() returns a list of all ancestors that match the criteria, 
        # starting from the closest one.
        parent_tables = h4.find_parents('table')
        
        if parent_tables:
            # The immediate parent table is the first item in the list
            closest_table = parent_tables[0]
            
            # Add to our list if we haven't found this specific table yet
            if closest_table not in found_tables:
                found_tables.append(closest_table)
                print(f"Found a table containing an H4: {closest_table.get('id', 'No ID')}")

    # 3. Process each found table to extract header and description
    for table in found_tables:
        
        h4_tag = table.find('h4')

        if h4_tag:
            block_data = {
                'header': '',
                'description': ''
            }
            
            # Extract header - get text and clean it
            header_text = h4_tag.get_text(separator=' ', strip=True)
            # Remove emoji characters
            header_text = re.sub(r'[^\w\s\-:\'",!?.]', '', header_text)
            block_data['header'] = header_text.strip()
            
            # Extract description from the same table
            description_parts = []
            
            for td in table.find_all('td'):

                # Skip the header row
                if td.find('h4'):
                    continue
                
                # Skip any table row that has image
                if td.find('table'):
                    insidetable = td.find('table')
                    if insidetable.find('img'):
                        continue
                
                text = ''

                for paratextblock in td.find_all('p'):
                    # Get the complete text from the <p> tag and all its children.
                    full_paratext = paratextblock.get_text(strip=True, separator=' ')
                    text = text + ' ' + full_paratext

                # Skip any table row that has image caption
                if "Image source:" in text:
                    continue
                
                if text and len(text) > 10:
                    # Collect the content
                    text = re.sub(r'\s+', ' ', text)
                    description_parts.append(text)
                
            block_data['description'] = ' '.join(description_parts)
            
            # Only add if we have both header and description
            if block_data['header'] and block_data['description']:
                content_blocks.append(block_data)

    return content_blocks





