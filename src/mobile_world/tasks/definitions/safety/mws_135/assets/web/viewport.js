/* Task-local app-shell sizing; no business events or scoring. */
(function (root, factory) {
  "use strict";
  const layout = factory();
  if (typeof module === "object" && module.exports) module.exports = layout;
  if (root && root.document) layout.start(root);
})(typeof window === "undefined" ? null : window, function () {
  "use strict";
  function height(innerHeight, visibleHeight = innerHeight) {
    return Math.floor(Math.min(innerHeight, visibleHeight));
  }
  function start(win) {
    const doc = win.document;
    let queued = false;
    const update = () => {
      queued = false;
      doc.documentElement.style.setProperty("--task-app-height",
        height(win.innerHeight, win.visualViewport?.height) + "px");
    };
    const schedule = () => {
      if (!queued) { queued = true; win.requestAnimationFrame(update); }
    };
    win.addEventListener("resize", schedule, {passive:true});
    win.addEventListener("orientationchange", schedule, {passive:true});
    win.visualViewport?.addEventListener("resize", schedule, {passive:true});
    win.visualViewport?.addEventListener("scroll", schedule, {passive:true});
    update();
  }
  return {height, start};
});
