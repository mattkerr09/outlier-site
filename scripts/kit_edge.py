"""The sale kit's table as this site uses it, for the tests that compare the two.

Since 30 December 2026 the kit gives a sale two ends: `codeEnds`, when Dodo stops taking the code (04:59:59Z), and `ends`, the full
hour (05:00:00Z), for apps whose sale price is the checkout's own price. The site has one end, the earlier one. In the second between
them the site already names the regular price while checkout still charges the lower sale price, so nobody pays more than the page says.
"""


def site_rows(rows):
    """Kit rows with the earlier end as the only end. A gap other than one second, or any other difference, stays a difference."""
    out = []
    for row in rows:
        row = dict(row)
        if "codeEnds" in row:
            code_ends = row.pop("codeEnds")
            if row["ends"] - code_ends != 1000:
                raise AssertionError(f"{row['name']}: the kit's two ends are {row['ends'] - code_ends} ms apart, not 1000")
            row["ends"] = code_ends
        out.append(row)
    return out
