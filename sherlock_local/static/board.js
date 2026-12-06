"use strict";

const boardKey = "sherlock-research-board-v1";
let board = {entries: [], links: []};
try {
  const stored = JSON.parse(localStorage.getItem(boardKey));
  if (Array.isArray(stored?.entries) && Array.isArray(stored.links)) board = stored;
} catch {
  $("board-message").textContent = "Pano kaydı okunamadı.";
}

function options(id, items, placeholder) {
  const select = $(id);
  const previous = select.value;
  select.replaceChildren(new Option(placeholder, ""));
  items.forEach(([value, label]) => select.add(new Option(label, value)));
  if (items.some(([value]) => value === previous)) select.value = previous;
}

function saveBoard(next, message) {
  try {
    localStorage.setItem(boardKey, JSON.stringify(next));
    board = next;
    renderBoard();
    $("board-message").textContent = message;
  } catch {
    $("board-message").textContent = "Pano kaydedilemedi. Tarayıcı depolamasını kontrol et.";
  }
}

function boardDetails(id) {
  return board.entries.find((item) => item.id === id) ?? {collection: "", tags: []};
}

function showBoardDetails() {
  const item = boardDetails($("board-scan").value);
  $("board-collection").value = item.collection;
  $("board-tags").value = item.tags.join(", ");
}

function scanLabel(scan) {
  return `@${scan.username} · ${new Date(scan.started_at * 1000).toLocaleString("tr")}`;
}

let visibleLinks = [];
let nodeElements = new Map();

function drawBoard() {
  const graph = $("board-graph"), canvas = $("board-lines");
  const rect = graph.getBoundingClientRect();
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.ceil(rect.width * scale);
  canvas.height = Math.ceil(rect.height * scale);
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.scale(scale, scale);
  ctx.strokeStyle = "#527c68";
  ctx.lineWidth = 2;
  for (const {from, to} of visibleLinks) {
    const start = nodeElements.get(from).getBoundingClientRect();
    const end = nodeElements.get(to).getBoundingClientRect();
    ctx.beginPath();
    ctx.moveTo(start.left + start.width / 2 - rect.left, start.top + start.height / 2 - rect.top);
    ctx.lineTo(end.left + end.width / 2 - rect.left, end.top + end.height / 2 - rect.top);
    ctx.stroke();
  }
}

function renderBoard() {
  const all = new Map(scans.map((scan) => [scan.id, scan]));
  board = {
    entries: board.entries.filter((item) => all.has(item.id)),
    links: board.links.filter((edge) => all.has(edge.from) && all.has(edge.to)),
  };
  options("board-scan", scans.map((scan) => [scan.id, scanLabel(scan)]), "Tarama seç");
  const collections = [...new Set(board.entries.map((item) => item.collection).filter(Boolean))].sort();
  const tags = [...new Set(board.entries.flatMap((item) => item.tags))].sort();
  options("board-filter", collections.map((value) => [value, value]), "Tüm koleksiyonlar");
  options("tag-filter", tags.map((value) => [value, value]), "Tüm etiketler");
  const collection = $("board-filter").value, tag = $("tag-filter").value;
  const visible = scans.filter((scan) => {
    const details = boardDetails(scan.id);
    return (!collection || details.collection === collection) && (!tag || details.tags.includes(tag));
  });
  for (const id of ["edge-from", "edge-to"]) {
    options(id, visible.map((scan) => [scan.id, scanLabel(scan)]), "Tarama seç");
  }
  $("organize-scan").querySelector("button").disabled = !scans.length;
  $("connect-scans").querySelector("button").disabled = visible.length < 2;
  const nodes = $("board-nodes");
  nodes.replaceChildren();
  nodeElements = new Map();
  for (const scan of visible) {
    const {collection, tags} = boardDetails(scan.id);
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "secondary";
    button.textContent = scanLabel(scan);
    button.addEventListener("click", () => openSavedScan(scan.id));
    const summary = document.createElement("small");
    summary.textContent = [collection || "Koleksiyon yok", ...tags].join(" · ");
    item.append(button, summary);
    nodes.append(item);
    nodeElements.set(scan.id, item);
  }
  $("board-graph").hidden = !visible.length;
  visibleLinks = board.links.filter(({from, to}) => nodeElements.has(from) && nodeElements.has(to));
  $("board-edges").replaceChildren();
  for (const edge of visibleLinks) {
    const item = document.createElement("li");
    const description = document.createElement("span");
    description.textContent = `@${all.get(edge.from).username} ↔ @${all.get(edge.to).username}${edge.note ? " · " + edge.note : ""}`;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "secondary";
    remove.textContent = "Bağlantıyı kaldır";
    remove.setAttribute("aria-label", description.textContent + " bağlantısını kaldır");
    remove.addEventListener("click", () => saveBoard({
      ...board, links: board.links.filter((link) => link !== edge),
    }, "Bağlantı kaldırıldı."));
    item.append(description, remove);
    $("board-edges").append(item);
  }
  showBoardDetails();
  drawBoard();
}

$("board-scan").addEventListener("change", showBoardDetails);
$("board-filter").addEventListener("change", renderBoard);
$("tag-filter").addEventListener("change", renderBoard);
$("organize-scan").addEventListener("submit", (event) => {
  event.preventDefault();
  const id = $("board-scan").value;
  if (!scans.some((scan) => scan.id === id)) return;
  const collection = $("board-collection").value.trim();
  const tags = [...new Set($("board-tags").value.split(",").map((tag) => tag.trim()).filter(Boolean))];
  const entries = board.entries.filter((item) => item.id !== id);
  if (collection || tags.length) entries.push({id, collection, tags});
  saveBoard({...board, entries}, "Koleksiyon ve etiketler kaydedildi.");
});
$("connect-scans").addEventListener("submit", (event) => {
  event.preventDefault();
  const from = $("edge-from").value, to = $("edge-to").value;
  if (!from || !to || from === to) {
    $("board-message").textContent = "Bağlamak için iki farklı tarama seç.";
    return;
  }
  if (board.links.some((edge) => (edge.from === from && edge.to === to) || (edge.from === to && edge.to === from))) {
    $("board-message").textContent = "Bu iki tarama zaten bağlı.";
    return;
  }
  const note = $("edge-note").value.trim();
  saveBoard({...board, links: [...board.links, {from, to, note}]}, "Bağlantı eklendi.");
  $("edge-note").value = "";
});

document.addEventListener("sherlock:history-updated", renderBoard);
new ResizeObserver(drawBoard).observe($("board-graph"));
renderBoard();
