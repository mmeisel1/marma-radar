import marimo

__generated_with = "0.9.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import duckdb

    database = mo.notebook_dir() / "database.duckdb"
    data_dir = mo.notebook_dir() / "data"

    def ask(sql, params=None):
        with duckdb.connect(database, read_only=True) as _con:
            return _con.sql(sql, params=params).pl()
    return ask, data_dir, database, duckdb, mo


@app.cell
def _(mo):
    mo.md(r"""
    # Marma Radar: building the database

    This notebook builds `database.duckdb` from three CSV files in `data/`.
    `load_trends.py` writes those files from the Google Trends downloads in
    `data/trends/`, so run it first:

    ```
    uv run python db/load_trends.py
    uv run python db/build.py
    ```

    **Sources:** Google Trends, https://trends.google.com, United States,
    past 5 years, downloaded on 2026-11-29. Statista, prestige beauty sales growth
    by segment (data from Circana, Q1 2026 against Q1 2025), downloaded on 2026-12-08.
    Pinterest Trends, https://trends.pinterest.com, United States, Beauty, top yearly
    trends, 365 days ending 2026-12-05.
    """)
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## 1. The Tables

    `categories` comes first, because the other two tables point at it with a
    foreign key, and a foreign key can only point at a table that already exists.
    """)
    return


@app.cell
def _():
    SCHEMA = """
    CREATE TABLE categories (
        category_id INTEGER PRIMARY KEY,
        name        VARCHAR NOT NULL UNIQUE
    );

    CREATE TABLE monthly_interest (
        category_id INTEGER NOT NULL REFERENCES categories (category_id),
        month       DATE    NOT NULL,
        interest    INTEGER NOT NULL CHECK (interest BETWEEN 0 AND 100),
        PRIMARY KEY (category_id, month)
    );

    CREATE TABLE related_searches (
        category_id     INTEGER NOT NULL REFERENCES categories (category_id),
        query           VARCHAR NOT NULL,
        search_interest INTEGER NOT NULL CHECK (search_interest BETWEEN 0 AND 100),
        increase_pct    INTEGER NOT NULL,
        PRIMARY KEY (category_id, query)
    );

    CREATE TABLE sales_growth (
        category_id INTEGER NOT NULL REFERENCES categories (category_id),
        period      VARCHAR NOT NULL,
        growth_pct  INTEGER NOT NULL,
        PRIMARY KEY (category_id, period)
    );

    CREATE TABLE pinterest_trends (
        category_id        INTEGER NOT NULL REFERENCES categories (category_id),
        trend              VARCHAR NOT NULL,
        rank               INTEGER NOT NULL,
        normalized_volume  INTEGER CHECK (normalized_volume BETWEEN 0 AND 100),
        weekly_change_pct  INTEGER NOT NULL,
        monthly_change_pct INTEGER NOT NULL,
        yearly_change_pct  INTEGER NOT NULL,
        PRIMARY KEY (category_id, trend)
    );

    CREATE TABLE pinterest_weekly (
        category_id INTEGER NOT NULL,
        trend       VARCHAR NOT NULL,
        week        DATE    NOT NULL,
        volume      INTEGER NOT NULL CHECK (volume BETWEEN 0 AND 100),
        PRIMARY KEY (category_id, trend, week),
        FOREIGN KEY (category_id, trend) REFERENCES pinterest_trends (category_id, trend)
    );

    CREATE TABLE products (
        product_id  INTEGER PRIMARY KEY,
        name        VARCHAR NOT NULL UNIQUE,
        category_id INTEGER NOT NULL REFERENCES categories (category_id)
    );

    CREATE TABLE product_interest (
        product_id INTEGER NOT NULL REFERENCES products (product_id),
        month      DATE    NOT NULL,
        interest   INTEGER NOT NULL CHECK (interest BETWEEN 0 AND 100),
        PRIMARY KEY (product_id, month)
    );

    CREATE TABLE product_queries (
        product_id      INTEGER NOT NULL REFERENCES products (product_id),
        rank            INTEGER NOT NULL,
        query           VARCHAR NOT NULL,
        search_interest INTEGER NOT NULL CHECK (search_interest BETWEEN 0 AND 100),
        increase_pct    INTEGER,
        breakout        BOOLEAN NOT NULL,
        PRIMARY KEY (product_id, rank)
    );

    CREATE TABLE product_topics (
        product_id      INTEGER NOT NULL REFERENCES products (product_id),
        rank            INTEGER NOT NULL,
        topic           VARCHAR NOT NULL,
        search_interest INTEGER NOT NULL CHECK (search_interest BETWEEN 0 AND 100),
        increase_pct    INTEGER,
        breakout        BOOLEAN NOT NULL,
        PRIMARY KEY (product_id, rank)
    );
    """
    TABLES = [
        "categories",
        "monthly_interest",
        "related_searches",
        "sales_growth",
        "pinterest_trends",
        "pinterest_weekly",
        "products",
        "product_interest",
        "product_queries",
        "product_topics",
    ]
    return SCHEMA, TABLES


@app.cell
def _(mo):
    mo.md(r"""
    ## 2. Loading the Data

    The cell deletes the old database, creates the tables, and copies each CSV
    file into its table. If a row breaks a rule above, DuckDB refuses it and
    the cell stops with an error.
    """)
    return


@app.cell
def _(SCHEMA, TABLES, data_dir, database, duckdb):
    database.unlink(missing_ok=True)
    with duckdb.connect(database) as _con:
        _con.execute(SCHEMA)
        for _table in TABLES:
            _path = str(data_dir / f"{_table}.csv")
            _con.execute(f"INSERT INTO {_table} SELECT * FROM read_csv(?, header = true)", [_path])
    built = True
    return (built,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 3. Row Counts

    *Check yourself: 4 categories, 240 monthly rows (60 months × 4 categories),
    200 related searches (50 × 4), 4 sales growth rows, 111 Pinterest trends
    (5 fragrance, 50 makeup, 14 hair care, 42 skin care) and 5,883 weekly
    Pinterest rows (111 trends × 53 weeks).*
    """)
    return


@app.cell
def _(TABLES, ask, built):
    built
    _parts = []
    for _table in TABLES:
        _parts.append(f"SELECT '{_table}' AS table_name, COUNT(*) AS n_rows FROM {_table}")
    row_counts = ask(" UNION ALL ".join(_parts))
    row_counts
    return (row_counts,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 4. The Joins Keep Every Row

    Each row of `monthly_interest`, `related_searches` and `sales_growth` points at exactly one
    category, so joining them to `categories` should neither drop nor repeat a
    row. The counts before and after each join should match.
    """)
    return


@app.cell
def _(ask, built):
    built
    join_check = ask("""
        SELECT
            (SELECT COUNT(*) FROM monthly_interest) AS monthly_before,
            (SELECT COUNT(*)
             FROM monthly_interest AS m
             JOIN categories AS c ON c.category_id = m.category_id) AS monthly_after,
            (SELECT COUNT(*) FROM related_searches) AS related_before,
            (SELECT COUNT(*)
             FROM related_searches AS r
             JOIN categories AS c ON c.category_id = r.category_id) AS related_after,
            (SELECT COUNT(*) FROM sales_growth) AS sales_before,
            (SELECT COUNT(*)
             FROM sales_growth AS s
             JOIN categories AS c ON c.category_id = s.category_id) AS sales_after,
            (SELECT COUNT(*) FROM pinterest_weekly) AS pinterest_weekly_before,
            (SELECT COUNT(*)
             FROM pinterest_weekly AS w
             JOIN pinterest_trends AS t ON t.category_id = w.category_id AND t.trend = w.trend
             JOIN categories AS c ON c.category_id = t.category_id) AS pinterest_weekly_after
    """)
    join_check
    return (join_check,)


@app.cell
def _(mo):
    mo.md(r"""
    ## 5. A First Look

    The fastest-rising related searches in one category, the kind of answer the
    product will show. The category name goes in as a parameter with `?`.
    """)
    return


@app.cell
def _(ask, built):
    built
    ask("""
        SELECT c.name AS category, r.query, r.search_interest, r.increase_pct
        FROM related_searches AS r
        JOIN categories AS c ON c.category_id = r.category_id
        WHERE c.name = ?
        ORDER BY r.increase_pct DESC
        LIMIT 5
    """, params=["fragrance"])
    return


if __name__ == "__main__":
    app.run()
