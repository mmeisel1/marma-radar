# Marma Radar

## The Plan

Marma Radar is for beauty retailers and beauty brands trying to decide their next move and where to prioritize their efforts and budgets. It breaks down the biggest categories and trends in beauty, how they are shifting, and which ones have demand behind them, using Google search interest as a proxy, so they can use it to inform their business and product strategy. The person outside this course who will try it is Diana Reyes, Geo Expansion Program Manager at SharkNinja, who also did the MSBA at Babson and graduated in 2025.

They pick a category and a question, such as "Which trend should we invest more in?" or "Which category should we focus on during the holiday season?", and they see a chart and takeaways.

The data comes directly from Google Trends for the USA over the past 5 years. I've chosen the four biggest categories in beauty to track: skin care, makeup, fragrance and hair care. I downloaded two kinds of CSV files from Google Trends (https://trends.google.com): one with the monthly search interest in the USA over the past 5 years for each category, and one per category with the top 50 related searches, their search interest and their % increase. A Python script I will write in `db/` will read these files and load them into my database. The `monthly_interest` and `related_searches` tables hold the real data.

My database has three tables: `categories` (one row per category), `monthly_interest` (one row per category per month, with its search interest) and `related_searches` (one row per related search, with its search interest and % increase). The script reshapes the monthly file so each row is one category in one month, and adds the category to each related search from the file it came from. Both `monthly_interest` and `related_searches` link to `categories` through a `category_id` column, and my SQL queries join them on it to calculate monthly and yearly growth and rank the fastest-rising searches in a category.

The AI step reads the question the user picked or typed, decides which data answers it (seasonal monthly interest for timing questions, or the fastest-rising searches for "what to invest in" questions), and then turns the numbers my query returns into two or three takeaways in plain language. The product needs it because a brand manager deciding on budgets wants to know what the numbers mean for their next move, not just read a chart, and because the related searches are messy (brands, products and off-topic searches like "urgent care" are mixed together) and need a reader to make sense of them.

### What Changed While Building

- **A fourth table, `sales_growth`.** Prestige beauty sales growth by category for Q1 2026 against Q1 2025 (data from Circana, via Statista), so the product can show whether searches have sales behind them. A three-table query joins `categories`, the Q1 search averages from `monthly_interest`, and `sales_growth` on `category_id`.
- **Two Pinterest tables, `pinterest_trends` and `pinterest_weekly`.** Pinterest's top yearly beauty trends for each category, and their search volume week by week, as a second demand signal from the platform where people look for inspiration before they buy.
- **Rising searches are ranked by interest gained, not by % increase.** Interest gained is the search interest now minus what it was before the increase, so a big % on a small search no longer tops the list. Pinterest trends are ranked the same way.
- **"Monthly and yearly growth" became two concrete measures:** the holiday lift (average interest in November and December against the other months, for every category) and the search growth from Q1 2025 to Q1 2026.
- **The AI step has two jobs:** it labels the question as `invest` or `timing`, which picks the query, and it writes three takeaways from the query's numbers. The app lists any number in the takeaways that is not in the data.
- **The user picks a category and types a question,** then clicks Show me.
- **The person who tried it:** I first planned to ask a brand marketing manager at Sephora but Diana Reyes at SharkNinja tried it instead
- **Product Seasonality, from a classmate's feedback.** A classmate suggested looking at specific products and seasonal trends, so brands can plan budget and strategy by product and time of year. I downloaded Google Trends for 8 products (sunscreen, face mask, mascara, eye shadow, perfume, body mist, hair oil, hair dryer) into four new tables (`products`, `product_interest`, `product_queries`, `product_topics`). The app shows each product's peak months, a suggested budget share for each month, and the searches driving demand.

## How to use it

**Open it:** https://marma-radar.onrender.com (on the free plan it sleeps when nobody has used it for a while, so the first visit can take a minute)

**Walkthrough video:** (link to come)

Marma Radar is for brand and marketing teams at beauty retailers and brands. Pick a category, ask a question such as "Which trend should we invest more in?" or "Which category should we focus on during the holiday season?", and click Show me. You get three takeaways, then the evidence behind them: Google searches, prestige sales and Pinterest trends.

**To run it on your own computer:** in a Terminal in this folder, run `uv sync`, then `uv run python db/build.py`, then `uv run marimo run app.py`.

## The Person Who Tried It

Diana Reyes, Geo Expansion Program Manager at SharkNinja and a 2025 graduate of Babson's MSBA, tried Marma Radar. SharkNinja sells hair care tools and has been expanding into face and skin care devices, such as an LED mask and a depuffing tool. She picked hair care and asked "What is trending in hair care?". She suggested three things: data on which audiences lean into which keywords, so a brand knows who it can convert or win over; a beauty tools category, which would make the radar more useful for SharkNinja; and a way to turn the most popular keywords into social copy.

**What I changed after:** I built her third idea. A new section, Social Copy Ideas, lets the user pick a platform and a tone, and the AI writes three post options built on the category's top rising Google searches and Pinterest trends, in a text box the team can edit before posting. It leaves out searches that are just another category's name, like "skin care" inside hair care, which the takeaways had flagged when Diana tried it. Audience segments (Pinterest can filter by age and gender) and a beauty tools category are the next steps; both need new data downloads.

## How I Know These Numbers Are Right

A cell near the end of app.py [app.py](https://github.com/mmeisel1/marma-radar/blob/main/app.py#L857) computes the holiday lift for each category again, with a plain Python loop over `db/data/monthly_interest.csv`, and compares it with the SQL query the product uses. All four categories agree: fragrance 13.4%, makeup 8.9%, skin care 2.6% and hair care −11.0%.


## My SQL Join and AI Step

The join ([`searches_vs_sales`, app.py line 229](https://github.com/mmeisel1/marma-radar/blob/main/app.py#L229)) connects three tables on `category_id`: `categories`, the Q1 2025 and Q1 2026 search interest from `monthly_interest`, and `sales_growth`. For each category, the user sees search growth next to sales growth. I need it because it captures the full story: whether rising searches have real sales behind them.

The AI step has two jobs. First, [`choose_question_type`](https://github.com/mmeisel1/marma-radar/blob/main/app.py#L128) reads the user's question and labels it `invest` or `timing`, which decides which query runs. Then [`write_takeaways`](https://github.com/mmeisel1/marma-radar/blob/main/app.py#L149) turns the numbers from all three data sources into three takeaways. The product needs it because it gives businesses an actionable insight and guidance on what the trends and data reveal. To make sure the model doesn't invent numbers, [the check at line 561](https://github.com/mmeisel1/marma-radar/blob/main/app.py#L561) compares every number in the takeaways with the data the model was given, and shows a warning if one doesn't match.


## The Verification Question

**1. Ranking rising searches.** The first version of the product ranked the rising Google searches by their % increase. That put small searches at the top, such as "aura fragrance" (search interest 18, +1,100%) and Makeup by Mario (interest 21, +1,400%). I did not accept it because the data was shown in a misleading way, mainly spotlighting trends with the highest growth without considering if it had the volume to back it up. I asked for the ranking to take search volume into account, so it now uses *interest gained*: the search interest now minus what it was before the increase. I knew the new ranking was better because it shows a more accurate story on which trends brands should look at more closely: women's fragrance (interest 40) and men's fragrance (interest 47) moved to the top, while aura fragrance dropped to fifth. See commit `8a88f84` and the [`rising_searches` cell](https://github.com/mmeisel1/marma-radar/blob/main/app.py#L191).

**2. The "duplicate" Pinterest files.** My agent told me that every Pinterest export was in my repository twice, and gave me a command to delete four of them. Before running it, I double checked since I felt this was not the case because everything was running well. I only saw four files, so I asked how it had checked. It checked again against the files committed to git, found the extra four were leftovers in its own working copy, not in my repository, and said it had been wrong. I did not run the command, so nothing was deleted. Commit `2e1541c` shows the four Pinterest files I added. This taught me to check and think before actioning any steps AI suggests.

## Going Further

- **Two more data sources beside Google Trends:** prestige sales growth from Circana (via Statista) and Pinterest Trends, each loaded by `db/load_trends.py` into its own table and joined to `categories`.
- **Volume weighting:** rising searches and Pinterest trends are ranked by the interest they gained, not by their % increase, so small searches with huge percentages don't top the list.
- **A check on the AI:** the app lists any number in the takeaways that is not in the data the model was given.
- **Formatting and color:** one color per category across every chart, and commas and % signs in every table.

## The Data

- **Google Trends**, https://trends.google.com, United States, past 5 years (December 2021 to November 2026), downloaded on 2026-11-29. The five files Google exported are in `db/data/trends/`.
- **Prestige beauty sales growth by segment, Q1 2026 against Q1 2025**: data from Circana, downloaded from Statista ("Prestige beauty sales growth in the United States in 2026, by segment") on 2026-12-08. The file is in `db/data/sales/`.
- **Pinterest Trends**, https://trends.pinterest.com, United States, interest Beauty, top yearly trends for each category keyword, 365 days ending 2026-12-05. The four exports are in `db/data/pinterest/`.
- **Google Trends for 8 products**, https://trends.google.com, United States, past 5 years, downloaded on 2026-12-16: interest over time, top queries and top topics for each product. The files are in `db/data/products/`.
To rebuild the database: `uv run python db/load_trends.py` turns the downloaded files into the CSV files in `db/data/`, and `uv run python db/build.py` builds `db/database.duckdb` from them.

### Limitations

- **Not real time.** The data was downloaded by hand, so it does not update on its own. To stay current, the Google Trends, Pinterest and sales files would have to be downloaded again and the database rebuilt every month.
- **The three sources cover different periods.** Google Trends covers 5 years, month by month (December 2021 to November 2026). Pinterest covers only the last year, week by week, and only its top yearly trends, which is just 5 trends for fragrance. The sales data is a single quarter (Q1 2026 against Q1 2025).
- **Searches are a proxy for demand, not sales.** Google and Pinterest numbers are scaled from 0 to 100 within each download, so they show direction and relative size, not how many people searched. They also can't be compared directly with each other.
- **The sales data is prestige only.** It covers department store and specialty beauty, not drugstore or mass brands.
- **Small numbers swing a lot.** Hair care's Google interest is only 3 to 8, so its growth percentages are large but rest on very few points.
- **One unexplained jump.** In April to June 2026, all four categories rise together in Google Trends, which may be a change in how Google measures rather than a real trend.
- **Product seasonality leaves out April 2026 onward**, when every product's searches jumped at once, so it uses December 2021 to March 2026. "Face mask" also includes medical masks, which may raise its early months.