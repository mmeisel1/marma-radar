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
    ask a question, and Marma Radar reads three signals for you: five years of US
    Google searches, the trends breaking on Pinterest (where shoppers go for
    inspiration before they buy), and prestige sales growth from Circana, via
    Statista, to show whether the demand is real.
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

    def write_social_copy(category_name, platform, tone, keywords):
        # Diana's feedback: turn the searches people make into social copy the team can adapt.
        model_reply = client.messages.create(
            model=MODEL,
            max_tokens=700,
            thinking={"type": "disabled"},
            system=(
                "You write social media copy for the marketing team of a beauty brand. "
                f"Write 3 short post options for {platform} in a {tone} tone about {category_name}. "
                "Build each post around one or two of the search keywords the user gives you, "
                "using their exact wording so the post matches what people search for. "
                "For each option write: a hook line, one or two sentences, a call to action, "
                "and 3 to 5 hashtags made from the keywords. Number the options 1 to 3 and "
                "use plain text, no markdown. Do not invent statistics, prices or product "
                "claims, and do not name any brand that appears in the keywords."
            ),
            messages=[{"role": "user", "content": "Search keywords, most popular first:\n" + "\n".join(keywords)}],
        )
        return text_of(model_reply)

    return choose_question_type, write_social_copy, write_takeaways


@app.cell
def _(ask):
    def rising_searches(category_name):
        return ask("""
            SELECT r.query,
                   r.search_interest,
                   r.increase_pct,
                   -- Interest now, minus the interest it had before the increase:
                   -- a big % on a small search adds few points, so this column
                   -- weighs growth by how much people search.
                   ROUND(r.search_interest * r.increase_pct / (100.0 + r.increase_pct), 1) AS interest_gained
            FROM related_searches AS r
            JOIN categories AS c ON c.category_id = r.category_id
            WHERE c.name = ?
            ORDER BY interest_gained DESC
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

    def interest_over_time():
        return ask("""
            SELECT c.name AS category, m.month, m.interest
            FROM monthly_interest AS m
            JOIN categories AS c ON c.category_id = m.category_id
            ORDER BY c.name, m.month
        """)

    def searches_vs_sales():
        # Search growth in Q1 2026 against Q1 2025, next to prestige sales growth for the same quarter.
        return ask("""
            WITH quarter_searches AS (
                SELECT category_id,
                       AVG(CASE WHEN month BETWEEN DATE '2026-01-01' AND DATE '2026-03-01' THEN interest END) AS q1_2026,
                       AVG(CASE WHEN month BETWEEN DATE '2025-01-01' AND DATE '2025-03-01' THEN interest END) AS q1_2025
                FROM monthly_interest
                GROUP BY category_id
            )
            SELECT c.name AS category,
                   ROUND(q.q1_2025, 1) AS searches_q1_2025,
                   ROUND(q.q1_2026, 1) AS searches_q1_2026,
                   ROUND(q.q1_2026 - q.q1_2025, 1) AS search_points_gained,
                   ROUND(100 * (q.q1_2026 / q.q1_2025 - 1), 1) AS search_growth_pct,
                   s.growth_pct AS sales_growth_pct
            FROM categories AS c
            JOIN quarter_searches AS q ON q.category_id = c.category_id
            JOIN sales_growth AS s ON s.category_id = c.category_id
            WHERE s.period = '2026-Q1'
            ORDER BY s.growth_pct DESC, c.name
        """)

    def pinterest_rising(category_name):
        # The category's Pinterest trends, weighted by volume the same way as the Google searches.
        # The category's own keyword (e.g. "fragrance") is left out: the chart shows it.
        return ask("""
            SELECT t.trend,
                   t.normalized_volume,
                   t.yearly_change_pct,
                   ROUND(t.normalized_volume * t.yearly_change_pct
                         / NULLIF(100.0 + t.yearly_change_pct, 0), 1) AS volume_gained
            FROM pinterest_trends AS t
            JOIN categories AS c ON c.category_id = t.category_id
            WHERE c.name = ?
              AND t.trend <> c.name
              AND t.normalized_volume IS NOT NULL
            ORDER BY volume_gained DESC
            LIMIT 8
        """, params=[category_name])

    def pinterest_weekly_for(category_name):
        # Week by week, the category's own keyword on Pinterest (three tables joined).
        return ask("""
            SELECT w.week, w.volume, t.yearly_change_pct
            FROM pinterest_weekly AS w
            JOIN pinterest_trends AS t ON t.category_id = w.category_id AND t.trend = w.trend
            JOIN categories AS c ON c.category_id = t.category_id
            WHERE c.name = ?
              AND t.trend = c.name
            ORDER BY w.week
        """, params=[category_name])

    return (
        holiday_lift,
        interest_over_time,
        pinterest_rising,
        pinterest_weekly_for,
        rising_searches,
        searches_vs_sales,
    )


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
    pinterest_rising,
    pinterest_weekly_for,
    question_type,
    rising_searches,
    searches_vs_sales,
):
    # One color per category: pinks and purples.
    CATEGORY_COLORS = {
        "skin care": "#F06BA8",  # pink
        "makeup": "#C2185B",     # raspberry
        "fragrance": "#7B2CBF",  # purple
        "hair care": "#B388EB",  # lavender
    }

    if question_type == "invest":
        result = rising_searches(chosen)
        facts = (
            f"Category: {chosen}. The 10 related Google searches in the US that gained the most "
            "interest points (search interest 0 to 100, weighted by its % increase):\n"
        )
        for _row in result.iter_rows(named=True):
            facts += (
                f"- {_row['query']}: search interest {_row['search_interest']:,}, "
                f"increase {_row['increase_pct']:,}%, interest gained {_row['interest_gained']:,}\n"
            )
        chart = (
            alt.Chart(result)
            .mark_bar(color=CATEGORY_COLORS[chosen])
            .encode(
                x=alt.X("interest_gained:Q", title="Interest gained (points)", axis=alt.Axis(format=",")),
                y=alt.Y("query:N", sort="-x", title=None),
                tooltip=[
                    alt.Tooltip("query:N", title="Search"),
                    alt.Tooltip("search_interest:Q", title="Search interest", format=","),
                    alt.Tooltip("increase_pct:Q", title="Increase (%)", format=","),
                    alt.Tooltip("interest_gained:Q", title="Interest gained", format=",.1f"),
                ],
            )
            .properties(title=f"Rising searches in {chosen}, weighted by volume", height=300)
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
                f"{_row['rest_of_year_avg']}, holiday lift {_row['holiday_lift_pct']:,}%\n"
            )
        facts += f"The user picked {chosen}."
        chart = (
            alt.Chart(interest_over_time())
            .mark_line(point=True)
            .encode(
                x=alt.X("month:T", title=None),
                y=alt.Y("interest:Q", title="Search interest (0 to 100)"),
                color=alt.Color(
                    "category:N",
                    scale=alt.Scale(
                        domain=list(CATEGORY_COLORS.keys()),
                        range=list(CATEGORY_COLORS.values()),
                    ),
                    title="Category",
                ),
                tooltip=[
                    alt.Tooltip("category:N", title="Category"),
                    alt.Tooltip("month:T", title="Month", format="%b %Y"),
                    alt.Tooltip("interest:Q", title="Search interest", format=","),
                ],
            )
            .properties(title="US search interest by category, month by month", height=300)
        )

    # Searches against real sales, for every question.
    sales = searches_vs_sales()
    facts += (
        "\nGrowth in Q1 2026 against Q1 2025: US Google search interest, and US prestige "
        "beauty sales (Circana):\n"
    )
    for _row in sales.iter_rows(named=True):
        facts += (
            f"- {_row['category']}: search interest {_row['searches_q1_2025']:,} to "
            f"{_row['searches_q1_2026']:,} ({_row['search_points_gained']:,} points, "
            f"{_row['search_growth_pct']:,}%), sales {_row['sales_growth_pct']:,}%\n"
        )

    _long = sales.select(["category", "search_growth_pct", "sales_growth_pct"]).unpivot(
        index="category",
        on=["search_growth_pct", "sales_growth_pct"],
        variable_name="measure",
        value_name="growth_pct",
    )
    _long = _long.with_columns(
        _long["measure"].replace({"search_growth_pct": "Google searches", "sales_growth_pct": "Prestige sales"})
    )
    sales_chart = (
        alt.Chart(_long)
        .mark_bar()
        .encode(
            x=alt.X("category:N", title=None, axis=alt.Axis(labelAngle=0)),
            xOffset=alt.XOffset("measure:N"),
            y=alt.Y(
                "growth_pct:Q",
                title="Growth, Q1 2026 vs Q1 2025",
                axis=alt.Axis(labelExpr="format(datum.value, ',') + '%'"),
            ),
            color=alt.Color(
                "category:N",
                scale=alt.Scale(
                    domain=list(CATEGORY_COLORS.keys()),
                    range=list(CATEGORY_COLORS.values()),
                ),
                legend=None,
            ),
            opacity=alt.Opacity(
                "measure:N",
                scale=alt.Scale(domain=["Google searches", "Prestige sales"], range=[0.45, 1.0]),
                title="Bar",
            ),
            tooltip=[
                alt.Tooltip("category:N", title="Category"),
                alt.Tooltip("measure:N", title="Measure"),
                alt.Tooltip("growth_pct:Q", title="Growth (%)", format=",.1f"),
            ],
        )
        .properties(title="Do searches have sales behind them?", height=300)
    )

    # Pinterest: where people look for inspiration before they buy.
    pinterest = pinterest_rising(chosen)
    _weekly = pinterest_weekly_for(chosen)
    _yearly = _weekly["yearly_change_pct"][0]
    facts += (
        f"\nPinterest (US, Beauty, last 365 days): searches for \"{chosen}\" changed {_yearly:,}% "
        "over the year. Its top Pinterest trends, weighted by volume (volume 0 to 100):\n"
    )
    for _row in pinterest.iter_rows(named=True):
        facts += (
            f"- {_row['trend']}: volume {_row['normalized_volume']:,}, yearly change "
            f"{_row['yearly_change_pct']:,}%, volume gained {_row['volume_gained']:,}\n"
        )
    pinterest_chart = (
        alt.Chart(_weekly)
        .mark_line(color=CATEGORY_COLORS[chosen], point=alt.OverlayMarkDef(color=CATEGORY_COLORS[chosen]))
        .encode(
            x=alt.X("week:T", title=None),
            y=alt.Y("volume:Q", title="Pinterest searches (100 = busiest week)"),
            tooltip=[
                alt.Tooltip("week:T", title="Week of", format="%b %d, %Y"),
                alt.Tooltip("volume:Q", title="Search volume", format=","),
            ],
        )
        .properties(
            title=f"Pinterest searches for \"{chosen}\", week by week ({_yearly:,}% over the year)",
            height=300,
        )
    )
    return chart, facts, pinterest, pinterest_chart, result, sales, sales_chart


@app.cell
def _(
    chart,
    facts,
    mo,
    pinterest,
    pinterest_chart,
    question,
    re,
    result,
    sales,
    sales_chart,
    write_takeaways,
):
    takeaways = write_takeaways(question.value, facts)

    # Every number in the takeaways should come from the facts. List any that do not.
    # float() makes "100" and "100.0" count as the same number.
    _given = set()
    for _number in re.findall(r"\d+(?:\.\d+)?", facts.replace(",", "")):
        _given.add(float(_number))
    numbers_not_given = []
    for _number in re.findall(r"\d+(?:\.\d+)?", takeaways.replace(",", "")):
        if float(_number) not in _given:
            numbers_not_given.append(_number)

    _note = mo.md("")
    if numbers_not_given:
        _note = mo.callout(
            mo.md("These numbers in the takeaways are not in the data, so check them: " + ", ".join(numbers_not_given)),
            kind="warn",
        )

    # Tables for people: readable column names, commas in numbers, % on percentages.
    # The data underneath stays numeric, so the charts and the facts still work.
    _pretty_names = {
        "query": "Search",
        "search_interest": "Search interest",
        "increase_pct": "Increase",
        "interest_gained": "Interest gained",
        "category": "Category",
        "holiday_avg": "Nov-Dec average",
        "rest_of_year_avg": "Rest of year average",
        "holiday_lift_pct": "Holiday lift",
        "searches_q1_2025": "Searches Q1 2025",
        "searches_q1_2026": "Searches Q1 2026",
        "search_points_gained": "Points gained",
        "search_growth_pct": "Search growth",
        "sales_growth_pct": "Sales growth",
        "trend": "Pinterest trend",
        "normalized_volume": "Volume",
        "yearly_change_pct": "Yearly change",
        "volume_gained": "Volume gained",
    }
    _formats = {
        "Search interest": "{:,.0f}",
        "Increase": "{:,.0f}%",
        "Interest gained": "{:,.1f}",
        "Nov-Dec average": "{:,.1f}",
        "Rest of year average": "{:,.1f}",
        "Holiday lift": "{:,.1f}%",
        "Searches Q1 2025": "{:,.1f}",
        "Searches Q1 2026": "{:,.1f}",
        "Points gained": "{:,.1f}",
        "Search growth": "{:,.1f}%",
        "Sales growth": "{:,.0f}%",
        "Volume": "{:,.0f}",
        "Yearly change": "{:,.0f}%",
        "Volume gained": "{:,.1f}",
    }

    def pretty_table(frame):
        _names = {}
        for _column in frame.columns:
            _names[_column] = _pretty_names.get(_column, _column)
        _renamed = frame.rename(_names)
        _mapping = {}
        for _column in _renamed.columns:
            if _column in _formats:
                _mapping[_column] = _formats[_column]
        return mo.ui.table(_renamed, format_mapping=_mapping, selection=None, show_download=False)

    mo.vstack([
        mo.md("## Takeaways"),
        mo.md(takeaways),
        _note,
        mo.hstack([chart, pretty_table(result)], widths=[3, 2]),
        mo.md("## Do Searches Have Sales Behind Them?"),
        sales_chart,
        mo.md(
            "*Points gained* weighs growth by volume: hair care doubled, but only from "
            "3.7 to 7.3 points, while makeup added 7.0 points on a base of 51.7."
        ),
        pretty_table(sales),
        mo.md("## Pinterest: Where Shoppers Look for Inspiration"),
        mo.md(
            "People use Pinterest to plan and discover products before they buy, so its searches "
            "are an early signal of purchase intent. The table ranks the category's top Pinterest "
            "trends by *volume gained*, the same volume weighting as the Google searches above."
        ),
        mo.hstack([pinterest_chart, pretty_table(pinterest)], widths=[3, 2]),
        mo.md(
            "*Sources: Google Trends, https://trends.google.com, United States, December 2021 to "
            "November 2026, downloaded 2026-11-29. Prestige sales growth by segment, Q1 2026 against "
            "Q1 2025: Circana, via Statista, downloaded 2026-12-08. Pinterest Trends, "
            "https://trends.pinterest.com, United States, Beauty, top yearly trends, 365 days ending "
            "2026-12-05; each week's volume is scaled so that trend's busiest week is 100. Search interest is a proxy for "
            "demand; the sales are prestige (department store and specialty) only. Hair care searches "
            "are small numbers (3 to 8), so their growth swings a lot. In April to June 2026 all four "
            "categories rise together in Google Trends, which may be a change in how Google measures "
            "rather than a real trend.*"
        ),
    ])
    return


@app.cell
def _(chosen, mo):
    platform = mo.ui.dropdown(["Instagram", "TikTok", "Pinterest"], value="Instagram", label="Platform")
    tone = mo.ui.dropdown(["expert", "playful", "luxury", "community"], value="expert", label="Tone")
    copy_go = mo.ui.run_button(label="Suggest social copy")
    mo.vstack([
        mo.md(f"## Social Copy Ideas for {chosen}"),
        mo.md(
            "Turn what people search for into post ideas. The copy is built on the category's "
            "top rising Google searches and Pinterest trends. Edit it before you post."
        ),
        mo.hstack([platform, tone, copy_go], justify="start"),
    ])
    return copy_go, platform, tone


@app.cell
def _(
    ask,
    chosen,
    copy_go,
    mo,
    pinterest_rising,
    platform,
    rising_searches,
    tone,
    write_social_copy,
):
    mo.stop(not copy_go.value, mo.md("*Pick a platform and a tone, then click **Suggest social copy**.*"))

    # Leave out searches that are just another category's name, like "skin care" inside hair care.
    _other_names = ask("SELECT name FROM categories WHERE name <> ?", params=[chosen])["name"].to_list()
    copy_keywords = []
    for _query in rising_searches(chosen)["query"].to_list():
        if _query not in _other_names:
            copy_keywords.append(_query)
    for _row in pinterest_rising(chosen).iter_rows(named=True):
        if _row["volume_gained"] > 0 and _row["trend"] not in copy_keywords:
            copy_keywords.append(_row["trend"])

    social_copy = write_social_copy(chosen, platform.value, tone.value, copy_keywords)
    mo.vstack([
        mo.md("**Built from these searches:** " + ", ".join(copy_keywords)),
        mo.ui.text_area(value=social_copy, full_width=True, rows=16),
    ])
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
    return (check_rows,)


@app.cell(hide_code=True)
def _(check_rows, mo):
    # How the tool works, folded away at the bottom so the page stays clean for marketers.
    _how_it_works = mo.md(r"""
    **The AI step.** The model has two jobs. First it reads the question and picks one
    of two labels: `invest` (which searches are rising) or `timing` (when in the year a
    category peaks). The label picks which query runs, so the user's words never reach
    the SQL. Then it turns the numbers the query returned into takeaways, and the page
    lists any number in them that is not in the data. It also writes the social copy.

    **The queries.** Each one joins a data table to `categories` on `category_id`, and
    takes the category the user picked as a parameter with `?`.
    """)
    _all_agree = all(_row["agree"] for _row in check_rows)
    _check = mo.vstack([
        mo.md(
            "The holiday lift for each category, computed again with a plain loop over "
            "`db/data/monthly_interest.csv`, and compared with what the SQL query returns. "
            + ("**All four agree.**" if _all_agree else "**Some do not agree: check the data.**")
        ),
        mo.ui.table(check_rows, selection=None, show_download=False),
    ])
    mo.vstack([
        mo.md("---"),
        mo.accordion({
            "How Marma Radar works": _how_it_works,
            "How I know these numbers are right": _check,
        }),
    ])
    return


if __name__ == "__main__":
    app.run()
