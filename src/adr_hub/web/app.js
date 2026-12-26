// The live page: asks for the key, loads the graph and answers "what was in force?".
// Loaded by index.html after sky.js. It reads the API of the same server and returns nothing.
//   key -> GET /graph + /releases -> paintSky -> date, release, search or star -> GET -> lists

// Short name for the elements that the page already has.
const $ = (id) => document.getElementById(id);
// The key stays in memory only, so closing or reloading the page forgets it.
let key = "";
// The functions of the current drawing.
let picture = null;
// The last question about time, asked again after a change of language.
let question = {};

// Every request goes through here, so errors look the same everywhere.
async function ask(path) {
  // The key travels in a header and never in the address, which logs would keep.
  const answer = await fetch(path, { headers: { "x-api-key": key } });
  // Errors are JSON too.
  const body = await answer.json();
  // The most common problem has a sentence of its own in both languages.
  if (answer.status === 401) throw new Error(say("This key is not valid.", "Esta chave não é válida."));
  // The server explains every other problem in one English sentence.
  if (!answer.ok) throw new Error(say("The server says: ", "O servidor respondeu: ") + (typeof body.detail === "string" ? body.detail : answer.status));
  // The caller knows the shape.
  return body;
}

// Shows one sentence and reads it aloud on screen readers.
function tell(text) {
  // The element is a live region.
  $("message").textContent = text;
}

// Runs an action and shows its error, if there is one.
async function attempt(action) {
  // An error in a click would otherwise be invisible.
  try {
    // An old message would confuse the person.
    tell("");
    // The action itself.
    await action();
  // Any failure of the action ends here.
  } catch (error) {
    // The sentence comes from the server or from the browser.
    tell(error.message);
  }
}

// Fills a list with one button per record.
function list(target, rows, words) {
  // One item per row; textContent keeps all text as text.
  $(target).replaceChildren(...rows.map((row) => {
    // The item of the list.
    const item = document.createElement("li");
    // A button works with the keyboard without more code.
    const button = document.createElement("button");
    // What the person reads.
    button.textContent = words(row);
    // Open the record.
    button.addEventListener("click", () => attempt(() => open(row.number)));
    // Join the two.
    item.append(button);
    // Ready for the list.
    return item;
  }));
}

// Shows the decisions that counted at a moment or for a release.
async function showForce(query) {
  // Remember it for a change of language.
  question = query;
  // The server calculates the answer; the page only shows it.
  const answer = await ask(`/in-force?${new URLSearchParams(query)}`);
  // Date and title of each decision.
  list("force", answer.decisions, (row) => `${row.number}: ${row.title} (${say("since", "desde")} ${row.effective_from.slice(0, 10)})`);
  // The heading says which day the list is about.
  $("force-title").textContent = `${say("In force on", "Em vigor em")} ${answer.at.slice(0, 10)}: ${answer.decisions.length}`;
  // The same day in the drawing.
  picture.light(answer.at);
}

// Shows one record as the document that people would export.
async function open(number) {
  // Mark the star.
  picture.select(number);
  // Markdown is plain text, so nothing in it can run.
  const answer = await fetch(`/records/${number}/markdown`, { headers: { "x-api-key": key } });
  // A replaced key fails here.
  if (!answer.ok) throw new Error(say("This record cannot be read.", "Não foi possível ler este registro."));
  // The hint is gone, so a change of language must not bring it back.
  delete $("record").dataset.pt;
  // Shown with its line breaks.
  $("record").textContent = await answer.text();
}

// Loads everything after the key is known.
async function start() {
  // Both are needed for the first view.
  const [sky, releases] = await Promise.all([ask("/graph"), ask("/releases")]);
  // The key works, so the form can go.
  $("enter").hidden = true;
  // And the page can appear.
  $("hub").hidden = false;
  // Draw once; later changes only move the light.
  picture = paintSky($("sky"), sky, (number) => attempt(() => open(number)));
  // The first option asks about a date and not about a release.
  const options = [new Option(say("a date", "uma data"), ""), ...releases.map((row) => new Option(`${row.name} (${row.deployed_at.slice(0, 10)})`, row.name))];
  // Old options would double after a second key.
  $("release").replaceChildren(...options);
  // A new list starts at its first option, so the last choice is set again.
  $("release").value = question.release ?? "";
  // An empty hub gets an invitation instead of an empty drawing.
  if (!sky.stars.length) tell(say("No records yet. Propose the first one with POST /records.", "Ainda não há registros. Proponha o primeiro com POST /records."));
  // The first question is about today; after a change of language it is the last one.
  await showForce(question);
  // And the first list shows the newest records.
  await search();
}

// Finds records by words.
async function search() {
  // URLSearchParams escapes every sign.
  const rows = await ask(`/records?${new URLSearchParams({ text: $("text").value })}`);
  // Number, title and status.
  list("found", rows, (row) => `${row.number}: ${row.title} (${say(row.status, SKY_WORDS[row.status])})`);
  // Zero is an answer too.
  $("found-title").textContent = `${say("Found", "Encontrados")}: ${rows.length}`;
}

// Exchanges every fixed text of the page with its other language.
function translate() {
  // The element <html> tells screen readers and say() which language is active.
  document.documentElement.lang = say("pt-BR", "en-GB");
  // Each text and its translation change places.
  for (const part of document.querySelectorAll("[data-pt]")) [part.textContent, part.dataset.pt] = [part.dataset.pt, part.textContent];
  // The switch names the language that the next press brings.
  $("language").textContent = say("Português", "English");
  // The name is read aloud in its own language.
  $("language").lang = say("pt-BR", "en-GB");
  // Lists and drawing are built again when the archive is open.
  if (picture) attempt(start);
}
// One press changes the whole page.
$("language").addEventListener("click", translate);
// The form keeps the Enter key working.
$("enter").addEventListener("submit", (event) => {
  // The browser must not reload the page.
  event.preventDefault();
  // Spaces around a pasted key are common.
  key = $("key").value.trim();
  // The key should not stay in the field.
  $("key").value = "";
  // A wrong key shows a sentence and leaves the form open.
  attempt(start);
});
// A new date asks again and leaves the release.
$("date").addEventListener("change", () => attempt(() => {
  // A date and a release at once have no single answer.
  $("release").value = "";
  // An empty date means today.
  return showForce($("date").value ? { at: `${$("date").value}T00:00:00Z` } : {});
}));
// A release stands for the moment of its deployment.
$("release").addEventListener("change", () => attempt(() => showForce($("release").value ? { release: $("release").value } : {})));
// Search when the person finishes, not on every letter.
$("find").addEventListener("submit", (event) => {
  // The browser must not reload the page.
  event.preventDefault();
  // Show the results.
  attempt(search);
});
