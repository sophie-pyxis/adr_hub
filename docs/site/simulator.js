// The simulator of the static page: pick a day, replace a decision, search with and without the bug.
// tools/build_docs.py puts HUB (data from Python) and sky.js before this file. It writes into the page only.
//   day or release -> newest approved? in force? -> verdict; replace -> one more star, same old history

// The archive as data; a copy changes when the person replaces a rule.
const ARCHIVE = { stars: HUB.sky.stars, links: HUB.sky.links, start: HUB.sky.start, end: HUB.sky.end, lanes: HUB.sky.lanes };

// Finds the decision that was approved last, which is what a hurried person would open.
function newestApproved(stars, texts, moment) {
  // Keep the best candidate while walking through the records.
  let best = null;
  // Each record has its own history.
  for (const star of stars) {
    // Only decisions compete.
    if (star.kind !== "adr") continue;
    // The approval is one event: day, person, action.
    const approval = texts[star.number].events.find((event) => event[2] === "accepted");
    // Not approved yet on that day.
    if (!approval || momentOf(approval[0]) > moment) continue;
    // Day first, then number, so equal days have one answer.
    const rank = `${approval[0]} ${star.number}`;
    // Keep the later one.
    if (!best || rank > best.rank) best = { rank, star, day: approval[0] };
  }
  // Nothing before the first approval.
  return best;
}

// The search of version 2, fault by fault: escaped letters, field names, and capitals only from A to Z.
function oldSearch(records, text) {
  // SQLite lower() leaves every other letter alone.
  const lower = (value) => value.replace(/[A-Z]/g, (letter) => letter.toLowerCase());
  // Python json.dumps writes each letter outside ASCII as an escape; this line is the bug.
  const escaped = (value) => JSON.stringify(value).replace(/[^\x00-\x7e]/g, (letter) => `\\u${letter.charCodeAt(0).toString(16).padStart(4, "0")}`);
  // Python puts a space after the colon and after the comma.
  const stored = (sections) => `{${Object.entries(sections).map(([name, value]) => `${escaped(name)}: ${escaped(value)}`).join(", ")}}`;
  // The original condition: the text is inside the title or inside the JSON.
  return records.filter((record) => [record.title, stored(record.sections)].some((value) => lower(value).includes(lower(text)))).map((record) => record.number);
}

// The search of version 3: whole words, without accents, and nothing is an operator.
function newSearch(records, text) {
  // Decompose the letters, drop the accents and split into words, as the tokenizer of SQLite does.
  const words = (value) => value.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [];
  // A phrase in quotes is exact; every other piece finds longer words too.
  const parts = [...text.matchAll(/"([^"]*)"|(\S+)/g)].map((piece) => ({ words: words(piece[1] || piece[2] || ""), exact: Boolean(piece[1]) }));
  // Pieces of signs only say nothing.
  const useful = parts.filter((part) => part.words.length);
  // One part matches when its words stand side by side in one field.
  const matches = (part, field) => field.some((_, start) => part.words.every((word, step) => {
    // The word of the text at this place.
    const found = field[start + step] ?? "";
    // Only the last word of a piece without quotes may continue.
    return !part.exact && step === part.words.length - 1 ? found.startsWith(word) : found === word;
  }));
  // Number, title and text are three separate fields.
  const fields = (record) => [record.number, record.title, Object.values(record.sections).join("\n")].map(words);
  // All parts must match, each one in any field.
  return useful.length ? records.filter((record) => {
    // Split each record once.
    const split = fields(record);
    // Every part needs a home.
    return useful.every((part) => split.some((field) => matches(part, field)));
  // Only the numbers are shown, and an empty search finds nothing.
  }).map((record) => record.number) : [];
}

// Everything below touches the page, so the functions above can be tested without a browser.
function startSimulator() {
  // Short name for the elements of the simulator.
  const at = (id) => document.getElementById(id);
  // Day zero of the slider.
  const first = Date.UTC(2026, 0, 1);
  // The slider counts days, and the page shows dates.
  const dateOf = (days) => new Date(first + days * 86400000).toISOString().slice(0, 10);
  // Titles, actions and reasons of the sample were translated in Python; an unknown text stays as it is.
  const local = (text) => HUB.words[text] ?? text;
  // The state that the person changes.
  let [stars, links, texts, end, chosen, picture] = [ARCHIVE.stars, ARCHIVE.links, HUB.texts, ARCHIVE.end, "ADR-L2-0002", null];

  // Creates an element with plain text.
  const part = (name, text, look = "") => Object.assign(document.createElement(name), { textContent: text, className: look });

  // Answers the question of the case.
  const showDay = () => {
    // The chosen day.
    const date = dateOf(Number(at("day").value));
    // The same text form as in the database.
    const moment = momentOf(date);
    // Every rule that counted.
    const force = stars.filter((star) => inForce(star, moment));
    // The paper on top of the pile.
    const newest = newestApproved(stars, texts, moment);
    // The trap: approved, but not in force.
    const trap = newest !== null && !inForce(newest.star, moment);
    // The date beside the slider.
    at("day-text").textContent = date;
    // A list reads better than one long sentence.
    const items = part("ul", "");
    // One line per rule.
    items.append(...force.map((star) => part("li", `${star.number}: ${local(star.title)}`)));
    // Say who is right and why.
    const words = newest === null ? say("Nothing was approved yet.", "Nada foi aprovado ainda.") : trap
      // The trap names the document, its approval and its start.
      ? say(`Trap: the newest approved document is ${newest.star.number} (${newest.day}), but it counts only from ${newest.star.effective_from.slice(0, 10)}.`, `Armadilha: o documento aprovado mais recente é ${newest.star.number} (${newest.day}), mas ele só vale a partir de ${newest.star.effective_from.slice(0, 10)}.`)
      // On most days the newest document is also the right one.
      : say(`The newest approved document, ${newest.star.number}, was in force.`, `O documento aprovado mais recente, ${newest.star.number}, estava em vigor.`);
    // Replace the old answer in one step, so a screen reader reads it once.
    at("verdict").replaceChildren(part("strong", words), part("p", say(`In force on ${date}: ${force.length}`, `Em vigor em ${date}: ${force.length}`)), items);
    // The colour repeats the words, and never replaces them.
    at("verdict").classList.toggle("trap", trap);
    // The same answer in the drawing.
    picture.light(moment);
  };

  // Shows the history of the chosen star.
  const showHistory = () => {
    // The original history of this record.
    const old = HUB.texts[chosen]?.events ?? [];
    // The history now.
    const events = texts[chosen].events;
    // The heading names the record.
    at("history-title").textContent = say(`History of ${chosen}`, `Histórico de ${chosen}`);
    // One line per event; new ones have another colour and a word.
    at("history").replaceChildren(...events.map(([day, who, action, reason, target], index) => {
      // Reason and target are optional.
      const why = [target, reason && local(reason)].filter(Boolean).join(": ");
      // The mark in words, because colour alone does not reach everybody.
      const added = index >= old.length ? say(" [new]", " [novo]") : "";
      // Ready to read.
      return part("li", `${day}: ${local(action)} ${say("by", "por")} ${who}${why ? ` (${why})` : ""}${added}`, index >= old.length ? "fresh" : "");
    }));
    // Compare the old entries one by one, instead of claiming it.
    const changed = old.filter((event, index) => JSON.stringify(event) !== JSON.stringify(events[index])).length;
    // The lesson in numbers.
    at("proof").textContent = say(`Entries added: ${events.length - old.length}. Older entries changed: ${changed}.`, `Entradas novas: ${events.length - old.length}. Entradas antigas alteradas: ${changed}.`);
    // Mark the star.
    picture.select(chosen);
  };

  // Draws the sky after a change of data.
  const draw = () => {
    // The shared function of the live page.
    picture = paintSky(at("sky"), { ...ARCHIVE, stars: stars.map((star) => ({ ...star, title: local(star.title) })), links, end }, (number) => {
      // Remember the choice.
      chosen = number;
      // The heading, the list and the mark change together.
      showHistory();
    });
    // Light and history belong to the new drawing.
    showDay();
    // The chosen record may have a new event.
    showHistory();
  };

  // Adds or removes a replacement, without touching the original data.
  const replace = () => {
    // The button works in both directions.
    const undo = links.length > ARCHIVE.links.length;
    // Back to the archive as it was.
    [stars, links, texts, end] = [ARCHIVE.stars, ARCHIVE.links, HUB.texts, ARCHIVE.end];
    // The invented day of the change.
    const [day, start] = ["2026-11-03", momentOf("2026-11-16")];
    // Apply the replacement only when it is not there.
    if (!undo) {
      // The rule that ends.
      const old = stars.find((star) => star.number === "ADR-L2-0004");
      // Its place in time follows from the start date.
      const x = (Date.parse(start) - Date.parse(ARCHIVE.start)) / (Date.parse(ARCHIVE.end) - Date.parse(ARCHIVE.start));
      // The new date is later than all others, so the time axis grows and every star moves a little to the left.
      [stars, end] = [stars.map((star) => ({ ...star, x: star.x / x })), start];
      // The new rule takes the next number and the same lane.
      const added = { number: "ADR-L2-0005", kind: "adr", title: say("Send a message when the account is ready", "Avisar por mensagem quando a conta estiver pronta"), status: "accepted", effective_from: start, effective_until: null, x: 1, lane: old.lane };
      // The old star gets an end; spread makes a copy, so the original stays.
      stars = [...stars.map((star) => (star.number === old.number ? { ...star, status: "superseded", effective_until: start } : star)), added];
      // One line more in the graph.
      links = [...links, { source: added.number, relation: "supersedes", target: old.number }];
      // One entry more in the old history, and a new history for the new rule.
      texts = {
        // Every other record stays the same.
        ...texts,
        // The old entries come first and are not touched.
        [old.number]: { ...texts[old.number], events: [...texts[old.number].events, [day, "bia", "superseded", say("Support still gets calls", "O suporte ainda recebe ligações"), added.number]] },
        // The new record starts with two entries.
        [added.number]: { sections: {}, level: 2, events: [["2026-10-05", "ana", "proposed", "", null], [day, "bia", "accepted", say("The app can send messages", "O app já envia mensagens"), null]] },
      };
    }
    // Show the record that received the new entry.
    chosen = "ADR-L2-0004";
    // The words say what the next press does.
    at("replace").textContent = undo ? say("Replace the account rule from 16 November", "Substituir a regra da conta a partir de 16 de novembro") : say("Undo the replacement", "Desfazer a substituição");
    // Go to a day on which the change can be seen.
    if (!undo) at("day").value = 325;
    // The slider moved, so no release is chosen.
    at("release").value = "";
    // Everything follows from the data.
    draw();
  };

  // Runs both searches on the same words.
  const showSearch = () => {
    // The archive in the form that both functions read.
    const records = HUB.sky.stars.map((star) => ({ number: star.number, title: star.title, sections: HUB.texts[star.number].sections }));
    // The words of the person.
    const text = at("words").value.trim();
    // The same way to show both answers.
    const show = (found) => `${say("Found", "Encontrados")}: ${found.length}${found.length ? ` (${found.sort().join(", ")})` : ""}`;
    // An empty field has nothing to compare.
    at("before").textContent = text ? show(oldSearch(records, text)) : say("Type a word", "Digite uma palavra");
    // The same words with the new search.
    at("now").textContent = text ? show(newSearch(records, text)) : say("Type a word", "Digite uma palavra");
  };

  // A few words that show different faults.
  at("quick").append(...["façade", "facade", "SÃO PAULO", "consequences", '"account created"', "nightly"].map((word) => {
    // One button per word.
    const button = Object.assign(part("button", word), { type: "button" });
    // A press fills the field and searches.
    button.addEventListener("click", () => {
      // The person sees what is searched.
      at("words").value = word;
      // Show both answers.
      showSearch();
    });
    // Ready for the page.
    return button;
  }));
  // The first option means "no release, use the day".
  at("release").append(new Option(say("choose", "escolha"), ""), ...HUB.releases.map(([name, day]) => new Option(`${name}, ${say("deployed", "publicado em")} ${day}`, day)));
  // A release moves the slider to the day of its deployment.
  at("release").addEventListener("change", () => {
    // "choose" has no day.
    if (at("release").value) at("day").value = (Date.parse(at("release").value) - first) / 86400000;
    // Answer for that day.
    showDay();
  });
  // The slider works with the mouse, a finger and the arrow keys.
  at("day").addEventListener("input", () => {
    // The day is now free of any release.
    at("release").value = "";
    // Answer for that day.
    showDay();
  });
  // One button for the replacement.
  at("replace").addEventListener("click", replace);
  // Search on every letter, because both functions are fast.
  at("words").addEventListener("input", showSearch);
  // First view: 2 April, the day of the trap.
  draw();
  // And the word of the original complaint.
  showSearch();
}

// In a test there is no page, and only the functions are needed.
if (typeof document !== "undefined") startSimulator();
