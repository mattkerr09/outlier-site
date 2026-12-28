/* The moving scene beside the headline: a pause button, and it rests while nobody can see it. */
(function () {
  var scene = document.querySelector("#demos");
  var button = scene && scene.querySelector(".s-pause");
  if (!button || (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches)) return;
  var paused = false, away = false;
  function show() { scene.toggleAttribute("data-still", paused || away); }
  button.hidden = false;
  button.addEventListener("click", function () {
    paused = !paused;
    button.setAttribute("aria-pressed", String(paused));
    show();
  });
  if ("IntersectionObserver" in window) new IntersectionObserver(function (seen) {
    away = !seen[seen.length - 1].isIntersecting;
    show();
  }).observe(scene);
})();
