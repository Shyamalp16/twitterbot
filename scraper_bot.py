import os
import time
import logging
import google.generativeai as genai
from dotenv import load_dotenv
from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

load_dotenv()
TWITTER_USERNAME = os.environ.get("TWITTER_USERNAME")
TWITTER_PASSWORD = os.environ.get("TWITTER_PASSWORD")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("scraper_bot.log"),
        logging.StreamHandler()
    ]
)

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

def find_first_grammatical_error(tweets_data):
    if not GEMINI_API_KEY:
        logging.error("GEMINI_API_KEY not found in .env file.")
        return None, None

    model = genai.GenerativeModel('gemini-1.5-flash')
    
    for tweet_data in tweets_data:
        tweet_text = tweet_data['text']
        if "http" in tweet_text or "@" in tweet_text or "#" in tweet_text or len(tweet_text.split()) < 4:
            continue

        prompt = f"""Please analyze the tweet below for specific, unambiguous grammatical errors. Your analysis must be based strictly on the text provided, without making any assumptions about the author's intended meaning or the context of pronouns like 'this'.

I am looking for clear grammatical mistakes. Here are examples of what to flag:
- **Incorrect Verb Tense:** "He go to the store yesterday."
- **Clear Subject-Verb Agreement Errors:** "The cat bark."
- **Incorrect Pronoun Case:** "Me and her are friends."
- **Fundamentally Broken Sentence Structure:** "Is a great day for to be happy."

WHAT TO IGNORE: You must ignore all of the following common informalities. If a tweet only contains these, you must respond with "No major errors found.":
1.  **Informal Contractions & Punctuation:** Ignore missing apostrophes or periods. Examples: "im", "its", "dont", "theres".
2.  **Capitalization:** Ignore all capitalization issues.
3.  **Run-on Sentences:** Ignore long sentences that could be broken up.
4.  **Common Slang & Typos:** Ignore words like "gonna", "wanna", and minor typos like "godssake".
5.  **Ambiguous Subject-Verb Agreement:** Do not flag subject-verb agreement if it requires assuming the meaning of a pronoun. For example, in "this is what im talking about", do not flag "is" as an error by assuming "this" refers to a plural subject. Analyze the phrase as it is written.

**Example of a tweet to flag:**
Original: "these are is tested twit for an bot."
Corrected: "This is a test tweet for a bot."
(This is flagged because "these are is" is fundamentally incorrect.)

**Example of a tweet to IGNORE:**
Original: "this is what im talking about LEARN TO CODE for godssake THERES NO JOBS FOR THIS JS SLOP IN NEXT 3 YEARS"
(This should be ignored because it only contains issues from the IGNORE list: informal contractions, run-on sentence, capitalization, and slang/typos.)

Now, analyze this tweet:
Tweet: '{tweet_text}'

If you find clear errors that are NOT on the IGNORE list, provide a corrected version. Otherwise, respond with only the text "No major errors found."."""
        
        logging.info(f"Sending tweet to Gemini API for analysis: '{tweet_text}'")
        try:
            response = model.generate_content(prompt)
            response_text = response.text.strip()
            logging.info(f"--- Tweet Processed ---\nTweet: {tweet_text}\nResponse: {response_text}\n-------------------------")
            if response_text == "No major errors found.":
                continue
            else:
                return tweet_data, response_text
        except Exception as e:
            logging.error(f"An error occurred with the Gemini API: {e}")
            continue
            
    return None, None

def scrape_and_find_error(username, mode="posts"):
    # login, scrape, call api in batch
    if not TWITTER_USERNAME or not TWITTER_PASSWORD:
        logging.error("Twitter username or password not found in .env file.")
        return None, None

    options = Options()
    options.binary_location = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    wait = WebDriverWait(driver, 10)

    try:
        logging.info("Navigating to Twitter login page.")
        driver.get("https://twitter.com/login")

        username_field = wait.until(EC.presence_of_element_located((By.NAME, "text")))
        username_field.send_keys(TWITTER_USERNAME)
        username_field.send_keys(Keys.RETURN)
        logging.info("Entered username.")

        password_field = wait.until(EC.presence_of_element_located((By.NAME, "password")))
        password_field.send_keys(TWITTER_PASSWORD)
        password_field.send_keys(Keys.RETURN)
        logging.info("Entered password.")

        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="primaryColumn"]')))
        logging.info("Login successful.")
        
        profile_url = f"https://twitter.com/{username}"
        if mode == "replies":
            profile_url += "/with_replies"
            
        driver.get(profile_url)
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="primaryColumn"]')))
        
        logging.info(f"Successfully navigated to @{username}'s profile ({mode}).")
        logging.info("Scrolling and processing tweets in batches (up to 50)...")

        tweet_urls = set()
        last_height = driver.execute_script("return document.body.scrollHeight")
        no_change_streak = 0
        
        while no_change_streak < 5 and len(tweet_urls) < 50:
            try:
                # Process tweets currently in view
                tweet_articles = wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, 'article[data-testid="tweet"]')))
                
                batch_for_processing = []
                for article in tweet_articles:
                    if len(tweet_urls) >= 50:
                        break
                    try:
                        # Skip retweets
                        if article.find_elements(By.CSS_SELECTOR, '[data-testid="social-context"]'):
                            continue

                        tweet_text_element = article.find_element(By.CSS_SELECTOR, 'div[lang]')
                        tweet_text = tweet_text_element.text

                        tweet_url = None
                        try:
                            time_element = article.find_element(By.TAG_NAME, 'time')
                            link_element = time_element.find_element(By.XPATH, './ancestor::a[@href]')
                            tweet_url = link_element.get_attribute('href')
                        except Exception:
                            links = article.find_elements(By.CSS_SELECTOR, 'a[href*="/status/"]')
                            for link in links:
                                href = link.get_attribute('href')
                                if href and '/status/' in href and '/photo/' not in href:
                                    tweet_url = href
                                    break
                        
                        if not tweet_url:
                            continue

                        # Add to list if unique
                        if tweet_url not in tweet_urls:
                            batch_for_processing.append({'text': tweet_text, 'url': tweet_url})
                            tweet_urls.add(tweet_url)

                    except Exception:
                        continue
                
                # process the batch
                if batch_for_processing:
                    logging.info(f"Processing a batch of {len(batch_for_processing)} new tweets (total found: {len(tweet_urls)})...")
                    error_data, error_desc = find_first_grammatical_error(batch_for_processing)
                    if error_data:
                        logging.info("Found a tweet with an error. Stopping search.")
                        return error_data, error_desc

            except TimeoutException:
                logging.warning("Timed out waiting for tweet articles to appear on this scroll attempt.")

            if len(tweet_urls) >= 50:
                logging.info("Reached 50 tweet limit. Stopping.")
                break

            driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.PAGE_DOWN)
            time.sleep(3)

            new_height = driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                no_change_streak += 1
            else:
                no_change_streak = 0
            last_height = new_height
        
        logging.info(f"Finished scrolling. Checked {len(tweet_urls)} total tweets.")
        return None, None

    except Exception as e:
        logging.error(f"An error occurred during scraping: {e}", exc_info=True)
        try:
            driver.save_screenshot('scraper_error.png')
            with open('scraper_error_source.html', 'w', encoding='utf-8') as f:
                f.write(driver.page_source)
            logging.info("Saved screenshot and page source for debugging.")
        except Exception as debug_e:
            logging.error(f"Could not save debug info: {debug_e}")
        return None, None
    finally:
        if 'driver' in locals() and driver:
            driver.quit()


if __name__ == "__main__":
    target_username = input("Enter the Twitter username to check: ")

    if target_username:
        logging.info(f"--- Checking recent posts for @{target_username}... ---")
        error_tweet_data, error_description = scrape_and_find_error(target_username, mode="posts")
        
        if error_tweet_data:
            logging.info("--- Found a tweet with a potential grammatical error! ---")
            logging.info(f"Tweet: {error_tweet_data['text']}")
            logging.info(f"Link: {error_tweet_data['url']}")
            logging.info(f"Error: {error_description}")
            with open("error_tweet.txt", "a", encoding="utf-8") as f:
                f.write(f"Tweet: {error_tweet_data['text']}\n")
                f.write(f"Link: {error_tweet_data['url']}\n")
                f.write(f"Error: {error_description}\n\n")
            logging.info("Saved the tweet, link, and error to 'error_tweet.txt'")
        else:
            logging.info("No errors found in recent posts. Now checking replies...")
            error_reply_data, error_reply_description = scrape_and_find_error(target_username, mode="replies")
            if error_reply_data:
                logging.info("--- Found a reply with a potential grammatical error! ---")
                logging.info(f"Tweet: {error_reply_data['text']}")
                logging.info(f"Link: {error_reply_data['url']}")
                logging.info(f"Error: {error_reply_description}")
                with open("error_tweet.txt", "a", encoding="utf-8") as f:
                    f.write(f"Tweet: {error_reply_data['text']}\n")
                    f.write(f"Link: {error_reply_data['url']}\n")
                    f.write(f"Error: {error_reply_description}\n\n")
                logging.info("Saved the tweet, link, and error to 'error_tweet.txt'")
            else:
                logging.info("No tweets with grammatical errors were found after a thorough search of posts and replies.")

    else:
        logging.warning("Invalid username entered.")


if __name__ == "__main__":
    target_username = input("Enter the Twitter username to check: ")

    if target_username:
        logging.info(f"--- Checking recent posts for @{target_username}... ---")
        posts_data = scrape_tweets(target_username, mode="posts")
        
        if posts_data:
            logging.info(f"Found {len(posts_data)} unique posts. Now checking for grammatical errors...")
            error_tweet_data, error_description = find_first_grammatical_error(posts_data)
            
            if error_tweet_data:
                logging.info("--- Found a tweet with a potential grammatical error! ---")
                logging.info(f"Tweet: {error_tweet_data['text']}")
                logging.info(f"Link: {error_tweet_data['url']}")
                logging.info(f"Error: {error_description}")
                with open("error_tweet.txt", "w", encoding="utf-8") as f:
                    f.write(f"Tweet: {error_tweet_data['text']}\n")
                    f.write(f"Link: {error_tweet_data['url']}\n")
                    f.write(f"Error: {error_description}\n")
                logging.info("Saved the tweet, link, and error to 'error_tweet.txt'")
            else:
                logging.info("No errors found in recent posts. Now checking replies...")
                replies_data = scrape_tweets(target_username, mode="replies")
                if replies_data:
                    logging.info(f"Found {len(replies_data)} unique replies. Now checking for grammatical errors...")
                    error_reply_data, error_reply_description = find_first_grammatical_error(replies_data)

                    if error_reply_data:
                        logging.info("--- Found a reply with a potential grammatical error! ---")
                        logging.info(f"Tweet: {error_reply_data['text']}")
                        logging.info(f"Link: {error_reply_data['url']}")
                        logging.info(f"Error: {error_reply_description}")
                        with open("error_tweet.txt", "w", encoding="utf-8") as f:
                            f.write(f"Tweet: {error_reply_data['text']}\n")
                            f.write(f"Link: {error_reply_data['url']}\n")
                            f.write(f"Error: {error_reply_description}\n")
                        logging.info("Saved the tweet, link, and error to 'error_tweet.txt'")
                    else:
                        logging.info("No tweets with grammatical errors were found after a thorough search of posts and replies.")

    else:
        logging.warning("Invalid username entered.")