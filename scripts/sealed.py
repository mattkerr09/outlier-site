"""The one way to press a Buy button in a Python test (M-125): a browser with no route to the internet.

    from sealed import launch_sealed
    browser = launch_sealed(playwright.webkit, local=[f"127.0.0.1:{port}"])     # your own test server, if you have one

The same seal as sealed.cjs; read the notes there. It is proved before you get the browser.
"""
import re

DEAD = "http://127.0.0.1:9"
CANARIES = ("https://example.com/", "http://example.com/")


def _reached(browser, url):
    context = browser.new_context(service_workers="block")
    try:
        context.new_page().goto(url, timeout=8000, wait_until="commit")
        return True
    except Exception as e:
        if "Timeout" in str(e):     # a slow answer is no proof of a seal; only a refused connection is
            raise RuntimeError(f"sealed: no answer about {url}, so nothing is proved") from None
        return False
    finally:
        context.close()


def sealed_proxy(name, local=()):
    if not local:
        return {"server": DEAD}
    return {"server": DEAD, "bypass": ",".join(["<-loopback>", *local]) if name == "chromium" else "127.0.0.1"}     # why: sealed.cjs


def launch_sealed(kind, local=(), outside=CANARIES, **options):
    if "proxy" in options:
        raise ValueError("sealed: the proxy is the seal, leave it out")
    if any(re.search("proxy|host-resolver", a, re.I) for a in options.get("args") or ()):
        raise ValueError("sealed: these arguments would change the route")
    for place in local:
        if not re.fullmatch(r"127\.0\.0\.1:\d+", place):
            raise ValueError(f'sealed: only a test server on this computer may be reached, as 127.0.0.1:<port>, not "{place}"')
    browser = kind.launch(**{"headless": True, **options}, proxy=sealed_proxy(kind.name, local))
    try:
        for url in outside:
            if _reached(browser, url):
                raise RuntimeError(f"sealed: {url} could be reached. Nothing was pressed.")
    except BaseException:
        browser.close()
        raise
    make = browser.new_context

    def new_context(**o):
        if o.get("proxy"):
            raise ValueError("sealed: a context may not have its own proxy")
        return make(**o)

    browser.new_context = new_context
    print(f"sealed: {kind.name}, no route to the internet", flush=True)
    return browser
