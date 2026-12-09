"""Turn the Google Trends CSV files in db/data/trends/ into three clean CSV files.

Sources:
    Google Trends, https://trends.google.com, United States, past 5 years,
    downloaded on 2026-11-29.
    Statista, "Prestige beauty sales growth in the United States in 2026, by segment"
    (data from Circana, Q1 2026 against Q1 2025), downloaded on 2026-12-08.

Reads:
    db/data/trends/interest_monthly_us.csv          one column per category, one row per month
    db/data/trends/related_<category>.csv           the top 50 related searches for one category
    db/data/sales/prestige_sales_growth_2026.csv    one row per segment

Writes:
    db/data/categories.csv         one row per category
    db/data/monthly_interest.csv   one row per category per month
    db/data/related_searches.csv   one row per related search
    db/data/sales_growth.csv       one row per category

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

    write_csv(DATA / "categories.csv", categories)
    write_csv(DATA / "monthly_interest.csv", monthly)
    write_csv(DATA / "related_searches.csv", related)
    write_csv(DATA / "sales_growth.csv", sales)


if __name__ == "__main__":
    main()
