import marimo

__generated_with = "0.25.1"
app = marimo.App(width="medium", app_title="Marma Radar", css_file="marma.css")


@app.cell
def _():
    import os
    import re

    import altair as alt
    import duckdb
    import marimo as mo

    # Chart fonts and colors to match the MARMA EDIT Substack.
    @alt.theme.register("marma", enable=True)
    def _marma_theme():
        return alt.theme.ThemeConfig({
            "config": {
                "font": "Inter, Helvetica Neue, Arial, sans-serif",
                "background": "#ffffff",
                "view": {"stroke": None},
                "title": {"color": "#15394b", "fontSize": 15, "fontWeight": 700, "anchor": "start"},
                "axis": {"labelColor": "#5b6770", "titleColor": "#5b6770", "gridColor": "#efe9de", "domainColor": "#cfc6b6"},
                "legend": {"labelColor": "#5b6770", "titleColor": "#5b6770"},
            }
        })

    database = mo.notebook_dir() / "db" / "database.duckdb"

    def ask(sql, params=None):
        with duckdb.connect(database, read_only=True) as _con:
            return _con.sql(sql, params=params).pl()

    return alt, ask, mo, os, re


@app.cell(hide_code=True)
def _(mo):
    # The banner at the top, in the colors and fonts of the MARMA EDIT Substack.
    mo.Html("""
    <div style="background:#15394b; color:#f3ead8; border-radius:18px; padding:44px 44px 36px;
                font-family:'Spectral', Georgia, serif;">
      <div style="font-family:'Inter', Arial, sans-serif; font-size:0.78rem; letter-spacing:0.22em;
                  text-transform:uppercase; opacity:0.85;">Marma Radar · from @MarmaProject</div>
      <div style="font-family:'Inter', Arial, sans-serif; font-weight:800; font-size:2.6rem;
                  line-height:1.1; margin:14px 0 16px; color:#f3ead8;">
        What's rising in beauty,<br>and is the demand real?</div>
      <div style="font-size:1.12rem; line-height:1.6; max-width:640px; opacity:0.95;">
        Where should a beauty brand put its effort and budget next? Pick a category, ask a
        question, and Marma Radar reads three signals for you: five years of US Google
        searches, the trends breaking on Pinterest, and prestige sales growth from Circana.
      </div>
      <div style="display:flex; flex-wrap:wrap; gap:10px; margin-top:24px;
                  font-family:'Inter', Arial, sans-serif; font-size:0.8rem; font-weight:600;">
        <span style="border:1px solid rgba(243,234,216,0.5); border-radius:999px; padding:6px 14px;">5 years of Google searches</span>
        <span style="border:1px solid rgba(243,234,216,0.5); border-radius:999px; padding:6px 14px;">111 Pinterest trends</span>
        <span style="border:1px solid rgba(243,234,216,0.5); border-radius:999px; padding:6px 14px;">Prestige sales by category</span>
        <span style="border:1px solid rgba(243,234,216,0.5); border-radius:999px; padding:6px 14px;">8 product deep-dives</span>
      </div>
    </div>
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
    go = mo.ui.run_button(label="Show me", kind="danger")

    mo.vstack([
        category,
        question,
        mo.md(
            "*For example: \"Which trend should we invest more in?\" or "
            "\"Which category should we focus on during the holiday season?\"*"
        ),
        go,
    ]).style({
        "background": "#ffffff",
        "border": "1px solid #e3dccf",
        "border-radius": "18px",
        "padding": "26px 28px",
        "margin-top": "18px",
        "box-shadow": "0 6px 24px rgba(21, 57, 75, 0.08)",
    })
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

    def product_seasonality(product_name):
        # Average interest for each calendar month, as an index (1.0 = an average month) and as a
        # share of the year. It stops before April 2026, when every search jumped at once.
        return ask("""
            WITH by_month AS (
                SELECT month(i.month) AS month_number, AVG(i.interest) AS avg_interest
                FROM product_interest AS i
                JOIN products AS p ON p.product_id = i.product_id
                WHERE p.name = ?
                  AND i.month < DATE '2026-04-01'
                GROUP BY month(i.month)
            )
            SELECT month_number,
                   strftime(make_date(2000, month_number, 1), '%b') AS month_name,
                   ROUND(avg_interest, 1) AS avg_interest,
                   ROUND(avg_interest / AVG(avg_interest) OVER (), 2) AS seasonality_index,
                   ROUND(100 * avg_interest / SUM(avg_interest) OVER (), 1) AS budget_share_pct
            FROM by_month
            ORDER BY month_number
        """, params=[product_name])

    def product_drivers(product_name):
        # What people search for around the product, weighted by volume like the other tables.
        # A Breakout grew more than 5,000%, so almost all of its interest is new.
        return ask("""
            SELECT q.query,
                   q.search_interest,
                   CASE WHEN q.breakout THEN 'Breakout' ELSE q.increase_pct || '%' END AS increase,
                   ROUND(CASE WHEN q.breakout THEN q.search_interest
                              ELSE q.search_interest * q.increase_pct / NULLIF(100.0 + q.increase_pct, 0)
                         END, 1) AS interest_gained
            FROM product_queries AS q
            JOIN products AS p ON p.product_id = q.product_id
            WHERE p.name = ?
            ORDER BY interest_gained DESC NULLS LAST
            LIMIT 10
        """, params=[product_name])

    def product_topics_for(product_name):
        return ask("""
            SELECT t.topic, t.search_interest,
                   CASE WHEN t.breakout THEN 'Breakout' ELSE t.increase_pct || '%' END AS increase
            FROM product_topics AS t
            JOIN products AS p ON p.product_id = t.product_id
            WHERE p.name = ?
            ORDER BY t.rank
            LIMIT 8
        """, params=[product_name])

    return (
        holiday_lift,
        interest_over_time,
        product_drivers,
        product_seasonality,
        product_topics_for,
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
    return (
        CATEGORY_COLORS,
        chart,
        facts,
        pinterest,
        pinterest_chart,
        result,
        sales,
        sales_chart,
    )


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
        return mo.ui.table(_renamed, format_mapping=_mapping, selection=None, show_download=False, show_column_summaries=False)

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
    copy_go = mo.ui.run_button(label="Suggest social copy", kind="danger")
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
def _(ask, chosen, mo):
    # My classmate's feedback: see how demand for one product changes through the year.
    _products = ask("""
        SELECT p.name, c.name AS category
        FROM products AS p
        JOIN categories AS c ON c.category_id = p.category_id
        ORDER BY c.category_id, p.product_id
    """)
    _default = _products.filter(_products["category"] == chosen)["name"][0]
    product = mo.ui.dropdown(_products["name"].to_list(), value=_default, label="Product")
    product_go = mo.ui.run_button(label="Show product timing", kind="danger")
    mo.vstack([
        mo.md("## Product Seasonality"),
        mo.md(
            "When does demand for one product peak, how should a yearly marketing budget be "
            "spread across the months, and what are people searching for around it?"
        ),
        mo.hstack([product, product_go], justify="start"),
    ])
    return product, product_go


@app.cell
def _(
    CATEGORY_COLORS,
    alt,
    ask,
    mo,
    product,
    product_drivers,
    product_go,
    product_seasonality,
    product_topics_for,
    re,
    write_takeaways,
):
    mo.stop(not product_go.value, mo.md("*Pick a product, then click **Show product timing**.*"))

    _name = product.value
    _category = ask("""
        SELECT c.name FROM products AS p JOIN categories AS c ON c.category_id = p.category_id
        WHERE p.name = ?
    """, params=[_name])["name"][0]
    seasons = product_seasonality(_name)
    drivers = product_drivers(_name)
    topics = product_topics_for(_name)

    _product_facts = (
        f"Product: {_name}. US Google search interest by calendar month, December 2021 to "
        "March 2026 (index 1.0 = an average month; budget share = the month's share of the year's searches):\n"
    )
    for _row in seasons.iter_rows(named=True):
        _product_facts += (
            f"- {_row['month_name']}: index {_row['seasonality_index']}, budget share {_row['budget_share_pct']}%\n"
        )
    _product_facts += "Top searches around it, weighted by volume:\n"
    for _row in drivers.iter_rows(named=True):
        _product_facts += (
            f"- {_row['query']}: search interest {_row['search_interest']}, increase {_row['increase']}, "
            f"interest gained {_row['interest_gained']}\n"
        )
    _product_facts += "Top topics: " + ", ".join(topics["topic"].to_list())

    product_takeaways = write_takeaways(
        f"When should we spend on {_name} marketing, how much each month, and what is driving people to buy it?",
        _product_facts,
    )
    _given = set()
    for _number in re.findall(r"\d+(?:\.\d+)?", _product_facts.replace(",", "")):
        _given.add(float(_number))
    _not_given = []
    for _number in re.findall(r"\d+(?:\.\d+)?", product_takeaways.replace(",", "")):
        if float(_number) not in _given:
            _not_given.append(_number)
    _note = mo.md("")
    if _not_given:
        _note = mo.callout(
            mo.md("These numbers in the takeaways are not in the data, so check them: " + ", ".join(_not_given)),
            kind="warn",
        )

    _season_chart = (
        alt.Chart(seasons)
        .mark_bar(color=CATEGORY_COLORS[_category])
        .encode(
            x=alt.X("month_name:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y(
                "budget_share_pct:Q",
                title="Share of the year's searches",
                axis=alt.Axis(labelExpr="format(datum.value, ',') + '%'"),
            ),
            tooltip=[
                alt.Tooltip("month_name:N", title="Month"),
                alt.Tooltip("seasonality_index:Q", title="Seasonality index", format=",.2f"),
                alt.Tooltip("budget_share_pct:Q", title="Budget share (%)", format=",.1f"),
            ],
        )
        .properties(title=f"When people search for {_name}: suggested budget share by month", height=300, width=460)
    )
    _season_table = mo.ui.table(
        seasons.select(["month_name", "seasonality_index", "budget_share_pct"]).rename({
            "month_name": "Month",
            "seasonality_index": "Seasonality index",
            "budget_share_pct": "Budget share",
        }),
        format_mapping={"Seasonality index": "{:,.2f}x", "Budget share": "{:,.1f}%"},
        selection=None,
        show_download=False,
        show_column_summaries=False,
        page_size=12,
    )
    _drivers_table = mo.ui.table(
        drivers.rename({
            "query": "Search",
            "search_interest": "Search interest",
            "increase": "Increase",
            "interest_gained": "Interest gained",
        }),
        format_mapping={"Search interest": "{:,.0f}", "Interest gained": "{:,.1f}"},
        selection=None,
        show_download=False,
        show_column_summaries=False,
    )
    _topics_table = mo.ui.table(
        topics.rename({"topic": "Topic", "search_interest": "Search interest", "increase": "Increase"}),
        format_mapping={"Search interest": "{:,.0f}"},
        selection=None,
        show_download=False,
        show_column_summaries=False,
    )
    mo.vstack([
        mo.md(f"### {_name.capitalize()}: Timing and Drivers"),
        mo.md(product_takeaways),
        _note,
        mo.hstack([_season_chart, _season_table], widths=[3, 2]),
        mo.md(
            "**What's driving it:** the searches people make around the product, ranked by "
            "interest gained, and the topics Google groups them into. *Breakout* means growth "
            "above 5,000%."
        ),
        mo.hstack([_drivers_table, _topics_table], widths=[3, 2]),
        mo.md(
            "*Source: Google Trends, https://trends.google.com, United States, downloaded 2026-12-16. "
            "Seasonality uses December 2021 to March 2026, leaving out April 2026 onward, when every "
            "search jumped at once. The budget share follows search demand; it is a starting point, "
            "not a media plan.*"
        ),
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
        mo.ui.table(check_rows, selection=None, show_download=False, show_column_summaries=False),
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
