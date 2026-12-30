/* The film of the real app beside the headline. The picture is there first and stays if anything goes wrong, then in its sharp version.
   The film loads after the page, rests while nobody can see it, and never loads with less motion or data saver on. */
(function () {
  var scene = document.querySelector("#demos"), box = scene && scene.querySelector(".s-sc");
  var button = scene && scene.querySelector(".s-pause");
  if (!box || !button || !box.dataset.film) return;
  var calm = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)"), phone = window.matchMedia && matchMedia("(max-width: 599px)");
  if ((calm && calm.matches) || (navigator.connection && navigator.connection.saveData)) return;
  var film = null, paused = false, away = true, loaded = false;
  function show() {
    var rest = paused || away;
    scene.toggleAttribute("data-still", rest);
    if (!film) return;
    if (rest) film.pause();
    else {
      var v = film, go = v.play();
      // Only a browser that forbids it ends the film. One that stops it for a moment (the visitor looks at another tab) gets it going again below.
      if (go) go.catch(function (why) { if (film === v && why.name !== "AbortError" && v.paused && !paused && !away) drop(); });
    }
  }
  function drop() {
    if (film) film.remove();
    film = null; button.hidden = true; scene.removeAttribute("data-power");
    box.querySelectorAll("source[data-sharp]").forEach(function (light) { light.srcset = light.dataset.sharp; });
  }
  function start() {
    var name = box.dataset.film + (phone && phone.matches ? "-phone" : "");
    var v = film = document.createElement("video");
    v.muted = v.defaultMuted = v.loop = v.playsInline = true;
    v.setAttribute("playsinline", ""); v.setAttribute("aria-hidden", "true"); v.tabIndex = -1;
    v.disablePictureInPicture = v.disableRemotePlayback = true; v.preload = "auto";
    [["-av1.mp4", 'video/mp4; codecs="av01.0.12M.08"'], [".mp4", 'video/mp4; codecs="avc1.640032"']].forEach(function (kind) {
      var s = document.createElement("source");
      s.src = name + kind[0]; s.type = kind[1]; v.appendChild(s);
      if (kind[0] === ".mp4") s.addEventListener("error", function () { if (film === v) drop(); });
    });
    v.addEventListener("playing", function () { v.className = "on"; button.hidden = false; });
    v.addEventListener("timeupdate", function () {
      var t = v.currentTime;
      scene.dataset.power = t >= +box.dataset.off && t < +box.dataset.on ? "off" : "on";
    });
    box.querySelector(".s-view").appendChild(v);
    show();
  }
  function ready() { if (loaded && !away && !film && !button.hasAttribute("data-gone")) start(); else show(); }
  button.addEventListener("click", function () {
    paused = !paused;
    button.setAttribute("aria-pressed", String(paused));
    show();
  });
  if (phone && phone.addEventListener) phone.addEventListener("change", function () { if (film) { drop(); ready(); } });
  if (calm && calm.addEventListener) calm.addEventListener("change", function () { if (calm.matches) { button.setAttribute("data-gone", ""); drop(); } });
  document.addEventListener("visibilitychange", function () { if (film && !document.hidden) show(); });
  if ("IntersectionObserver" in window) new IntersectionObserver(function (seen) {
    away = !seen[seen.length - 1].isIntersecting;
    ready();
  }).observe(box);
  function later() { setTimeout(function () { loaded = true; ready(); }, 300); }
  if (document.readyState === "complete") later(); else addEventListener("load", later);
})();
