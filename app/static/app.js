const $ = id => document.getElementById(id);

function make(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

const capitalise = word => word[0].toUpperCase() + word.slice(1);

function wording(data) {
  if (data.rule === "known_site") return {
    title: "Known site",
    summary: `${data.host} is on our short list of official addresses, so the model's guess isn't used.`,
    advice: "The address is genuine, but still be careful with files and forms that strangers send you.",
  };
  if (data.rule === "copied_brand") return {
    title: "High risk",
    summary: `The name imitates ${capitalise(data.brand)}, but this isn't an address we know belongs to it.`,
    advice: "Don't sign in or pay here. Open the company's site by typing its address yourself.",
  };
  const percent = Math.min(Math.max(Math.round(data.score * 100), 1), 99);
  return {
    high: {
      title: "High risk",
      summary: `Risk score ${percent} out of 100. The name looks a lot like known phishing sites.`,
      advice: "Don't enter passwords or payment details unless you can confirm the site another way.",
    },
    medium: {
      title: "Not sure",
      summary: `Risk score ${percent} out of 100. The name has a mix of safe and risky signs.`,
      advice: "Check who sent the link, and look the site up yourself before signing in.",
    },
    low: {
      title: "Low risk",
      summary: `Risk score ${percent} out of 100. The name looks more like a normal site.`,
      advice: "This is a guess from the name, not proof that the site is safe.",
    },
  }[data.risk];
}

function show(data) {
  const text = wording(data);
  const known = data.rule === "known_site";
  $("result").className = `result ${data.risk}`;
  $("verdict").textContent = text.title;
  $("summary").textContent = text.summary;
  $("advice").textContent = text.advice;
  $("host").textContent = `Site name: ${data.host}`;

  const largest = Math.max(...data.letters.map(Math.abs), 0.01);
  $("trace").replaceChildren(...[...data.host].map((letter, i) => {
    const effect = known ? 0 : data.letters[i] ?? 0;
    const cell = make("span", effect > 0 ? "up" : effect < 0 ? "down" : "");
    cell.append(make("b", "", letter));
    if (effect) {
      const bar = make("i");
      bar.style.setProperty("--size", Math.max(Math.abs(effect) / largest, 0.04));
      bar.style.animationDelay = `${Math.min(i * 14, 400)}ms`;
      cell.append(bar);
    }
    return cell;
  }));
  document.querySelector(".key").hidden = known;
  $("why").hidden = known;
  $("reasons").replaceChildren(...data.reasons.map(reason => {
    const up = reason.impact > 0;
    const row = make("li", up ? "up" : "down");
    row.append(make("span", "", reason.text), make("em", "", up ? "Raises risk" : "Lowers risk"));
    return row;
  }));
  $("result").hidden = false;
  $("result").focus({ preventScroll: true });
  $("result").scrollIntoView({ block: "nearest" });
}

async function check() {
  const url = $("url").value.trim();
  $("error").textContent = "";
  if (url.length < 4) {
    $("error").textContent = "Paste a link first, such as example.com";
    $("url").focus();
    return;
  }
  $("submit").disabled = true;
  try {
    const response = await fetch("/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const data = await response.json();
    if (response.ok) {
      show(data);
    } else {
      $("result").hidden = true;
      $("error").textContent = typeof data.detail === "string" ? data.detail : "Enter a link shorter than 2,048 characters";
    }
  } catch {
    $("result").hidden = true;
    $("error").textContent = "Couldn't reach the server. Check your connection and try again.";
  } finally {
    $("submit").disabled = false;
  }
}

function dots(id, share, label) {
  const count = Math.round(share * 100);
  $(id).replaceChildren(...Array.from({ length: 100 }, (_, i) => make("i", i < count ? "on" : "")));
  $(id).setAttribute("aria-label", `${count} of 100 dots filled`);
  $(`${id}-text`).textContent = label(count);
}

$("form").addEventListener("submit", event => { event.preventDefault(); check(); });
document.querySelectorAll("[data-url]").forEach(button => button.addEventListener("click", () => {
  $("url").value = button.dataset.url;
  check();
}));

fetch("/health").then(response => response.json()).then(({ model }) => {
  $("tested").textContent = model.demo
    ? "This is a demo model trained on made-up links. Don't rely on its results."
    : `Tested on ${model.tested_on.toLocaleString("en-IN")} links from site families the model had never seen. This is the model alone, without the known-site and look-alike rules.`;
  dots("caught", model.metrics.recall, n => `Out of 100 phishing sites, it catches about ${n} and misses ${100 - n}.`);
  dots("alarms", model.metrics.false_alarm_rate, n => `Out of 100 safe sites, it wrongly flags about ${n}.`);
}).catch(() => {});
