"""Turn the Google Trends CSV files in db/data/trends/ into three clean CSV files.

Sources:
    Google Trends, https://trends.google.com, United States, past 5 years,
    downloaded on 2026-11-29.
    Statista, "Prestige beauty sales growth in the United States in 2026, by segment"
    (data from Circana, Q1 2026 against Q1 2025), downloaded on 2026-12-08.
    Pinterest Trends, https://trends.pinterest.com, United States, Beauty, top yearly
    trends for each category keyword, 365 days ending 2026-12-05.
    Google Trends for 8 products, United States, past 5 years, downloaded on 2026-12-16.

Reads:
    db/data/trends/interest_monthly_us.csv          one column per category, one row per month
    db/data/trends/related_<category>.csv           the top 50 related searches for one category
    db/data/sales/prestige_sales_growth_2026.csv    one row per segment
    db/data/pinterest/*.csv                         one Pinterest export per category
    db/data/products/*.csv                          three Google Trends files per product

Writes:
    db/data/categories.csv         one row per category
    db/data/monthly_interest.csv   one row per category per month
    db/data/related_searches.csv   one row per related search
    db/data/sales_growth.csv       one row per category
    db/data/pinterest_trends.csv   one row per Pinterest trend
    db/data/pinterest_weekly.csv   one row per Pinterest trend per week
    db/data/products.csv           one row per product (8 products, 2 per category)
    db/data/product_interest.csv   one row per product per month
    db/data/product_queries.csv    one row per top search for a product
    db/data/product_topics.csv     one row per top topic for a product

Run it from the root folder of the repository:
    uv run python db/load_trends.py
"""

import csv
from pathlib import Path

DATA = Path(__file__).parent / "data"
TRENDS = DATA / "trends"


def read_monthly_interest(path):
    """Read the wide monthly file and return the categories and one row per category per month."""
    with open(path, newline="") as file:
        reader = csv.reader(file)
        header = next(reader)  # ["Time", "skin care", "makeup", "fragrance", "hair care"]
        category_names = header[1:]

        categories = []
        for number, name in enumerate(category_names, start=1):
            categories.append({"category_id": number, "name": name})

        rows = []
        for line in reader:
            month = line[0]
            for position, value in enumerate(line[1:]):
                rows.append({
                    "category_id": categories[position]["category_id"],
                    "month": month,
                    "interest": int(value),
                })
    return categories, rows


def percent_to_number(text):
    """Turn Google's text "1,700%" or "-10%" into the number 1700 or -10."""
    return int(text.replace(",", "").replace("%", ""))


def read_related_searches(path, category_id):
    """Read one related-searches file and tag every row with its category."""
    rows = []
    with open(path, newline="") as file:
        for line in csv.DictReader(file):
            rows.append({
                "category_id": category_id,
                "query": line["query"],
                "search_interest": int(line["search interest"]),
                "increase_pct": percent_to_number(line["increase percent"]),
            })
    return rows


def read_sales_growth(path, categories):
    """Read Statista's prestige sales growth by segment and give each row our category_id."""
    ids_by_name = {}
    for category in categories:
        ids_by_name[category["name"]] = category["category_id"]

    rows = []
    renamed = 0
    # utf-8-sig skips the invisible marker Statista puts at the start of the file.
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file)
        next(reader)  # the header: ["", "Sales growth"]
        for line in reader:
            name = line[0].lower()  # "Hair care" -> "hair care"
            if name == "skincare":
                name = "skin care"  # our categories write it as two words
                renamed += 1
            rows.append({
                "category_id": ids_by_name[name],
                "period": "2026-Q1",
                "growth_pct": int(line[1]),
            })
    print(f"{path.name}: changed {renamed} segment name to match our categories")
    return rows


def read_pinterest(path, categories):
    """Read one Pinterest Trends export: one row per trend, plus its weekly search volume."""
    ids_by_name = {}
    for category in categories:
        ids_by_name[category["name"]] = category["category_id"]

    with open(path, newline="", encoding="utf-8-sig") as file:
        lines = list(csv.reader(file))

    # Line 6 says which keyword the export was filtered on: ["Include keywords", "fragrance"]
    category_id = ids_by_name[lines[5][1]]
    header = lines[10]  # Rank, Trend, Normalized volume, Weekly change, ..., then one column per week
    weeks = header[6:]

    trends = []
    weekly = []
    missing_volume = 0
    for line in lines[11:]:
        if len(line) == len(header) - 1:
            # Pinterest left out the volume for a few rows: put an empty value in its place.
            line = line[:2] + [""] + line[2:]
            missing_volume += 1
        volume = None
        if line[2] != "":
            volume = int(line[2])
        trends.append({
            "category_id": category_id,
            "trend": line[1],
            "rank": int(line[0]),
            "normalized_volume": volume,
            "weekly_change_pct": percent_to_number(line[3]),
            "monthly_change_pct": percent_to_number(line[4]),
            "yearly_change_pct": percent_to_number(line[5]),
        })
        for position, week in enumerate(weeks):
            weekly.append({
                "category_id": category_id,
                "trend": line[1],
                "week": week,
                "volume": int(line[6 + position]),
            })
    print(f"{path.name}: {lines[5][1]}, {len(trends)} trends, {missing_volume} without a volume")
    return trends, weekly


# Which category each product belongs to: my own choice of 8 products, 2 per category.
PRODUCT_CATEGORIES = {
    "sunscreen": "skin care",
    "face mask": "skin care",
    "mascara": "makeup",
    "eye shadow": "makeup",
    "perfume": "fragrance",
    "body mist": "fragrance",
    "hair oil": "hair care",
    "hair dryer": "hair care",
}


def growth_or_breakout(text):
    """Google writes "Breakout" for growth above 5,000%: keep no number, and flag it."""
    if text == "Breakout":
        return None, True
    return percent_to_number(text), False


def product_from_file_name(file_name):
    """ "face - mask searched_with..." -> "face mask", "sunscreen -time_series..." -> "sunscreen". """
    prefix = file_name.split("searched_with")[0].split("time_series")[0]
    return " ".join(prefix.replace("-", " ").split())


def read_products(folder, categories):
    """Read the three Google Trends files for each product: interest over time, top queries, top topics."""
    ids_by_name = {}
    for category in categories:
        ids_by_name[category["name"]] = category["category_id"]

    products = []
    product_ids = {}
    for number, name in enumerate(PRODUCT_CATEGORIES, start=1):
        products.append({"product_id": number, "name": name, "category_id": ids_by_name[PRODUCT_CATEGORIES[name]]})
        product_ids[name] = number

    interest = []
    queries = []
    topics = []
    breakouts = 0
    for path in sorted(folder.glob("*.csv")):
        product = product_from_file_name(path.name)
        product_id = product_ids[product]
        with open(path, newline="", encoding="utf-8-sig") as file:
            lines = list(csv.reader(file))
        if "time_series" in path.name:
            # The header names the product: ["Time", "sunscreen"]
            if lines[0][1] != product:
                raise ValueError(f"{path.name} holds {lines[0][1]}, not {product}")
            for line in lines[1:]:
                interest.append({"product_id": product_id, "month": line[0], "interest": int(line[1])})
        else:
            rows = queries
            column = "query"
            if "topics" in path.name:
                rows = topics
                column = "topic"
            for rank, line in enumerate(lines[1:], start=1):
                growth, breakout = growth_or_breakout(line[2])
                breakouts += breakout
                rows.append({
                    "product_id": product_id,
                    "rank": rank,
                    column: line[0],
                    "search_interest": int(line[1]),
                    "increase_pct": growth,
                    "breakout": breakout,
                })
    print(f"products: {len(products)} products, {breakouts} Breakout values stored as a flag")
    return products, interest, queries, topics


def write_csv(path, rows):
    """Write a list of dicts to a CSV file, with the dict keys as the header."""
    with open(path, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{path.name}: {len(rows)} rows")


def main():
    categories, monthly = read_monthly_interest(TRENDS / "interest_monthly_us.csv")

    related = []
    for category in categories:
        # "skin care" is in the file related_skin_care.csv
        file_name = "related_" + category["name"].replace(" ", "_") + ".csv"
        related.extend(read_related_searches(TRENDS / file_name, category["category_id"]))

    sales = read_sales_growth(DATA / "sales" / "prestige_sales_growth_2026.csv", categories)

    pinterest_trends = []
    pinterest_weekly = []
    for path in sorted((DATA / "pinterest").glob("*.csv")):
        trends, weekly = read_pinterest(path, categories)
        pinterest_trends.extend(trends)
        pinterest_weekly.extend(weekly)

    write_csv(DATA / "categories.csv", categories)
    write_csv(DATA / "monthly_interest.csv", monthly)
    write_csv(DATA / "related_searches.csv", related)
    write_csv(DATA / "sales_growth.csv", sales)
    write_csv(DATA / "pinterest_trends.csv", pinterest_trends)
    write_csv(DATA / "pinterest_weekly.csv", pinterest_weekly)

    products, product_interest, product_queries, product_topics = read_products(DATA / "products", categories)
    write_csv(DATA / "products.csv", products)
    write_csv(DATA / "product_interest.csv", product_interest)
    write_csv(DATA / "product_queries.csv", product_queries)
    write_csv(DATA / "product_topics.csv", product_topics)


if __name__ == "__main__":
    main()
