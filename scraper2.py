import re
from newspaper import Article
import trafilatura
import feedparser
import os
import csv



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
    
