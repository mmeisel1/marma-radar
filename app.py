import marimo

__generated_with = "0.25.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import os
    import re

    import altair as alt
    import duckdb
    import marimo as mo

    database = mo.notebook_dir() / "db" / "database.duckdb"

    def ask(sql, params=None):
        with duckdb.connect(database, read_only=True) as _con:
            return _con.sql(sql, params=params).pl()

    return alt, ask, mo, os, re


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    # Marma Radar

    **Where should a beauty brand put its effort and budget next?** Pick a category,
    ask a question, and see what five years of US Google searches say about it.
    """)
    return


@app.cell
def _(ask, mo):
    category_names = ask("SELECT name FROM categories ORDER BY category_id")["name"].to_list()

    category = mo.ui.dropdown(category_names, value="fragrance", label="Category")
    question = mo.ui.text_area(
        value="Which trend should we invest more in?",
        label="Your question",
        full_width=True,
    )
    go = mo.ui.run_button(label="Show me")

    mo.vstack([
        category,
        question,
        mo.md(
            "*For example: \"Which trend should we invest more in?\" or "
            "\"Which category should we focus on during the holiday season?\"*"
        ),
        go,
    ])
    return category, go, question


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ---
    ## The AI Step

    The model has two jobs. First it reads the question and picks one of two labels:
    `invest` (which searches are rising) or `timing` (when in the year a category
    peaks). The label picks which query runs, so the user's words never reach the SQL.
    Then it turns the numbers the query returned into takeaways.
    """)
    return


@app.cell
def _(mo, os):
    from dotenv import load_dotenv

    # On my computer the key comes from .env; on Render it comes from the service's settings.
    load_dotenv(mo.notebook_dir() / ".env", override=True)

    client = None
    if os.environ.get("OPENROUTER_API_KEY"):
        import anthropic

        client = anthropic.Anthropic(
            api_key=os.environ["OPENROUTER_API_KEY"],
            base_url="https://openrouter.ai/api",
        )
    MODEL = "deepseek/deepseek-v4.1-flash-1017"

    def text_of(model_reply):
        return "".join(block.text for block in model_reply.content if block.type == "text")

    return MODEL, client, text_of


@app.cell
def _(MODEL, client, text_of):
    QUESTION_TYPES = {
        "invest": "which searches, products or trends are rising and worth investing in",
        "timing": "when in the year a category peaks, such as the holiday season or a month",
    }

    def choose_question_type(sentence):
        _instructions = (
            "A beauty brand manager asked a question about Google search trends. "
            "Reply with exactly one of these labels and nothing else:\n"
        )
        for _label, _meaning in QUESTION_TYPES.items():
            _instructions += f"{_label}: {_meaning}\n"
        _instructions += "none: the question is about neither"

        model_reply = client.messages.create(
            model=MODEL,
            max_tokens=20,
            thinking={"type": "disabled"},
            system=_instructions,
            messages=[{"role": "user", "content": sentence}],
        )
        label = text_of(model_reply).strip().strip(".").lower()
        if label in QUESTION_TYPES:
            return label
        return None

    def write_takeaways(question_text, facts):
        model_reply = client.messages.create(
            model=MODEL,
            max_tokens=400,
            thinking={"type": "disabled"},
            system=(
                "You advise a brand marketing manager at a beauty retailer. "
                "Answer their question with three short takeaways, as a markdown list, "
                "each one a concrete next step. Use only the numbers in the facts, "
                "and compute no new ones. Google search interest is a proxy for demand, "
                "not sales. Some related searches are brands, retailers or unrelated "
                "topics: say so when it matters."
            ),
            messages=[{"role": "user", "content": f"Question: {question_text}\n\nFacts:\n{facts}"}],
        )
        return text_of(model_reply)

    return choose_question_type, write_takeaways


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ## The Queries

    Both join a data table to `categories` on `category_id`, and take the category
    the user picked as a parameter with `?`.
    """)
    return


@app.cell
def _(ask):
    def rising_searches(category_name):
        return ask("""
            SELECT r.query, r.search_interest, r.increase_pct
            FROM related_searches AS r
            JOIN categories AS c ON c.category_id = r.category_id
            WHERE c.name = ?
            ORDER BY r.increase_pct DESC
            LIMIT 10
        """, params=[category_name])

    def holiday_lift():
        # For every category: average interest in November and December against the other months.
        return ask("""
            SELECT c.name AS category,
                   ROUND(AVG(CASE WHEN month(m.month) IN (11, 12) THEN m.interest END), 1) AS holiday_avg,
                   ROUND(AVG(CASE WHEN month(m.month) NOT IN (11, 12) THEN m.interest END), 1) AS rest_of_year_avg,
                   ROUND(100 * (AVG(CASE WHEN month(m.month) IN (11, 12) THEN m.interest END)
                              / AVG(CASE WHEN month(m.month) NOT IN (11, 12) THEN m.interest END) - 1), 1) AS holiday_lift_pct
            FROM monthly_interest AS m
            JOIN categories AS c ON c.category_id = m.category_id
            GROUP BY c.name
            ORDER BY holiday_lift_pct DESC
        """)

    def interest_over_time(category_name):
        return ask("""
            SELECT m.month, m.interest
            FROM monthly_interest AS m
            JOIN categories AS c ON c.category_id = m.category_id
            WHERE c.name = ?
            ORDER BY m.month
        """, params=[category_name])

    return holiday_lift, interest_over_time, rising_searches


@app.cell
def _(category, choose_question_type, client, go, mo, question):
    mo.stop(not go.value, mo.md("*Pick a category, write a question, then click **Show me**.*"))
    mo.stop(
        client is None,
        mo.callout(mo.md("The AI step has no key. Add `OPENROUTER_API_KEY` to `.env`, or to Render's settings."), kind="danger"),
    )
    question_type = choose_question_type(question.value)
    mo.stop(
        question_type is None,
        mo.callout(mo.md(
            "Marma Radar answers two kinds of questions: **what is rising** and **when a category peaks**. "
            "Try rewording yours."
        ), kind="warn"),
    )
    chosen = category.value
    return chosen, question_type


@app.cell
def _(
    alt,
    chosen,
    holiday_lift,
    interest_over_time,
    question_type,
    rising_searches,
):
    if question_type == "invest":
        result = rising_searches(chosen)
        facts = f"Category: {chosen}. The 10 fastest-rising related Google searches in the US:\n"
        for _row in result.iter_rows(named=True):
            facts += f"- {_row['query']}: search interest {_row['search_interest']}, increase {_row['increase_pct']}%\n"
        chart = (
            alt.Chart(result)
            .mark_bar()
            .encode(
                x=alt.X("increase_pct:Q", title="Increase in searches (%)"),
                y=alt.Y("query:N", sort="-x", title=None),
                tooltip=["query", "search_interest", "increase_pct"],
            )
            .properties(title=f"Fastest-rising searches in {chosen}", height=300)
        )
    else:
        result = holiday_lift()
        facts = (
            "Average US Google search interest (0 to 100) in November and December, "
            "against the other months, December 2021 to November 2026:\n"
        )
        for _row in result.iter_rows(named=True):
            facts += (
                f"- {_row['category']}: holiday {_row['holiday_avg']}, rest of year "
                f"{_row['rest_of_year_avg']}, holiday lift {_row['holiday_lift_pct']}%\n"
            )
        facts += f"The user picked {chosen}."
        chart = (
            alt.Chart(interest_over_time(chosen))
            .mark_line(point=True)
            .encode(
                x=alt.X("month:T", title=None),
                y=alt.Y("interest:Q", title="Search interest (0 to 100)"),
                tooltip=["month", "interest"],
            )
            .properties(title=f"US search interest in {chosen}, month by month", height=300)
        )
    return chart, facts, result


@app.cell
def _(chart, facts, mo, question, re, result, write_takeaways):
    takeaways = write_takeaways(question.value, facts)

    # Every number in the takeaways should come from the facts. List any that do not.
    _given = set(re.findall(r"\d+(?:\.\d+)?", facts.replace(",", "")))
    _written = re.findall(r"\d+(?:\.\d+)?", takeaways.replace(",", ""))
    numbers_not_given = []
    for _number in _written:
        if _number not in _given:
            numbers_not_given.append(_number)

    _note = mo.md("")
    if numbers_not_given:
        _note = mo.callout(
            mo.md("These numbers in the takeaways are not in the data, so check them: " + ", ".join(numbers_not_given)),
            kind="warn",
        )

    mo.vstack([
        mo.md("## Takeaways"),
        mo.md(takeaways),
        _note,
        mo.hstack([chart, result], widths=[3, 2]),
        mo.md(
            "*Source: Google Trends, https://trends.google.com, United States, December 2021 to "
            "November 2026, downloaded 2026-11-29. Search interest is a proxy for demand, not sales. "
            "In April to June 2026 all four categories rise together, which may be a change in how "
            "Google measures rather than a real trend.*"
        ),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""
    ---
    ## How I Know These Numbers Are Right

    The holiday lift for each category, computed again with a plain loop over
    `db/data/monthly_interest.csv`, and compared with what the SQL query returns.
    """)
    return


@app.cell
def _(holiday_lift, mo):
    import csv

    _data = mo.notebook_dir() / "db" / "data"

    names = {}
    with open(_data / "categories.csv", newline="") as _file:
        for _line in csv.DictReader(_file):
            names[_line["category_id"]] = _line["name"]

    holiday = {}
    rest = {}
    for _name in names.values():
        holiday[_name] = []
        rest[_name] = []
    with open(_data / "monthly_interest.csv", newline="") as _file:
        for _line in csv.DictReader(_file):
            _name = names[_line["category_id"]]
            _month_number = int(_line["month"][5:7])
            if _month_number in (11, 12):
                holiday[_name].append(int(_line["interest"]))
            else:
                rest[_name].append(int(_line["interest"]))

    from_sql = {}
    for _row in holiday_lift().iter_rows(named=True):
        from_sql[_row["category"]] = _row["holiday_lift_pct"]

    check_rows = []
    for _name in names.values():
        _loop_lift = round(100 * ((sum(holiday[_name]) / len(holiday[_name])) / (sum(rest[_name]) / len(rest[_name])) - 1), 1)
        check_rows.append({
            "category": _name,
            "loop": _loop_lift,
            "sql": from_sql[_name],
            "agree": _loop_lift == from_sql[_name],
        })
    check_rows
    return


if __name__ == "__main__":
    app.run()