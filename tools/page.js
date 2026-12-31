// Shared behaviour of the page: motion switch, reading progress, menu and explained code.
// Called once by docs/index.html. It changes the page and returns nothing.
//   load -> read the motion setting -> watch scroll -> watch pointer and keys in the code

// A strict block keeps names out of the global space, where the simulator lives.
(() => {
  // The body carries the class that stops every animation.
  const body = document.body;
  // The switch in the menu.
  const motion = document.getElementById("motion");
  // Start still when the system asks for less motion.
  let still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  // One function writes the state, so button and class never disagree.
  const showMotion = () => {
    // The style sheets inside the figures react to this class.
    body.classList.toggle("still", still);
    // Screen readers announce the state of the switch.
    motion.setAttribute("aria-pressed", String(still));
    // The words say what the next press does.
    motion.textContent = still ? motion.dataset.start : motion.dataset.stop;
  };
  // A press flips the state.
  motion.addEventListener("click", () => {
    // Change the value first.
    still = !still;
    // Then show it.
    showMotion();
  });
  // Apply the starting state.
  showMotion();

  // The bar at the top of the page.
  const bar = document.querySelector(".progress");
  // Menu links, paired with their sections below.
  const links = [...document.querySelectorAll('nav a[href^="#"]')];
  // The row of links, which scrolls sideways when they do not fit.
  const menu = document.querySelector("nav");
  // The link to the other language.
  const language = document.getElementById("language");
  // Update both reading aids together.
  const showPlace = () => {
    // How far the page can scroll.
    const room = document.documentElement.scrollHeight - innerHeight;
    // A scale is cheaper to draw than a width.
    bar.style.transform = `scaleX(${room > 0 ? scrollY / room : 0})`;
    // The current section is the last one whose top has passed the menu.
    const current = links.filter((link) => document.querySelector(link.hash).getBoundingClientRect().top < 140).pop();
    // A change of language keeps the place in the text.
    language.hash = current?.hash ?? "";
    // Bring a new current link into view, without touching the scroll of the page.
    if (current && !current.hasAttribute("aria-current")) {
      // Distance between the left edges of the link and of the row.
      menu.scrollLeft += current.getBoundingClientRect().left - menu.getBoundingClientRect().left - 24;
    }
    // Mark one link and clear the others.
    for (const link of links) {
      // The attribute is read by screen readers and by the style sheet.
      if (link === current) link.setAttribute("aria-current", "true");
      // Without this the menu would light up more and more links.
      else link.removeAttribute("aria-current");
    }
  };
  // passive tells the browser that scrolling will not be blocked.
  addEventListener("scroll", showPlace, { passive: true });
  // Show the right place when the page opens on an anchor.
  showPlace();

  // The panel that shows why a line exists.
  const why = document.querySelector(".why");
  // One function for pointer, focus and touch.
  const explain = (event) => {
    // The event may come from a child of the line.
    const line = event.target.closest?.("li[data-why]");
    // textContent keeps the text as text, never as HTML.
    if (line) why.textContent = line.dataset.why;
  };
  // One set of listeners per list, not one per line, keeps long files fast.
  for (const list of document.querySelectorAll(".code")) {
    // The first line can be reached with the Tab key.
    list.firstElementChild?.setAttribute("tabindex", "0");
    // The mouse shows the reason.
    list.addEventListener("pointerover", explain);
    // The keyboard focus shows it too.
    list.addEventListener("focusin", explain);
    // A tap on a phone does the same.
    list.addEventListener("click", explain);
    // Arrow keys walk through the lines.
    list.addEventListener("keydown", (event) => {
      // Down goes to the next line, up to the one before.
      const step = { ArrowDown: "nextElementSibling", ArrowUp: "previousElementSibling" }[event.key];
      // The line to move to, if there is one.
      const next = step && event.target.closest("li")?.[step];
      // Other keys keep their normal use.
      if (!next) return;
      // The arrow must not scroll the page as well.
      event.preventDefault();
      // Moving the focus also shows the reason, through focusin.
      next.focus();
    });
  }
})();
