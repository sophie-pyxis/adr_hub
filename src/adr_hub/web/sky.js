// Paint the decision sky: one star per record, one line per link, and a light for what is in force.
// Used by app.js in the live page and by docs/site/simulator.js in the static page.
// paintSky() returns { light, select }, two functions that change the picture without drawing it again.
//   { stars, links } from Python -> lines -> stars -> light(moment) when the date changes

// The width of the drawing; the height follows the number of lanes.
const SKY_WIDTH = 960;
// Room at both sides, so that the first and the last name are not cut.
const SKY_SIDE = 80;
// Height of one lane, with room for the name under the star.
const SKY_LANE = 84;
// One colour per status, the same as in the figures of the documentation.
const SKY_COLOURS = { proposed: "#fb923c", accepted: "#6ee7b7", rejected: "#f87171", superseded: "#a1a1aa" };
// The words of the database in Portuguese; the database itself keeps the English ones.
const SKY_WORDS = {
  // The four states of a record.
  ...{ proposed: "proposto", accepted: "aceito", rejected: "rejeitado", superseded: "substituído" },
  // The three relations between records.
  ...{ supersedes: "substitui", supports: "sustenta", "relates to": "se relaciona com" },
};
// One shape per kind, because colour alone does not reach everybody.
const SKY_SHAPES = {
  // A star with four points for a decision.
  adr: "M0-13L3.500-3.500L13 0L3.500 3.500L0 13L-3.500 3.500L-13 0L-3.500-3.500Z",
  // A circle for a question.
  rfc: "M0-9A9 9 0 1 1-.01-9Z",
  // A diamond for evidence.
  evidence: "M0-10L10 0L0 10L-10 0Z",
};

// Both languages stand side by side, so a change of one sentence shows the other one too.
function say(english, portuguese) {
  // The page itself says which language it speaks.
  return document.documentElement.lang === "pt-BR" ? portuguese : english;
}

// The database compares moments as text, and this function does the same.
function inForce(star, moment) {
  // Only decisions count, and only after somebody approved them.
  if (star.kind !== "adr" || !star.effective_from) return false;
  // The start is included and the end is not, so two versions never overlap.
  return star.effective_from <= moment && (!star.effective_until || moment < star.effective_until);
}

// Turns a day of the calendar into the text form of the database.
function momentOf(date) {
  // Midnight in UTC, with the same six digits that Python writes.
  return `${date}T00:00:00.000000+00:00`;
}

// Creates one SVG element; setAttribute never runs text as code.
function svgPart(name, attributes, parent) {
  // SVG elements need their own namespace.
  const part = document.createElementNS("http://www.w3.org/2000/svg", name);
  // Each pair is one attribute.
  for (const [key, value] of Object.entries(attributes)) part.setAttribute(key, value);
  // Add it to the drawing.
  parent.append(part);
  // The caller may add text or children.
  return part;
}

// Draws everything once; `choose` is called with the number of a selected star.
function paintSky(svg, sky, choose) {
  // Position in time, from the fraction that Python calculated.
  const across = (x) => SKY_SIDE + x * (SKY_WIDTH - 2 * SKY_SIDE);
  // Position of a lane; the first one leaves room for the date.
  const down = (lane) => 62 + lane * SKY_LANE;
  // Start again when the data changed.
  svg.replaceChildren();
  // The height follows the data, so ten times more chains still fit.
  svg.setAttribute("viewBox", `0 0 ${SKY_WIDTH} ${down(sky.lanes) - 20}`);
  // A thin vertical line shows the date of the question.
  const cursor = svgPart("line", { y1: 30, y2: down(sky.lanes) - 24, stroke: "#facc15", "stroke-dasharray": "3 5" }, svg);
  // The date in words, on top of the line.
  const label = svgPart("text", { y: 20, fill: "#facc15", "font-size": 15, "text-anchor": "middle" }, svg);
  // Find a star by its number when a line is drawn.
  const places = new Map(sky.stars.map((star) => [star.number, star]));
  // Lines first, so that the stars cover their ends.
  for (const link of sky.links) {
    // The two ends of the line.
    const [from, to] = [places.get(link.source), places.get(link.target)];
    // A replacement is a strong line; the other relations are dotted.
    const strong = link.relation === "supersedes";
    // Coordinates of both ends.
    const [x1, y1, x2, y2] = [across(from.x), down(from.lane), across(to.x), down(to.lane)];
    // The line, with the colour of its meaning.
    const line = svgPart("line", { x1, y1, x2, y2, stroke: strong ? "#facc15" : "#8fd3ff" }, svg);
    // Weight says how much the line matters for the rules.
    line.setAttribute("stroke-width", strong ? 2.4 : 1.4);
    // Dots mean "useful to read, without effect".
    if (!strong) line.setAttribute("stroke-dasharray", "2 6");
    // A pointer that rests on the line shows the sentence.
    svgPart("title", {}, line).textContent = `${link.source} ${say(link.relation, SKY_WORDS[link.relation])} ${link.target}`;
  }
  // Keep each star with its group, for light() and select().
  const groups = sky.stars.map((star) => {
    // A group can take the focus, so the mouse is not needed.
    const group = svgPart("g", { tabindex: 0, role: "button", transform: `translate(${across(star.x)} ${down(star.lane)})` }, svg);
    // The halo is visible only while the decision is in force.
    svgPart("circle", { class: "halo", r: 22, fill: SKY_COLOURS.accepted, "fill-opacity": 0.22 }, group);
    // The shape says the kind and the colour says the status.
    svgPart("path", { d: SKY_SHAPES[star.kind], fill: SKY_COLOURS[star.status] }, group);
    // The name under the star.
    const name = svgPart("text", { y: 36, fill: "#f2f4f3", "font-size": 14, "text-anchor": "middle" }, group);
    // A dark border around the letters keeps them readable over a line.
    for (const [key, value] of [["stroke", "#0b0d0e"], ["stroke-width", 5], ["paint-order", "stroke"]]) name.setAttribute(key, value);
    // textContent never runs text as code.
    name.textContent = star.number;
    // A click selects the star.
    group.addEventListener("click", () => choose(star.number));
    // Enter and the space bar do what a click does.
    group.addEventListener("keydown", (event) => {
      // Other keys keep their normal use.
      if (event.key !== "Enter" && event.key !== " ") return;
      // The space bar must not scroll the page.
      event.preventDefault();
      // The same as a click.
      choose(star.number);
    });
    // Both are needed later.
    return { star, group };
  });
  // Milliseconds of both ends of the time axis.
  const [start, end] = [Date.parse(sky.start), Date.parse(sky.end)];
  // The two functions that change the picture.
  return {
    // Lights the stars that count at a moment.
    light(moment) {
      // The place of the date, kept inside the drawing.
      const x = across(Math.min(1, Math.max(0, (Date.parse(moment) - start) / Math.max(end - start, 1))));
      // Move the line.
      for (const end of ["x1", "x2"]) cursor.setAttribute(end, x);
      // Move the date with it.
      label.setAttribute("x", x);
      // Ten letters are the day.
      label.textContent = moment.slice(0, 10);
      // Ask the same question for every star.
      for (const { star, group } of groups) {
        // The answer decides light and words.
        const on = inForce(star, moment);
        // Only the shape becomes dim, because the name must stay readable.
        group.querySelector("path").setAttribute("opacity", on ? 1 : 0.6);
        // The halo disappears completely.
        group.querySelector(".halo").setAttribute("visibility", on ? "visible" : "hidden");
        // A screen reader hears the same facts.
        group.setAttribute("aria-label", `${star.number}, ${star.title}, ${say(star.status, SKY_WORDS[star.status])}${on ? say(", in force", ", em vigor") : ""}`);
      }
    },
    // Marks the selected star for eyes and for screen readers.
    select(number) {
      // One star is pressed and the others are not.
      for (const { star, group } of groups) group.setAttribute("aria-pressed", String(star.number === number));
    },
  };
}
