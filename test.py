import requests                 # for HTTP requests
from bs4 import BeautifulSoup   # for HTML parsing
import json                     # for JSON handling
import csv                      # for CSV file operations
import time                     # for delays 
import logging                  # for logging
from typing import List, Dict   # for type hints 
from datetime import datetime   # for timestamping
import re                       # for regular expressions

# Selenium imports for websites that require JavaScript rendering

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
  
# Configure logging to display info messages
logging.basicConfig(
    
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Main Scraper Class 
class SmartphoneScraper:
    def __init__(self, max_retries=3, retry_delay=2, headless=True):  # Initialize scraper settings and try is set to 3
        self.max_retries = max_retries   # Maximum number of retries for requests
        self.retry_delay = retry_delay   # Delay between retries
        self.session = requests.Session()  # Persistent session for requests
        self.session.headers.update({       
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            
        })     # Default headers for requests to avoid blocks
        self.headless = headless   # Whether to run browser in headless mode
        self.driver = None         # Selenium WebDriver instance

     
    # Setup Selenium WebDriver
    def setup_driver(self):
        logger.info("Setting up Chrome WebDriver...") 
        chrome_options = Options()  # Chrome options for WebDriver
        if self.headless:
            chrome_options.add_argument('--headless')   # Run in headless mode 
        chrome_options.add_argument('--no-sandbox') # Bypass OS security model
        chrome_options.add_argument('--disable-dev-shm-usage')   # Overcome limited resource problems
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')   # Avoid detection
        chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')  # Set user-agent
        
        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            logger.info("✓ WebDriver initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize WebDriver: {str(e)}")
            logger.info("Make sure you have Chrome and ChromeDriver installed")
            raise

    # Fetch page with retries 
    def fetch_page(self, url: str) -> BeautifulSoup:  
        # Fetch a webpage with retries and return BeautifulSoup object
        for attempt in range(self.max_retries):  
            try:
                logger.info(f"Fetching URL: {url} (Attempt {attempt + 1}/{self.max_retries})")
                response = self.session.get(url, timeout=15)
                response.raise_for_status()
                
                logger.info(f"✓ Received {len(response.content)} bytes")
                return BeautifulSoup(response.content, 'html.parser')
                
            except requests.RequestException as e:
                logger.warning(f"Attempt {attempt + 1} failed: {str(e)}")
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay * (attempt + 1))
                else:
                    logger.error(f"Failed to fetch {url} after {self.max_retries} attempts")
                    return None
    
    # Scrape Dubizzle Egypt using Selenium 
    def scrape_dubizzle_egypt(self, max_pages=2) -> List[Dict]:
        logger.info("Starting Dubizzle Egypt scraping with Selenium...")
        
        if not self.driver:
            self.setup_driver()
        
        all_products = []   # List to hold all scraped products
        base_url = "https://www.dubizzle.com.eg/en/mobile-phones-tablets-accessories-numbers/mobile-phones/" # Base URL for Dubizzle Egypt mobile phones
        # Loop through pages
        for page in range(1, max_pages + 1):
            try:
                url = f"{base_url}?page={page}" if page > 1 else base_url
                logger.info(f"Fetching page {page}: {url}")
                
                self.driver.get(url)
                time.sleep(3)  # Wait for initial load
                
                # Wait for listings to load
                try:
                    # Wait until at least one listing is present
                    WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.TAG_NAME, "li"))
                    ) 
                    logger.info("✓ Page loaded, extracting listings...")
                except TimeoutException:
                    logger.warning(f"Timeout waiting for page {page} to load")
                    continue
                
                # Scroll to load more items
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);")
                time.sleep(2)
                
                # Try multiple selectors to find listings
                listings = []
                
                # Method 1: Find by common listing patterns
                selectors = [
                    "li[data-testid*='listing']",
                    "div[data-testid*='listing']",
                    "article",
                    "li.card",
                    "div.listing-card"
                ]
                # Try each selector until we find listings
                for selector in selectors:
                    try:
                        # Find all listing elements
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        if elements:
                            listings = elements # Store found listings
                            logger.info(f"✓ Found {len(listings)} listings using selector: {selector}")
                            break
                    except:
                        continue
                
                if not listings:
                    logger.warning(f"No listings found on page {page}")
                    # Save page source for debugging
                    with open(f'debug_page_{page}.html', 'w', encoding='utf-8') as f:
                        f.write(self.driver.page_source)
                    logger.info(f"Page source saved to debug_page_{page}.html for inspection")
                    continue
                
                # Extract data from each listing
                for idx, listing in enumerate(listings):
                    try:
                        # Get all text content
                        listing_html = listing.get_attribute('innerHTML')
                        listing_text = listing.text
                        
                        # Try to find title/name
                        title = None
                        title_selectors = ['h2', 'h3', '[class*="title"]', '[data-testid*="title"]']
                        for sel in title_selectors:
                            try:
                                title_elem = listing.find_element(By.CSS_SELECTOR, sel)
                                title = title_elem.text.strip()
                                if title and len(title) > 5:
                                    break
                            except:
                                continue
                        
                        # Try to find price
                        price = None
                        price_patterns = [r'EGP\s*[\d,]+', r'[\d,]+\s*EGP', r'E£\s*[\d,]+']
                        for pattern in price_patterns:
                            match = re.search(pattern, listing_text)
                            if match:
                                price = match.group().strip()
                                break
                        
                        # If no regex match, try price selectors
                        if not price:
                            price_selectors = ['[class*="price"]', '[data-testid*="price"]', 'span[class*="amount"]']
                            for sel in price_selectors:
                                try:
                                    price_elem = listing.find_element(By.CSS_SELECTOR, sel)
                                    price = price_elem.text.strip()
                                    if price:
                                        break
                                except:
                                    continue
                        
                        # Try to find URL
                        listing_url = None
                        try:
                            link_elem = listing.find_element(By.TAG_NAME, 'a')
                            listing_url = link_elem.get_attribute('href')
                        except:
                            listing_url = url
                        
                        # Try to find location
                        location = None
                        location_patterns = [r'Cairo|Alexandria|Giza|Luxor|Aswan']
                        location_match = re.search('|'.join(location_patterns), listing_text, re.IGNORECASE)
                        if location_match:
                            location = location_match.group()
                        
                        # Only add if we have at least title or price
                        if title or price:
                            product_data = {
                                'product_name': title or 'N/A',
                                'price': price or 'N/A',
                                'seller': 'Various Sellers',
                                'listing_url': listing_url or url,
                                'location': location or 'Egypt',
                                'source': 'Dubizzle Egypt',
                                'scraped_at': datetime.now().isoformat()
                            }
                            all_products.append(product_data)
                            logger.info(f"✓ [{idx+1}] {title or 'Item'} - {price or 'Price N/A'}")
                    
                    except Exception as e:
                        logger.debug(f"Error parsing listing {idx}: {str(e)}")
                        continue
                
                logger.info(f"Page {page} completed: {len([p for p in all_products if p['source'] == 'Dubizzle Egypt'])} items so far")
                time.sleep(2)  # wait between pages
                
            except Exception as e:
                logger.error(f"Error on page {page}: {str(e)}")
                continue
        
        logger.info(f"Dubizzle Egypt scraping completed: {len(all_products)} total items")
        return all_products
 

    # Scrape Mobiles4Sale Egypt using
    def scrape_mobiles4sale_egypt(self, max_pages=3) -> List[Dict]:
        logger.info("Starting Mobiles4Sale Egypt scraping...")
        all_products = []
        base_url = "https://www.mobiles4sale.com/used/buy/mobiles-in-egypt"
        
        for page in range(1, max_pages + 1):
            # Construct URL with pagination
            if page == 1:
                url = base_url
            else:
                url = f"{base_url}?page={page}"
            
            soup = self.fetch_page(url)
            if not soup:
                continue
            
            # Find all product links and details
            # The structure shows: Price, Location, and View More Details links
            price_elements = soup.find_all(string=re.compile(r'Price:\s*\d+'))
            location_elements = soup.find_all(string=re.compile(r'Location:'))
            detail_links = soup.find_all('a', href=re.compile(r'/used/buy/'))
            
            logger.info(f"Page {page}: Found {len(detail_links)} product links")
            
            # Process each product
            for link in detail_links:
                try:
                    # Extract product name from URL
                    href = link.get('href', '')
                    if not href or 'mobiles-in-' in href:
                        continue
                    
                    # Parse product name from URL like /used/buy/apple-iphone15promax256-in-cairo/103067/
                    product_match = re.search(r'/used/buy/([^/]+)-in-([^/]+)/(\d+)/', href)
                    if not product_match:
                        continue
                    
                    product_slug = product_match.group(1)
                    location = product_match.group(2).replace('-', ' ').title()
                    listing_id = product_match.group(3)
                    
                    # Clean up product name
                    product_name = product_slug.replace('-', ' ').title()
                    
                    # Try to find price near this link
                    parent = link.find_parent()
                    price = "Price on request"
                    
                    # Look for price in parent or nearby elements
                    if parent:
                        price_text = parent.find(string=re.compile(r'Price:\s*\d+'))
                        if price_text:
                            price_match = re.search(r'Price:\s*(\d+)', price_text)
                            if price_match:
                                price = f"EGP {price_match.group(1)}"
                    
                    # Build full URL
                    listing_url = f"https://www.mobiles4sale.com{href}"
                    
                    product_data = {
                        'product_name': product_name,
                        'price': price,
                        'seller': 'Private Seller',
                        'listing_url': listing_url,
                        'location': location,
                        'source': 'Mobiles4Sale Egypt',
                        'scraped_at': datetime.now().isoformat()
                    }
                    
                    all_products.append(product_data)
                    logger.info(f"✓ Scraped: {product_name} - {price} - {location}")
                    
                except Exception as e:
                    logger.debug(f"Error parsing product: {str(e)}")
                    continue
            
            logger.info(f"Page {page} completed: {len(all_products)} total items so far")
            time.sleep(2)  # wait between pages
        
        logger.info(f"Mobiles4Sale Egypt: Total {len(all_products)} products scraped")
        return all_products
    
    # Scrape Mobiles4Sale UAE
    def scrape_mobiles4sale_uae(self, max_pages=2) -> List[Dict]:
        logger.info("Starting Mobiles4Sale UAE scraping...")
        all_products = []
        base_url = "https://www.mobiles4sale.com/used/buy/mobiles-in-uae"
        
        for page in range(1, max_pages + 1):
            if page == 1:
                url = base_url
            else:
                url = f"{base_url}?page={page}"
            
            soup = self.fetch_page(url)
            if not soup:
                continue
            
            # Same parsing logic as Egypt website
            detail_links = soup.find_all('a', href=re.compile(r'/used/buy/'))
            logger.info(f"Page {page}: Found {len(detail_links)} product links")
            
            for link in detail_links:
                try:
                    href = link.get('href', '')
                    if not href or 'mobiles-in-' in href:
                        continue
                    
                    product_match = re.search(r'/used/buy/([^/]+)-in-([^/]+)/(\d+)/', href)
                    if not product_match:
                        continue
                    
                    product_slug = product_match.group(1)
                    location = product_match.group(2).replace('-', ' ').title()
                    listing_id = product_match.group(3)
                    
                    product_name = product_slug.replace('-', ' ').title()
                    
                    parent = link.find_parent()
                    price = "Price on request"
                    
                    if parent:
                        price_text = parent.find(string=re.compile(r'Price:\s*\d+'))
                        if price_text:
                            price_match = re.search(r'Price:\s*(\d+)', price_text)
                            if price_match:
                                price = f"AED {price_match.group(1)}"
                    
                    listing_url = f"https://www.mobiles4sale.com{href}"
                    
                    product_data = {
                        'product_name': product_name,
                        'price': price,
                        'seller': 'Private Seller',
                        'listing_url': listing_url,
                        'location': location,
                        'source': 'Mobiles4Sale UAE',
                        'scraped_at': datetime.now().isoformat()
                    }
                    
                    all_products.append(product_data)
                    logger.info(f"✓ Scraped: {product_name} - {price} - {location}")
                    
                except Exception as e:
                    logger.debug(f"Error parsing product: {str(e)}")
                    continue
            
            logger.info(f"Page {page} completed: {len(all_products)} total items so far")
            time.sleep(2)
        
        logger.info(f"Mobiles4Sale UAE: Total {len(all_products)} products scraped")
        return all_products
    # Save data to CSV using csv library
    def save_to_csv(self, data: List[Dict], filename='smartphone_prices.csv'):
        if not data:
            logger.warning("No data to save to CSV")
            return
            
        logger.info(f"Saving {len(data)} records to {filename}")
        keys = data[0].keys()
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=keys)
                writer.writeheader()
                writer.writerows(data)
            
            logger.info(f"Data successfully saved to {filename}")
        except Exception as e:
            logger.error(f"Failed to save CSV: {str(e)}")

# main function to run the scraper
def main():
    logger.info("-" * 50)
    logger.info("--- Smartphone Price Scraper - Working Version ---")
    logger.info("-" * 50)
    logger.info("Scraping from: Mobiles4Sale.com (Egypt & UAE)")
    logger.info("-" * 50)
    
    # Initialize scraper 
    scraper = SmartphoneScraper(max_retries=3, retry_delay=2, headless=True)
    
    all_data = []
    
    # Try Dubizzle Egypt
    logger.info("\n[1/2] Attempting to scrape Dubizzle Egypt...")
    try:
        dubizzle_data = scraper.scrape_dubizzle_egypt(max_pages=2)
        all_data.extend(dubizzle_data)
    except Exception as e:
        logger.error(f" Dubizzle scraping failed: {str(e)}")

    # Scrape Mobile4sale Egypt
    try:
        logger.info("\n[1/2] Scraping Mobiles4Sale Egypt...")
        egypt_data = scraper.scrape_mobiles4sale_egypt(max_pages=2)
        all_data.extend(egypt_data)
        logger.info(f" Egypt: {len(egypt_data)} items collected")
    except Exception as e:
        logger.error(f" Egypt scraping failed: {str(e)}")

    
    # Scrape Mobile4sale UAE
    try:
        logger.info("\n[2/2] Scraping Mobiles4Sale UAE...")
        uae_data = scraper.scrape_mobiles4sale_uae(max_pages=2)
        all_data.extend(uae_data)
        logger.info(f" UAE: {len(uae_data)} items collected")
    except Exception as e:
        logger.error(f" UAE scraping failed: {str(e)}")
    
    # Save results
    logger.info("\n" + "=" * 70)
    if all_data:
        scraper.save_to_csv(all_data)
        
        logger.info(f"SUCCESS! Total records collected: {len(all_data)}")
        logger.info(f"   Files created:")
        logger.info(f"   • smartphone_prices.csv")
        
        logger.info(f"\n Sample of collected data:")
        for item in all_data[:5]:
            logger.info(f"   • {item['product_name'][:45]:<45} {item['price']:<15} ({item['location']})")
        
        # Statistics
        egypt_count = len([d for d in all_data if 'Egypt' in d['source']])
        uae_count = len([d for d in all_data if 'UAE' in d['source']])
        logger.info(f"\n Statistics:")
        logger.info(f"   • Egypt listings: {egypt_count}")
        logger.info(f"   • UAE listings: {uae_count}")
        logger.info(f"   • Total: {len(all_data)}")
        
    else:
        logger.warning("No data was scraped from any source")
       
    logger.info("-" * 50)


if __name__ == "__main__":
    main()