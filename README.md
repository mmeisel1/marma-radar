# Marma Radar

## The Plan

Marma Radar is for beauty retailers and beauty brands trying to decide their next move and where to prioritize their efforts and budgets. It breaks down the biggest categories and trends in beauty, how they are shifting, and which ones have demand behind them, using Google search interest as a proxy, so they can use it to inform their business and product strategy. The person outside this course who will try it is Aamina Shabazz, a brand marketing manager at Sephora; we worked together at Aesop.

They pick a category and a question, such as "Which trend should we invest more in?" or "Which category should we focus on during the holiday season?", and they see a chart and takeaways.

The data comes directly from Google Trends for the USA over the past 5 years. I've chosen the four biggest categories in beauty to track: skin care, makeup, fragrance and hair care. I downloaded two kinds of CSV files from Google Trends (https://trends.google.com): one with the monthly search interest in the USA over the past 5 years for each category, and one per category with the top 50 related searches, their search interest and their % increase. A Python script I will write in `db/` will read these files and load them into my database. The `monthly_interest` and `related_searches` tables hold the real data.

My database has three tables: `categories` (one row per category), `monthly_interest` (one row per category per month, with its search interest) and `related_searches` (one row per related search, with its search interest and % increase). The script reshapes the monthly file so each row is one category in one month, and adds the category to each related search from the file it came from. Both `monthly_interest` and `related_searches` link to `categories` through a `category_id` column, and my SQL queries join them on it to calculate monthly and yearly growth and rank the fastest-rising searches in a category.

The AI step reads the question the user picked or typed, decides which data answers it (seasonal monthly interest for timing questions, or the fastest-rising searches for "what to invest in" questions), and then turns the numbers my query returns into two or three takeaways in plain language. The product needs it because a brand manager deciding on budgets wants to know what the numbers mean for their next move, not just read a chart, and because the related searches are messy (brands, products and off-topic searches like "urgent care" are mixed together) and need a reader to make sense of them.

## How to use it

1. Open this folder in a terminal.
2. `uv sync`
3. `uv run marimo run <your-notebook>.py`, with the path to your notebook in place of `<your-notebook>.py`, angle brackets included.
