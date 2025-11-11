import base64
from bs4 import BeautifulSoup
import re

def main():
    print("Simple Parsing Test for silaju-project!")

    # Load entire file content as a single string
    with open('test-snippet-html.txt', 'r') as file:
        html_snippet = file.read()

    # print(html_snippet)

    blocks = extract_therundownai_content_blocks(html_snippet)

    print(blocks)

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

                if td.find('table'):
                    insidetable = td.find('table')
                    if insidetable.find('img'):
                        continue
                
                text = ''
                spantext = ''

                for paratextblock in td.find_all('p'):
                    # Get the complete text from the <p> tag and all its children.
                    # 1. strip=True removes leading/trailing whitespace from each text segment.
                    # 2. separator=' ' ensures there is a single space between the text from adjacent tags.
                    full_paratext = paratextblock.get_text(strip=True, separator=' ')

                    # Append the result to your main 'text' variable
                    text = text + ' ' + full_paratext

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


if __name__ == "__main__":
    main()