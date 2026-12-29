"use strict";
const $ = (id) => document.getElementById(id);
const COLORS = {"Delivery": "#4cc9f0", "Product Defect": "#ff7a9c", "Billing": "#ffc857",
  "Order Fulfillment": "#a78bfa", "Positive Feedback": "#4ade9f"};
const pkr = (v) => "PKR " + Math.round(v).toLocaleString("en-US");
const short = (v) => (v / 1e6).toFixed(2) + "M";

// All text goes through textContent, so data is never interpreted as HTML.
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  node.append(...children);
  return node;
}

async function api(url, body) {
  const options = body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {};
  const response = await fetch(url, options);
  if (!response.ok) throw new Error("Request failed");
  return response.json();
}

const OFFLINE = "Could not reach the server. Check that 'run.py web' is still running, then try again.";

// ---------- navigation ----------
function show() {
  const wanted = location.hash.slice(1);
  const id = $(wanted)?.tagName === "SECTION" ? wanted : "home";
  document.querySelectorAll("section").forEach((s) => s.classList.toggle("on", s.id === id));
  document.querySelectorAll(".links a").forEach((a) =>
    a.hash === "#" + id ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", show);

// ---------- overview ----------
function bars(target, items, format, color) {
  const max = Math.max(1, ...items.map((i) => i.value));
  $(target).replaceChildren(...items.map((i) => {
    const fill = el("i");
    fill.style.width = (100 * i.value / max) + "%";
    if (color) fill.style.background = color(i.label);
    return el("div", {class: "bar"}, el("span", {}, i.label), el("span", {}, fill), el("span", {}, format(i.value)));
  }));
}

function svgNode(parent, tag, attrs, text) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  parent.append(n);
  return n;
}

// Column chart with gridlines. The axis starts at zero so changes are not exaggerated.
function columnChart(items) {
  const W = 760, H = 270, left = 48, base = 236;
  const svg = svgNode($("trend"), "svg", {viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": items.map((i) => `${i.label}: ${pkr(i.value)}`).join(", ")});
  const top = Math.max(5e5, ...items.map((i) => i.value));
  const step = [5e5, 1e6, 2e6, 5e6, 1e7].find((s) => top / s <= 5) || 2e7;
  const max = Math.ceil(top * 1.08 / step) * step;
  const y = (v) => base - (base - 18) * v / max;
  for (let v = 0; v <= max; v += step) {
    svgNode(svg, "line", {x1: left, x2: W, y1: y(v), y2: y(v), stroke: "#2f356b"});
    svgNode(svg, "text", {x: left - 8, y: y(v) + 4, "text-anchor": "end"}, (v / 1e6) + "M");
  }
  const slot = (W - left) / Math.max(1, items.length);
  items.forEach((d, i) => {
    const cx = left + slot * i + slot / 2;
    const month = new Date(d.label + "-15").toLocaleString("en-US", {month: "short"});
    const bar = svgNode(svg, "rect", {class: "column", x: cx - 30, y: y(d.value), width: 60, height: base - y(d.value), rx: 3});
    svgNode(bar, "title", {}, `${month}: ${pkr(d.value)}`);
    svgNode(svg, "text", {class: "value", x: cx, y: y(d.value) - 7, "text-anchor": "middle"}, short(d.value));
    svgNode(svg, "text", {x: cx, y: 258, "text-anchor": "middle"}, month);
  });
}

function donut(items) {
  const total = items.reduce((sum, i) => sum + i.value, 0);
  const svg = svgNode($("byCategory"), "svg", {viewBox: "0 0 120 120", role: "img", "aria-label": "Share of reviews by category"});
  const length = 2 * Math.PI * 46;
  let offset = 0;
  items.forEach((i) => {
    const part = total ? length * i.value / total : 0;
    const arc = svgNode(svg, "circle", {cx: 60, cy: 60, r: 46, fill: "none", stroke: COLORS[i.label], "stroke-width": 17,
      "stroke-dasharray": `${Math.max(0, part - 1)} ${length}`, "stroke-dashoffset": -offset, transform: "rotate(-90 60 60)"});
    svgNode(arc, "title", {}, `${i.label}: ${i.value}`);
    offset += part;
  });
  svgNode(svg, "text", {class: "total", x: 60, y: 61, "text-anchor": "middle"}, total.toLocaleString());
  svgNode(svg, "text", {x: 60, y: 75, "text-anchor": "middle"}, "reviews");
  $("byCategory").append(el("ul", {}, ...items.map((i) => {
    const dot = el("i");
    dot.style.background = COLORS[i.label];
    return el("li", {}, dot, el("span", {}, i.label), el("b", {}, `${total ? Math.round(100 * i.value / total) : 0}%`));
  })));
}

let overviewRequest = 0;
async function loadOverview() {
  const city = $("city").value, ticket = ++overviewRequest;
  try {
    const d = await api("/api/overview?city=" + encodeURIComponent(city));
    if (ticket !== overviewRequest) return;
    if ($("city").options.length === 1) d.cities.forEach((c) => $("city").append(el("option", {}, c)));
    const s = d.summary;
    if (!city) {
      $("heroStats").replaceChildren(...[["Revenue analysed", pkr(s.net_revenue)], ["Completed orders", s.orders.toLocaleString()],
        ["Reviews classified", d.reviews.toLocaleString()], ["Products tracked", d.products.length]]
        .map(([k, v]) => el("div", {}, el("dt", {}, k), el("dd", {}, String(v)))));
    }
    const orderValue = s.orders ? s.net_revenue / s.orders : 0;
    const last = d.monthly.at(-1), previous = d.monthly.at(-2);
    const change = last && previous ? 100 * (last.value / previous.value - 1) : 0;
    const discountShare = s.gross_revenue ? 100 * s.discounts / s.gross_revenue : 0;
    $("ledger").replaceChildren(...[
      ["Revenue after discount", pkr(s.net_revenue), `${change >= 0 ? "▲" : "▼"} ${Math.abs(change).toFixed(1)}% June vs May`, change >= 0 ? "up" : "down"],
      ["Completed orders", s.orders.toLocaleString(), `${s.units.toLocaleString()} units sold`, ""],
      ["Average order value", pkr(orderValue), "After discount", ""],
      ["Discounts given", pkr(s.discounts), `${discountShare.toFixed(1)}% of gross revenue`, ""]]
      .map(([k, v, note, tone]) => el("div", {}, el("dt", {}, k), el("dd", {}, v), el("dd", {class: "note " + tone}, note))));
    $("trend").replaceChildren();
    $("byCategory").replaceChildren();
    columnChart(d.monthly);
    donut(d.categories);
    bars("byChannel", d.channels, short);
    bars("byStatus", d.statuses, (v) => v.toLocaleString());
    bars("byProduct", d.products, short);
    bars("byCity", d.city_revenue, short);
    [...$("byCity").children].forEach((row, i) => {
      const name = d.city_revenue[i].label;
      const pick = () => { $("city").value = $("city").value === name ? "" : name; loadOverview(); };
      row.setAttribute("role", "button");
      row.setAttribute("tabindex", "0");
      row.setAttribute("aria-pressed", $("city").value === name);
      row.addEventListener("click", pick);
      row.addEventListener("keydown", (e) => { if (e.key === "Enter") pick(); });
    });
    $("priority").replaceChildren(...d.priorities.map((p) => el("li", {}, el("b", {}, p.product),
      el("span", {}, `${p.defect_rate.toFixed(1)}% defect rate, ${p.complaint_rate.toFixed(1)}% complaint rate`))));
    if (!$("gallery").children.length) {
      d.charts.forEach((c) => $("gallery").append(el("img", {src: "/charts/" + c, alt: c.replace(/^\d+_|\.png$/g, "").replaceAll("_", " "), loading: "lazy"})));
    }
  } catch {
    $("ledger").replaceChildren(el("div", {}, OFFLINE));
  }
}
$("city").addEventListener("change", loadOverview);

// ---------- agents ----------
const QUESTIONS = ["Generate an overall business performance summary.", "What is the total revenue of the company?",
  "Which city has the highest sales?", "Which product has the highest defect complaint rate?",
  "What is the company's return policy?", "What is the warranty period for earbuds?",
  "Can a customer return an opened product?", "Which products should management investigate first?",
  "Analyze customer complaints and recommend improvements.", "Do you offer cash on delivery?"];

function resetChat() {
  $("chat").replaceChildren(el("div", {class: "empty"}, "Ask a question or pick one below. The panel on the side shows which agents handled it."));
  lightRoute([]);
}

function lightRoute(trace) {
  document.querySelectorAll("#route li").forEach((li) => li.classList.toggle("lit", trace.includes(li.dataset.agent)));
}

function citation(source) {
  if (!source.includes("#")) return el("span", {class: "cite"}, source);
  return el("button", {class: "cite", type: "button", onclick: () => openPassage(source)}, source);
}

let busy = false;
async function ask(question) {
  if (busy || !question.trim()) return;
  busy = true;
  $("chat").querySelector(".empty")?.remove();
  const reply = el("div", {class: "bot"}, "Working on it…");
  $("chat").append(el("div", {class: "me"}, question), reply);
  lightRoute(["ManagerAgent"]);
  reply.scrollIntoView({block: "nearest"});
  try {
    const d = await api("/api/ask", {question});
    reply.textContent = d.answer;
    if (d.sources.length) reply.append(el("div", {class: "cites"}, ...d.sources.map(citation)));
    lightRoute(d.trace);
  } catch {
    reply.textContent = OFFLINE;
  }
  $("chat").scrollTop = reply.offsetTop - $("chat").offsetTop - 60;
  busy = false;
}

QUESTIONS.forEach((q) => $("suggest").append(el("button", {type: "button", onclick: () => ask(q)}, q)));
$("askForm").addEventListener("submit", (e) => {
  e.preventDefault();
  if (busy) return;
  ask($("question").value);
  $("question").value = "";
});
$("clear").addEventListener("click", resetChat);

document.querySelectorAll(".node").forEach((node) => {
  const run = () => { location.hash = "ask"; ask(node.dataset.q); };
  node.addEventListener("click", run);
  node.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); run(); }
  });
});
if (matchMedia("(prefers-reduced-motion: reduce)").matches) document.querySelector(".net .dots").remove();

// ---------- products ----------
const COLUMNS = [["product", "Product", String], ["category", "Category", String], ["price_pkr", "Price", pkr],
  ["units", "Units sold", (v) => v.toLocaleString()], ["revenue", "Revenue", pkr], ["defects", "Defects", String],
  ["defect_rate_pct", "Defect rate", (v) => v.toFixed(2) + "%"], ["complaint_rate_pct", "Complaint rate", (v) => v.toFixed(2) + "%"],
  ["priority", "Priority", (v) => v.toFixed(2)]];
let products = [], sortKey = "priority", sortDown = true;

function drawProducts() {
  products.sort((a, b) => (a[sortKey] > b[sortKey] ? 1 : a[sortKey] < b[sortKey] ? -1 : 0) * (sortDown ? -1 : 1));
  $("productHead").replaceChildren(...COLUMNS.map(([key, title]) => {
    const active = key === sortKey;
    return el("th", {"aria-sort": active ? (sortDown ? "descending" : "ascending") : "none"},
      el("button", {type: "button", onclick: () => { sortDown = active ? !sortDown : true; sortKey = key; drawProducts(); }},
        title + (active ? (sortDown ? " ▼" : " ▲") : "")));
  }));
  const worst = Math.max(...products.map((p) => p.defect_rate_pct));
  $("productRows").replaceChildren(...products.map((p) => el("tr", {}, ...COLUMNS.map(([key, , format]) =>
    el("td", key === "defect_rate_pct" && p[key] === worst ? {class: "hot"} : {}, format(p[key]))))));
}

// ---------- reviews ----------
let category = "", page = 1, reviewRequest = 0;

async function loadReviews() {
  const ticket = ++reviewRequest;
  const params = new URLSearchParams({category, page, q: $("reviewSearch").value, product: $("reviewProduct").value});
  try {
    const d = await api("/api/reviews?" + params);
    if (ticket !== reviewRequest) return;
    page = d.page;
    if (!$("chips").children.length) {
      ["", ...d.categories].forEach((c) => $("chips").append(el("button", {type: "button", "data-c": c,
        onclick: () => { category = c; page = 1; loadReviews(); }}, c || "All categories")));
      d.products.forEach((p) => $("reviewProduct").append(el("option", {}, p)));
    }
    $("chips").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.c === category));
    $("reviewRows").replaceChildren(...d.rows.map((r) => {
      const tag = el("span", {class: "tag"}, r.category);
      tag.style.setProperty("--c", COLORS[r.category]);
      return el("li", {}, el("div", {}, r.review_text, el("br"), el("small", {}, `Review ${r.review_id}, order ${r.order_id}`)),
        el("small", {}, `${r.product_name}, ${r.city}`), tag);
    }));
    if (!d.rows.length) $("reviewRows").append(el("li", {}, "No reviews match. Clear the search or choose another filter."));
    $("pageInfo").textContent = `Page ${d.page} of ${d.pages} (${d.total} reviews)`;
    $("prev").disabled = d.page <= 1;
    $("next").disabled = d.page >= d.pages;
  } catch {
    $("reviewRows").replaceChildren(el("li", {}, OFFLINE));
  }
}
$("reviewSearch").addEventListener("input", () => { page = 1; loadReviews(); });
$("reviewProduct").addEventListener("change", () => { page = 1; loadReviews(); });
$("prev").addEventListener("click", () => { page -= 1; loadReviews(); });
$("next").addEventListener("click", () => { page += 1; loadReviews(); });
$("classifyForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = $("sample").value.trim();
  if (!text) { $("verdict").textContent = "Type a review first."; return; }
  try {
    const d = await api("/api/classify", {text});
    $("verdict").textContent = `${d.category} (matched by ${d.method}, score ${d.confidence})`;
  } catch {
    $("verdict").textContent = OFFLINE;
  }
});

// ---------- policies ----------
let documentsReady;
async function loadDocuments() {
  const docs = await api("/api/documents");
  $("docs").replaceChildren(...Object.entries(docs).map(([source, chunks]) =>
    el("article", {class: "doc"}, el("h2", {}, source.replace(".txt", "").replaceAll("_", " ")),
      ...chunks.map((c) => el("p", {"data-cite": c.citation}, el("small", {}, "#" + c.id), c.text)))));
}

async function openPassage(source) {
  location.hash = "policies";
  await documentsReady;
  document.querySelectorAll(".doc p").forEach((p) => p.classList.toggle("found", p.dataset.cite === source));
  setTimeout(() => document.querySelector(".doc p.found")?.scrollIntoView({block: "center"}), 50);
}

$("searchForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const hits = await api("/api/search?q=" + encodeURIComponent($("search").value));
    $("hits").replaceChildren(...hits.map((h) => el("div", {class: "hit"}, h.text,
      el("small", {}, `${h.citation}, similarity ${h.score}`))));
    if (!hits.length) $("hits").append(el("div", {class: "hit"}, "No matching passage. Try different words."));
  } catch {
    $("hits").replaceChildren(el("div", {class: "hit"}, OFFLINE));
  }
});

// ---------- start ----------
show();
resetChat();
loadOverview();
loadReviews();
documentsReady = loadDocuments().catch(() => $("docs").append(el("p", {}, OFFLINE)));
api("/api/products").then((d) => { products = d; drawProducts(); })
  .catch(() => $("productRows").append(el("tr", {}, el("td", {}, OFFLINE))));
