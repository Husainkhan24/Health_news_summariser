import re
from newspaper import Article
import trafilatura
import feedparser
import os
import csv
import asyncio
from playwright.async_api import async_playwright, TimeoutError
import capsolver



def write_to_csv(link, scraped_data):

    file_exists = os.path.isfile('scraped_data.csv')
    with open('central_folder/scraped_data.csv', mode='a', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        if not file_exists:
            writer.writerow(['link', 'scraped_data'])  
        writer.writerow([link, scraped_data])


def is_newspaper_article(url, min_length=200):
    try:
        article = Article(url)
        article.download()
        article.parse()
        text_len = len(article.text.strip())
        if text_len >= min_length:
            return True, {"title": article.title, "authors": article.authors, "publish_date": article.publish_date, "length": text_len, "text": article.text}
        else:
            return False, {"reason": f"Too short ({text_len} chars)"}
    except Exception as e:
        return False, {"reason": str(e)}
    




def scrape_rss(url):
    feed = feedparser.parse(url)
    articles = []

    for entry in feed.entries:
        articles.append({
            'title': entry.title,
            'link': entry.link,
            'date': entry.get('published', None),
            'summary': entry.get('summary', '')
        })

    return articles

def scrape_trafilatura(urls, min_words=200):
    news = []
    for url in urls:
        try:
            downloaded = trafilatura.fetch_url(url)
            if not downloaded:
                continue
            text = trafilatura.extract(downloaded)
            if text and len(text.split()) >= min_words:
                news.append({'url': url, 'content': text})
        except:
            continue
    return news




def auto_scrape_agent(url, min_length=200, min_words=200, verbose=False):
   
    if verbose:
        print(f"Processing URL: {url}")

    is_rss = bool(re.search(r'/rss|/feed|\.xml|\.atom', url, re.IGNORECASE))
    if verbose and is_rss:
        print("Classified as RSS feed.")
  
    if is_rss:
        try:
            articles = scrape_rss(url)
            if articles:
                if verbose:
                    print("Success with scrape_rss.")
                
                for article in articles:
                    scraped_data = f"{article['title']}\n{article['summary']}".strip()
                    write_to_csv(article['link'], scraped_data)
                return {'success': True, 'data': articles, 'method': 'scrape_rss', 'scraped_data': [f"{article['title']}\n{article['summary']}".strip() for article in articles]}
            else:
                if verbose:
                    print("scrape_rss returned no articles. Falling back.")
        except Exception as e:
            if verbose:
                print(f"scrape_rss failed: {e}. Falling back.")

    if verbose and not is_rss:
        print("Classified as article. Trying is_newspaper_article.")

    try:
        success, result = is_newspaper_article(url, min_length=min_length)
        if success:
            article = Article(url)
            article.download()
            article.parse()
            result['text'] = article.text
            if verbose:
                print("Success with is_newspaper_article.")
        
            scraped_data = f"{result['title']}\n{result['text']}".strip()
            write_to_csv(url, scraped_data)
            return {'success': True, 'data': result, 'method': 'is_newspaper_article', 'scraped_data': scraped_data}
        else:
            if verbose:
                print(f"is_newspaper_article failed: {result['reason']}. Falling back to scrape_trafilatura.")

    except Exception as e:
        if verbose:
            print(f"is_newspaper_article failed: {e}. Falling back to scrape_trafilatura.")
    
    try:
        results = scrape_trafilatura([url], min_words=min_words)
        if results:
            if verbose:
                print("Success with scrape_trafilatura.")

            scraped_data = results[0]['content'].strip()
            write_to_csv(url, scraped_data)
            return {'success': True, 'data': results[0], 'method': 'scrape_trafilatura', 'scraped_data': scraped_data}
        else:
            if verbose:
                print("scrape_trafilatura returned no content.")
            return {'success': False, 'data': None, 'method': 'scrape_trafilatura', 'reason': 'No content extracted'}
    except Exception as e:
        if verbose:
            print(f"scrape_trafilatura failed: {e}.")
        return {'success': False, 'data': None, 'method': 'scrape_trafilatura', 'reason': str(e)}
    













CAPSOLVER_API_KEY = os.getenv(
    "CAPSOLVER_API_KEY",
    "CAP-8206A33032788FC1D9A0F2894839081B335BA42A01D4249C5C3F74F3F303801F"
)

class HealthNewsScraper:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

    async def start(self):
        print("[INFO] Starting Playwright...")
        self.playwright = await async_playwright().start()

        print("[INFO] Launching Chromium...")
        self.browser = await self.playwright.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        self.context = await self.browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        self.page = await self.context.new_page()

    async def handle_captcha(self):
        print("[DEBUG] Checking for reCAPTCHA...")
        frames = self.page.frames
        recaptcha_frame = None
        for frame in frames:
            if "recaptcha" in frame.url.lower():
                recaptcha_frame = frame
                break

        if recaptcha_frame:
            print("[INFO] reCAPTCHA detected! Solving via Capsolver...")
            sitekey = await recaptcha_frame.eval_on_selector(
                'div.g-recaptcha',
                "el => el.getAttribute('data-sitekey')"
            )
            if not sitekey:
                print("[ERROR] Could not find sitekey.")
                return

            print(f"[INFO] Found sitekey: {sitekey}")

            solution = capsolver.solve({
                "type": "ReCaptchaV2TaskProxyLess",
                "websiteURL": self.page.url,
                "websiteKey": sitekey,
                "apiKey": CAPSOLVER_API_KEY
            })

            token = solution.get("solution", {}).get("gRecaptchaResponse")
            if token:
                print("[INFO] Injecting CAPTCHA solution...")
                await self.page.evaluate(f'document.getElementById("g-recaptcha-response").innerHTML = "{token}";')
                await self.page.evaluate("document.forms[0].submit();")
                await self.page.wait_for_load_state("domcontentloaded")
                print("[INFO] CAPTCHA solved and page submitted!")
            else:
                print("[ERROR] Failed to get CAPTCHA solution.")
        else:
            print("[DEBUG] No reCAPTCHA found, continuing...")


    async def search_health_news(self):
        print("[INFO] Navigating directly to Google Search results...")
        await self.page.goto("https://www.google.com/search?q=latest+health+news", wait_until="domcontentloaded")

        await self.handle_captcha()

        try:
            button = await self.page.wait_for_selector("button:has-text('I agree')", timeout=5000)
            print("[INFO] Clicking consent button...")
            await button.click()
            await self.page.wait_for_load_state("domcontentloaded")
        except TimeoutError:
            print("[DEBUG] No consent button detected")

        print("[INFO] Waiting for search results to load...")
        await self.page.wait_for_selector("div#search", timeout=15000)

    async def scrape_links(self):
        print("[INFO] Scraping links...")
        links = await self.page.eval_on_selector_all(
            "div#search a",
            "elements => elements.map(el => el.href)"
        )
        print(f"[INFO] Found {len(links)} links.")
        return links


    async def close(self):
        print("[INFO] Closing browser...")
        await self.context.close()
        await self.browser.close()
        await self.playwright.stop()


    async def run(self):
        """ Main entry: start -> search -> scrape -> close -> return links """
        try:
            await self.start()
            await self.search_health_news()
            links = await self.scrape_links()
            return links
        finally:
            await self.close()




if __name__ == "__main__":
    async def main():
        scraper = HealthNewsScraper()
        links = await scraper.run()
        if len(links):
            for url in links:
                result = auto_scrape_agent(url, verbose=True)
                if result['success']:
                    print(result['scraped_data'])
                    print('we are here')
                    print('*** *** ***')
                    print('*** *** ***')
                    


        print("[RESULT] Final list of links:")
        

    asyncio.run(main())


