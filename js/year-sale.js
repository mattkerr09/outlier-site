/* The New Year sale bar at the top of the home page. The page itself holds no price for it:
   before the sale ends this script writes the line; a page opened after the end has no bar at all.
   It runs right after its empty box, before the first paint, so nothing below it moves. */
(function () {
  // offer-price.js calls outlierSale each time it has written the sale lines. tap-safety.js has its own part there: that runs first.
  var drawn = document.outlierSale;
  document.outlierSale = function (on) {
    if (drawn) drawn(on);
    var line = document.querySelector(".hero .offer.once");
    if (on && line) line.textContent = line.textContent.replace(/(\$[\d.]+) until/, "$1 once until");
    if (bar && !on && !bar.hidden) show();
  };
  var bar = document.getElementById("year-sale");
  if (!bar) return;
  var sale = { ends: Date.UTC(2027, 1, 1, 4, 59, 59) }, timer; // January 31, midnight Eastern
  function add(parent, tag, text) {
    var el = document.createElement(tag);
    el.textContent = text;
    parent.appendChild(el);
    parent.appendChild(document.createTextNode(" "));
    return el;
  }
  function show() {
    var now = Date.now();
    clearTimeout(timer);
    if (document.hold) {
      timer = setTimeout(show, 1000);
      return;
    }
    if (now < Date.UTC(2026, 11, 25, 5) || now >= sale.ends) {
      bar.hidden = true;
      return;
    }
    var days = Math.floor((sale.ends - now) / 86400000);
    var left = days > 1 ? days + " days left" : days === 1 ? "1 day left" : "Last day";
    if (!bar.firstChild) {
      var link = document.createElement("a");
      link.href = "#pricing";
      add(link, "b", "New Year sale:");
      add(link, "span", "Only $16.99 until January 31. Then $39.");
      add(link, "i", left);
      bar.appendChild(link);
    }
    var note = bar.querySelector("i");
    if (note.textContent !== left) note.textContent = left;
    bar.hidden = false;
    timer = setTimeout(show, Math.min(sale.ends - now, 3600000));
  }
  show();
  addEventListener("pageshow", show);
})();
