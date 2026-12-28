"""Buyers should see the Mac memory minimums and Windows limit without JavaScript."""
import csv
from pathlib import Path

import typed_url_pages
import windows_buy_line
from test_help_pages_1120 import Node, Page
from tier_count_gate import shipping_tier_count
from tier_figure_gate import load_floors

ROOT = Path(__file__).resolve().parents[1]


def check_pricing_memory(raw, root):
    floors = load_floors(root)
    shipping, _ = shipping_tier_count(root)
    paid = set(shipping) - {"nano", "lite"}
    with (root / "seo/_data/models.csv").open(encoding="utf-8") as source:
        expected = {row["display_name"].removeprefix("Outlier "): f'{floors[row["tier_id"]]:g} GB'
                    for row in csv.DictReader(source) if row["tier_id"] in paid}
    assert len(expected) == len(paid)
    minimum = min(floors[tier] for tier in paid)
    warning = f"Under {minimum:g} GB, try the free version first: the bigger Pro models won’t run."
    windows = "On Windows, only Nano and Lite run, even with Pro."

    page = Page(raw)
    boxes = [node for node in page.root.find("div") if "data-pbox" in node.attrs]
    assert [box.attrs["data-pbox"] for box in boxes] == ["answer", "end"]
    for box in boxes:
        children = [node for node in box.children if isinstance(node, Node)]
        buy, = [a for a in box.find("a") if "/buy/outlier?" in a.attrs.get("href", "")]
        assert not buy.hidden
        index = children.index(buy.parent)
        assert warning in children[index - 1].text()
        assert windows in children[index - 1].text()
        assert box.text().count(warning) == box.text().count(windows) == 1
        table = children[index + 1]
        assert table.tag == "table" and not table.hidden
        assert table.attrs["aria-label"] == "Minimum Mac memory for Outlier Pro models"
        header, *rows = table.find("tr")
        assert [th.text() for th in header.find("th")] == ["Pro model on Mac", "Minimum memory"]
        assert all(th.attrs["scope"] == "col" for th in header.find("th"))
        actual = {}
        for row in rows:
            model, = row.find("th")
            ram, = row.find("td")
            assert model.attrs["scope"] == "row"
            actual[model.text()] = ram.text()
        assert len(rows) == len(paid) and actual == expected


def test_memory_at_each_pricing_button():
    check_pricing_memory((ROOT / "pricing/index.html").read_text(encoding="utf-8"), ROOT)


def test_warning_follows_the_lowest_paid_minimum(tmp_path, monkeypatch):
    # Make a different model the smallest, without changing its download size or memory peak.
    path = tmp_path / "seo/_data/models.csv"
    path.parent.mkdir(parents=True)
    with (ROOT / "seo/_data/models.csv").open(encoding="utf-8") as source:
        rows = {row["tier_id"]: row for row in csv.DictReader(source)}
    rows["plus"]["min_ram_gb"] = str(int(rows["quick"]["min_ram_gb"]) - 1)
    with path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=rows["plus"].keys())
        writer.writeheader()
        writer.writerows(rows.values())
    monkeypatch.setattr(windows_buy_line, "MODELS", windows_buy_line.read_models(path))
    check_pricing_memory(typed_url_pages.build("pricing"), tmp_path)
