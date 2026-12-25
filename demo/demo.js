/* WebGL demo bootstrap. Kept out of the page so the site CSP can stay
   script-src 'self' with no inline execution. */

(function () {
  "use strict";

  var canvas = document.getElementById("unity-canvas");
  var loading = document.getElementById("demo-loading");
  var progress = document.getElementById("demo-progress");
  var status = document.getElementById("demo-status");
  var fsBtn = document.getElementById("btn-fullscreen");
  var sceneBtns = Array.prototype.slice.call(document.querySelectorAll("#demo-scenes [data-scene]"));

  function fail(message) {
    // Post-startup faults arrive after the overlay was hidden; bring it back
    // so the message is actually visible over the frozen canvas.
    loading.style.display = "flex";
    fsBtn.disabled = true;
    if (progress.parentElement) progress.parentElement.style.display = "none";
    status.className = "demo-error";
    // The loader can reject with an Error object rather than a string;
    // concatenating that directly would print "[object Object]".
    var text = message && message.message ? message.message : String(message);
    status.textContent = "The demo could not start: " + text +
      ". Try desktop Chrome, Edge or Firefox with WebGL 2 enabled.";
  }

  // The loader script is a separate request; if it failed (offline, blocked),
  // createUnityInstance never exists and the page would otherwise hang on
  // "Loading…" forever.
  if (typeof createUnityInstance !== "function") {
    fail("the engine loader did not load");
    return;
  }

  createUnityInstance(canvas, {
    arguments: [],
    dataUrl: "./Build/WebGLDemo.data.unityweb",
    frameworkUrl: "./Build/WebGLDemo.framework.js.unityweb",
    codeUrl: "./Build/WebGLDemo.wasm.unityweb",
    streamingAssetsUrl: "StreamingAssets",
    companyName: "DanMaxPublishing",
    productName: "Photo Mode Pro Demo",
    // Tracks the version the deployed Build/ binaries were built from,
    // not the docs version — update only alongside a rebuilt player.
    productVersion: "1.0.0",
    // The first touch on a touch laptop is no "user gesture" yet, so the browser
    // refuses the cursor lock once. The demo plays on without it; without this
    // handler the loader shows an alert box about it.
    errorHandler: function (message) {
      return /pointer lock/i.test(String(message));
    },
    // Post-startup loader faults (WebGL context lost, memory growth failure)
    // are reported through this banner; without it they go only to the
    // console and the canvas just freezes with no on-page message.
    showBanner: function (message, type) {
      if (type === "error") {
        fail(message);
      }
    }
  }, function (p) {
    progress.style.width = (p * 100) + "%";
    if (p >= 0.9) {
      status.textContent = "Warming up the engine…";
    }
  }).then(function (instance) {
    loading.style.display = "none";
    fsBtn.disabled = false;
    fsBtn.addEventListener("click", function () {
      instance.SetFullscreen(1);
    });
    // One player holds the three demo scenes; ?scene=interior or ?scene=2d opens one directly.
    var wanted = new URLSearchParams(window.location.search).get("scene");
    sceneBtns.forEach(function (btn) {
      btn.disabled = false;
      if (wanted && sceneBtns.some(function (b) { return b.dataset.scene === wanted; })) {
        btn.setAttribute("aria-pressed", String(btn.dataset.scene === wanted));
      }
      btn.addEventListener("click", function () {
        instance.SendMessage("WebDemoSceneSwitch", "Show", btn.dataset.scene);
        sceneBtns.forEach(function (b) { b.setAttribute("aria-pressed", String(b === btn)); });
        canvas.focus();
      });
    });
  }).catch(function (message) {
    fail(message);
  });
})();
