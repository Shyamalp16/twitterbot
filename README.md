# Twitter Scraper Bot

This is a simple Python bot that scrapes Twitter data using Selenium and uses the Gemini API to find grammatical errors in tweets.

## Setup

### 1. Create a Virtual Environment

It is recommended to use a virtual environment to keep the dependencies for this project separate.

```bash
# Create a virtual environment
python -m venv venv

# Activate the virtual environment
# On Windows
.\venv\Scripts\activate
# On macOS and Linux
source venv/bin/activate
```

### 2. Install Dependencies

Install the required packages from the `requirements.txt` file.

```bash
pip install -r requirements.txt
```

### 3. Set Up Environment Variables

This project uses a `.env` file to manage API keys and login credentials. Create a file named `.env` in the root of the project and add the following variables:

```
TWITTER_USERNAME="your_twitter_username"
TWITTER_PASSWORD="your_twitter_password"
GEMINI_API_KEY="your_gemini_api_key"
```

**Note:** Do not share your `.env` file or commit it to version control. The `.gitignore` file should already be configured to ignore this file.

## Usage

Run the bot from your terminal:

```bash
python scraper_bot.py
```

The bot will prompt you to enter a Twitter username to check.
