"""Every page footer links /pricing/ and /download/ once; the script edits nothing outside the footer."""
import footer_buy_links as links


def test_every_footer_has_one_of_each_link():
    seen = 0
    for path in links.pages():
        for footer in links.FOOTER.findall(path.read_text(encoding="utf-8")):
            seen += 1
            for name, label in links.LINKS:
                assert len(links.target(name).findall(footer)) == 1, f"{path}: {name}"
                assert footer.count(f">{label}</a>") == 1, f"{path}: {label}"
    assert seen > 200


def test_adding_is_idempotent_and_stays_inside_the_footer():
    body = '<section id="pricing"><a href="#buy">Buy</a></section>\n'
    page = body + '<footer><div class="wrap"><span><a href="/a">A</a> · <a href="/b">B</a></span></div></footer>'
    once = links.FOOTER.sub(lambda m: links.add(m[0]), page)
    assert once.startswith(body)
    added = " · ".join(links.link(name, label) for name, label in links.LINKS)
    assert once.count(added + ' · <a href="/a">') == 1
    assert links.FOOTER.sub(lambda m: links.add(m[0]), once) == once
