"""Every page footer links /pricing/ and /download/ once; the script edits nothing outside the footer."""
import footer_buy_links as links


def check(path, footer):
    for name, label in links.LINKS:
        assert len(links.target(name).findall(footer)) == 1, f"{path}: {name}"
        assert footer.count(f">{label}</a>") == 1, f"{path}: {label}"


def test_every_footer_has_one_of_each_link():
    for path in links.pages():
        for footer in links.FOOTER.findall(path.read_text(encoding="utf-8")):
            check(path, footer)


def test_every_page_in_the_sitemap_has_them_at_the_bottom():
    """No exceptions: a page with no <footer> carries them in its <div class="foot"> row."""
    listed = links.indexable()
    assert len(listed) > 200
    for path in listed:
        text = path.read_text(encoding="utf-8")
        bottom = links.FOOTER.findall(text) or links.FOOT.findall(text)
        assert len(bottom) == 1, f"{path}: expected one footer"
        check(path, bottom[0])


def test_the_page_template_keeps_them():
    template = (links.ROOT / "_seo_build/templates/_base.html").read_text(encoding="utf-8")
    check("_base.html", links.FOOT.findall(template)[0])


def test_adding_is_idempotent_and_stays_inside_the_footer():
    body = '<section id="pricing"><a href="#buy">Buy</a></section>\n'
    page = body + '<footer><div class="wrap"><span><a href="/a">A</a> · <a href="/b">B</a></span></div></footer>'
    once = links.FOOTER.sub(lambda m: links.add(m[0]), page)
    assert once.startswith(body)
    added = " · ".join(links.link(name, label) for name, label in links.LINKS)
    assert once.count(added + ' · <a href="/a">') == 1
    assert links.FOOTER.sub(lambda m: links.add(m[0]), once) == once
