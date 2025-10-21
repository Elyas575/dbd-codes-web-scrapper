import requests
from bs4 import BeautifulSoup
from datetime import date

# --- Global Configuration ---
# Set a longer timeout to handle slow servers (increased from 15 to 30 seconds)
REQUEST_TIMEOUT = 30


# --- Site-Specific Parser Functions ---

def parse_pcgamesn_list(soup, config):
    """Parser for PCGamesN's list-based structure (ul/li)."""
    codes_data = {'active_codes': [], 'evergreen_codes': []}

    def find_and_extract(selector_config, code_list):
        """Helper to find the section marker and extract codes from the following <ul>."""
        if not selector_config:
            return

        # Find the element (e.g., p, h3) that marks the start of the codes list
        marker_element = soup.find(
            selector_config['type'],
            # Use a lambda function to check if the string content contains the target text
            string=lambda text: text and selector_config['string'] in text
        )

        if marker_element:
            # Use find_next() instead of find_next_sibling() for more robust traversal.
            # This is crucial for handling variable whitespace, comments, or non-tag elements
            # between the header and the target list.
            codes_ul = marker_element.find_next('ul')

            if codes_ul:
                for li in codes_ul.find_all('li'):
                    try:
                        # Use the site-specific processor function defined in the config
                        code, reward = config['processor'](li)
                        code_list.append({'code': code.strip(), 'reward': reward.strip()})
                    except Exception as e:
                        # Log or handle exceptions for malformed list items if necessary
                        # print(f"Error processing list item: {e}")
                        pass

    # 1. Extract Active Codes
    find_and_extract(config['active_codes_selector'], codes_data['active_codes'])

    # 2. Extract Evergreen Codes
    find_and_extract(config.get('evergreen_codes_selector'), codes_data['evergreen_codes'])

    return codes_data


def parse_destructoid_table(soup, config=None):
    """Parser for Destructoid's table-based structure (table/tr/td)."""
    codes = []

    # Find the main table containing the codes
    codes_table = soup.find('table', class_='codes-table')

    if not codes_table:
        return {'active_codes': [], 'evergreen_codes': []}

    # Iterate through all table rows (tr)
    for row in codes_table.find_all('tr', class_='code-row'):
        # Extract code from the span with class 'code-text'
        code_span = row.find('span', class_='code-text')
        code = code_span.get_text(strip=True) if code_span else "Unknown Code"

        # Extract reward from the span with class 'description-text'
        reward_span = row.find('span', class_='description-text')
        reward = reward_span.get_text(strip=True) if reward_span else "Unknown Reward"

        codes.append({'code': code.strip(), 'reward': reward.strip()})

    return {'active_codes': codes, 'evergreen_codes': []}


# --- Configuration Section ---
# Define a dictionary for each site's unique extraction details.
SITE_CONFIGS = {
    "PCGamesN": {
        "url": "https://www.pcgamesn.com/dead-by-daylight/dbd-codes",
        "parser_func": parse_pcgamesn_list,  # Use the list-based parser
        "active_codes_selector": {'type': 'p', 'string': 'active Dead by Daylight codes'},
        "evergreen_codes_selector": {'type': 'h3', 'string': 'evergreen and Pride'},
        # Processor: Finds the bolded code and extracts the reward by stripping the code.
        "processor": lambda li: (
            li.find(['b', 'strong']).get_text(strip=True) if li.find(['b', 'strong']) else li.get_text().split('—', 1)[
                0].strip(),
            li.get_text().replace(
                li.find(['b', 'strong']).get_text(strip=True) if li.find(['b', 'strong']) else
                li.get_text().split('—', 1)[0].strip(),
                ''
            ).strip(' -:—').strip()
        )
    },
    "Destructoid": {
        "url": "https://www.destructoid.com/dead-by-daylight-codes/",
        "parser_func": parse_destructoid_table,
    },
    "GameSpot": {
        "url": "https://www.gamespot.com/articles/all-dbd-codes-for-free-bloodpoints-rift-fragments-cosmetics-badges-and-more/1100-6530193/",
        "parser_func": parse_pcgamesn_list,
        "active_codes_selector": {'type': 'p', 'string': 'The currently active Dead by Daylight codes are:'},
        "evergreen_codes_selector": None,
        "processor": lambda li: (
            li.find(['b', 'strong']).get_text(strip=True) if li.find(['b', 'strong']) else li.get_text().split('—', 1)[
                0].strip(),
            li.get_text().replace(
                li.find(['b', 'strong']).get_text(strip=True) if li.find(['b', 'strong']) else
                li.get_text().split('—', 1)[0].strip(),
                ''
            ).strip(' -:—').strip()
        )
    },
    "ProGameGuides": {
        "url": "https://progameguides.com/dead-by-daylight/dead-by-daylight-codes/",
        "parser_func": parse_pcgamesn_list,
        "active_codes_selector": {'type': 'h3', 'string': 'codes (Working)'},
        "evergreen_codes_selector": None,
        "processor": lambda li: (
            li.find(['b', 'strong']).get_text(strip=True) if li.find(['b', 'strong']) else li.get_text().split('—', 1)[
                0].strip(),
            li.get_text().replace(
                li.find(['b', 'strong']).get_text(strip=True) if li.find(['b', 'strong']) else
                li.get_text().split('—', 1)[0].strip(),
                ''
            ).strip(' -:—').strip()
        )
    }
}


# -----------------------------

def extract_codes_from_site(site_name, config):
    """
    Scrapes codes from a single site using its configured parser function.
    Returns a dictionary of codes found for that site.
    """
    url = config['url']
    headers = {'User-Agent': 'Mozilla/5.0'}

    print(f"-> Fetching codes from {site_name} at {url}...")

    try:
        # Use the global REQUEST_TIMEOUT constant
        response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"   Error fetching {site_name}: {e}")
        return {'active_codes': [], 'evergreen_codes': []}

    soup = BeautifulSoup(response.content, 'html.parser')

    # Call the site-specific parser function
    parser = config.get('parser_func')
    if parser:
        return parser(soup, config)
    else:
        print(f"   Error: No parser function defined for {site_name}.")
        return {'active_codes': [], 'evergreen_codes': []}


def extract_all_dbd_codes():
    """Iterates through all configured sites and extracts codes."""
    all_codes = {}
    for site_name, config in SITE_CONFIGS.items():
        all_codes[site_name] = extract_codes_from_site(site_name, config)
    return all_codes


# --------------------------------------------------------------------------------

def write_codes_to_file(all_codes_data, filename="dbd_codes_aggregated.txt"):
    """
    Writes the extracted codes from all sites to a text file.
    """
    # Get today's date in MM/DD/YYYY format
    today = date.today().strftime("%m/%d/%Y")

    print(f"\nAttempting to write aggregated codes (as of {today}) to **{filename}**...")

    try:
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(f"🎮 AGGREGATED DEAD BY DAYLIGHT CODES - Date: {today} 🎮\n")
            f.write("=================================================================\n\n")

            for site_name, codes_data in all_codes_data.items():
                url = SITE_CONFIGS[site_name]['url']
                active_codes = codes_data.get('active_codes', [])  # Retrieve once here

                f.write(f"##########################################\n")
                f.write(f"## 🌐 CODES FROM: {site_name.upper()} ({url})\n")
                f.write(f"##########################################\n\n")

                # NEW SECTION: Write Newest Codes (first 3)
                f.write(f"### Newest codes on site:\n")
                newest_codes = active_codes[:3]

                if newest_codes:
                    for i, item in enumerate(newest_codes):
                        # Use 1-based indexing for the numbered list
                        f.write(f" {i + 1}. CODE: {item['code']} - REWARD: {item['reward']}\n")
                else:
                    f.write("   Not enough active codes found to display the newest three.\n")

                f.write("\n")  # Add a newline for separation

                # Existing: Write Active Codes (the full list)
                f.write(f"### ACTIVE DBD CODES:\n")

                if active_codes:
                    for item in active_codes:
                        f.write(f"   CODE: {item['code']} - REWARD: {item['reward']}\n")
                else:
                    f.write("   No active codes found or failed to extract.\n")

                    # Write Evergreen & Pride Codes (if any were found)
                evergreen_codes = codes_data.get('evergreen_codes', [])
                if evergreen_codes:
                    f.write(f"\n### 🌈 EVERGREEN & PRIDE CODES:\n")
                    for item in evergreen_codes:
                        f.write(f"   CODE: {item['code']} - REWARD: {item['reward']}\n")

                f.write("\n" + "-" * 50 + "\n\n")

        print(f"✅ Successfully wrote codes to **{filename}**.")
    except IOError as e:
        print(f"❌ Error writing to file: {e}")


if __name__ == '__main__':
    codes = extract_all_dbd_codes()
    write_codes_to_file(codes)