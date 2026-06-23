from flask import Flask, request, jsonify, render_template
from openai import OpenAI
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from bs4 import BeautifulSoup
from webdriver_manager.chrome import ChromeDriverManager
from urllib.parse import urlparse, urljoin
from deep_translator import GoogleTranslator
import threading
import requests
import os
import time

app = Flask(__name__)
load_dotenv()

client = OpenAI(
    base_url="https://generativelanguage.googleapis.com/v1beta",
    api_key=os.getenv("apikey")
)

scraped_data = ""
summary = ""
toc = []

def scrape_website(url):
    global scraped_data, summary, toc
    scraped_data = ""
    summary = ""
    toc = []

    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

    try:
        driver.get(url)
        time.sleep(3)

        base_url = "{0.scheme}://{0.netloc}".format(urlparse(url))
        soup = BeautifulSoup(driver.page_source, "html.parser")

        for tag in soup(["nav", "footer", "aside", "script", "style"]):
            tag.decompose()

        headings = soup.find_all(['h1', 'h2', 'h3'])
        toc = [h.get_text(strip=True) for h in headings if h.get_text(strip=True)]

        content = ""
        for tag in soup.find_all(["h1", "h2", "h3", "p", "ul", "ol"]):
            text = tag.get_text(strip=True)
            if text:
                content += text + "\n"

        scraped_data += content[:10000] + "\n"
        scraped_data += content[:10000] + "\n"

# Generate a short summary about the website using first 1000 characters
        try:
            summary_response = client.chat.completions.create(
                model="gemini-1.5-flash-latest",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are an assistant that summarizes what a webpage is about. "
                            "Write 1-2 clear and concise sentences summarizing the purpose or topic of this website:"
                        )
                    },
                    {
                        "role": "user",
                        "content": content[:1000]
                    }
                ]
            )
            summary = summary_response.choices[0].message.content.strip()
        except Exception as e:
            summary = "Summary could not be generated."


        links = soup.find_all("a", href=True)
        internal_links = set()
        for link in links:
            href = link['href']
            full_url = urljoin(base_url, href)
            if urlparse(full_url).netloc == urlparse(url).netloc and ':' not in href:
                internal_links.add(full_url)

        internal_links = list(internal_links)[:5]

        def fetch_subpage(link):
            try:
                headers = {"User-Agent": "Mozilla/5.0"}
                resp = requests.get(link, headers=headers, timeout=10)
                if "text/html" in resp.headers.get("Content-Type", ""):
                    soup = BeautifulSoup(resp.text, "html.parser")
                    for tag in soup(["nav", "footer", "aside", "script", "style"]):
                        tag.decompose()
                    sub_content = ""
                    for tag in soup.find_all(["h1", "h2", "h3", "p", "ul", "ol"]):
                        text = tag.get_text(strip=True)
                        if text:
                            sub_content += text + "\n"
                    scraped_data += sub_content[:2000]
            except Exception as e:
                print(f"Subpage error: {link} => {e}")

        threads = []
        for link in internal_links:
            thread = threading.Thread(target=fetch_subpage, args=(link,))
            thread.start()
            threads.append(thread)

        for thread in threads:
            thread.join()

        return True

    except Exception as e:
        print(f"Scraping failed: {e}")
        return False

    finally:
        driver.quit()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/scrape', methods=['POST'])
def scrape():
    data = request.json
    url = data.get("url", "")
    if not url:
        return jsonify({"message": "URL is required"}), 400

    success = scrape_website(url)
    if success:
        toc_html = "<ul>" + "".join(f"<li>{item}</li>" for item in toc) + "</ul>" 
        return jsonify({"message": f"<strong>📌 {summary}</strong><br><br><strong>📚 Table of Contents:</strong>{toc_html}"})

    else:
        return jsonify({"message": "❌ Failed to scrape"}), 500

@app.route('/chat', methods=['POST'])
def chat():
    global scraped_data
    data = request.json
    user_message = data.get("message", "")

    if not scraped_data:
        return jsonify({"reply": "Please scrape a website first by submitting a URL."})

    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful assistant. Use ONLY the text below from the scraped website to answer:\n\n"
                f"{scraped_data[:3000]}\n\n"
                "Keep answers short, clear, and relevant. Use bullet points or emojis if it helps."
            )
        },
        {"role": "user", "content": user_message}
    ]

    try:
        response = client.chat.completions.create(
            model="gemini-1.5-flash-latest",
            messages=messages
        )
        reply = response.choices[0].message.content.strip()
    except Exception as e:
        reply = f"Sorry, something went wrong: {str(e)}"

    return jsonify({"reply": reply})

@app.route('/translate', methods=['POST'])
def translate():
    data = request.json
    text = data.get("text", "")
    target_lang = data.get("target_lang", "en")
    try:
        translated = GoogleTranslator(source='auto', target=target_lang).translate(text)
        return jsonify({"translated": translated})
    except Exception as e:
        return jsonify({"translated": f"Translation failed: {str(e)}"})

if __name__ == "__main__":
    app.run(debug=True)