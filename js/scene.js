/* The scene beside the headline: a Wi-Fi switch, and layers that lean a little toward the pointer. */
(function () {
  var scene = document.querySelector("#demos");
  if (!scene) return;
  var button = scene.querySelector(".wifi"), say = scene.querySelector(".wifi-say");
  button.addEventListener("click", function () {
    var on = scene.dataset.wifi !== "on";
    scene.dataset.wifi = on ? "on" : "off";
    button.setAttribute("aria-pressed", String(on));
    say.textContent = on ? "Wi-Fi on. Try turning it off." : "Wi-Fi off. Outlier still answers.";
  });
  if (!window.matchMedia || matchMedia("(prefers-reduced-motion: reduce), (hover: none)").matches) return;
  var hero = document.querySelector(".hero"), waiting = false, x = 0, y = 0;
  hero.addEventListener("pointermove", function (event) {
    var box = hero.getBoundingClientRect();
    x = (event.clientX - box.left) / box.width - .5;
    y = (event.clientY - box.top) / box.height - .5;
    if (waiting) return;
    waiting = true;
    requestAnimationFrame(function () {
      waiting = false;
      scene.style.setProperty("--lean-x", x.toFixed(3));
      scene.style.setProperty("--lean-y", y.toFixed(3));
    });
  });
})();
