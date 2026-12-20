/**
 * Continual photo slideshows.
 *
 * Data contract
 * -------------
 * Include this script (and assets/styles.css) on any page. Mark a mount with
 * `data-slideshow` and put a JSON array of image URLs in `data-photos`:
 *
 *   <div
 *     data-slideshow
 *     data-photos='["../assets/trips/glacier/01.jpg","../assets/trips/glacier/02.jpg"]'
 *   ></div>
 *   <script src="../assets/slideshow.js"></script>
 *
 * Optional: `data-interval` is the auto-advance delay in milliseconds (default 4000).
 * Optional: `data-alt` is the alt text applied to every photo in that slideshow.
 *
 * Behavior
 * --------
 * - Auto-advances every 4 seconds and loops continually.
 * - If `prefers-reduced-motion: reduce`, shows the first photo and manual
 *   previous/next controls instead of auto-advancing.
 * - Works on question pages and the later reveal page; each `[data-slideshow]`
 *   on a page is initialized independently.
 */
(function () {
  var DEFAULT_INTERVAL_MS = 4000;
  var reduceMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

  function parsePhotos(raw) {
    if (!raw) return [];
    try {
      var parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return [];
      return parsed.filter(function (url) {
        return typeof url === "string" && url.trim() !== "";
      });
    } catch (err) {
      return [];
    }
  }

  function parseInterval(raw) {
    var value = Number(raw);
    if (!isFinite(value) || value <= 0) return DEFAULT_INTERVAL_MS;
    return value;
  }

  function createButton(label, className) {
    var button = document.createElement("button");
    button.type = "button";
    button.className = "slideshow-btn " + className;
    button.setAttribute("aria-label", label);
    button.textContent = label === "Previous photo" ? "‹" : "›";
    return button;
  }

  function mountSlideshow(root) {
    if (root.getAttribute("data-slideshow-ready") === "true") return;

    var photos = parsePhotos(root.getAttribute("data-photos"));
    if (photos.length === 0) return;

    var intervalMs = parseInterval(root.getAttribute("data-interval"));
    var altText = root.getAttribute("data-alt") || "Trip photo";
    var index = 0;
    var timerId = null;
    var slides = [];

    root.classList.add("slideshow");
    root.setAttribute("role", "region");
    root.setAttribute("aria-roledescription", "slideshow");
    if (!root.getAttribute("aria-label")) {
      root.setAttribute("aria-label", "Photo slideshow");
    }
    root.innerHTML = "";

    var stage = document.createElement("div");
    stage.className = "slideshow-stage";

    photos.forEach(function (url, i) {
      var img = document.createElement("img");
      img.className = "slideshow-slide" + (i === 0 ? " is-active" : "");
      img.src = url;
      img.alt = altText;
      img.decoding = "async";
      if (i === 0) img.loading = "eager";
      else img.loading = "lazy";
      stage.appendChild(img);
      slides.push(img);
    });

    var status = document.createElement("p");
    status.className = "slideshow-status";
    status.setAttribute("aria-live", "polite");

    var controls = document.createElement("div");
    controls.className = "slideshow-controls";
    var prevBtn = createButton("Previous photo", "slideshow-prev");
    var nextBtn = createButton("Next photo", "slideshow-next");
    controls.appendChild(prevBtn);
    controls.appendChild(nextBtn);

    root.appendChild(stage);
    root.appendChild(status);
    root.appendChild(controls);

    function updateStatus() {
      status.textContent = "Photo " + (index + 1) + " of " + photos.length;
    }

    function show(nextIndex) {
      index = (nextIndex + photos.length) % photos.length;
      slides.forEach(function (slide, i) {
        slide.classList.toggle("is-active", i === index);
      });
      root.setAttribute("data-slideshow-index", String(index));
      updateStatus();
    }

    function stop() {
      if (timerId !== null) {
        window.clearInterval(timerId);
        timerId = null;
      }
    }

    function start() {
      stop();
      if (reduceMotionQuery.matches || photos.length < 2) return;
      timerId = window.setInterval(function () {
        show(index + 1);
      }, intervalMs);
    }

    function applyMotionPreference() {
      var reduce = reduceMotionQuery.matches;
      root.classList.toggle("slideshow-reduced-motion", reduce);
      controls.hidden = !reduce;
      if (reduce) {
        stop();
        show(0);
      } else {
        start();
      }
    }

    prevBtn.addEventListener("click", function () {
      show(index - 1);
    });
    nextBtn.addEventListener("click", function () {
      show(index + 1);
    });

    if (typeof reduceMotionQuery.addEventListener === "function") {
      reduceMotionQuery.addEventListener("change", applyMotionPreference);
    } else if (typeof reduceMotionQuery.addListener === "function") {
      reduceMotionQuery.addListener(applyMotionPreference);
    }

    root.setAttribute("data-slideshow-ready", "true");
    show(0);
    applyMotionPreference();
  }

  function initAll() {
    var mounts = document.querySelectorAll("[data-slideshow]");
    for (var i = 0; i < mounts.length; i += 1) {
      mountSlideshow(mounts[i]);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAll);
  } else {
    initAll();
  }
})();
