"use strict";
const $ = (id) => document.getElementById(id);
let catalog = [], popular = [], selection = new Set(), job = null, timer = null, filter = "all", pollingErrors = 0;
const labels = {found: "Bulundu", absent: "Bulunamadı", unknown: "Kontrol edilemedi"};
const reviewLabels = new Map([
  ["unreviewed", "İncelenmedi"], ["relevant", "İlgili"],
  ["unrelated", "İlgisiz"], ["uncertain", "Belirsiz"],
]);
let viewingSaved = false;
let reviewSite = null;
const sourceLabels = new Map([
  ["manual", "Elle girildi"],
  ["name_candidate", "İsimden üretilen öneri"],
  ["github_name", "GitHub isim araması"],
]);
let usernameSource = "manual";

function setUsernameSource(source) {
  usernameSource = source;
  $("username-source").textContent = sourceLabels.get(source) ?? "Kaynak kaydedilmedi";
  $("platform-preview").textContent = "";
}

$("username").addEventListener("input", () => setUsernameSource("manual"));
const retrySelection = new Set();
const historyKey = "sherlock-saved-scans-v1";
let scans = [], submitting = false;

function updateActions() {
  const busy = submitting || job?.state === "running";
  $("retry-selected").disabled = busy || viewingSaved || !retrySelection.size;
  $("retry-unknown").disabled = busy || viewingSaved || !job?.results.some((row) => row.status === "unknown");
  $("open-scan").disabled = busy || !scans.some((scan) => scan.id === $("baseline").value);
  $("save-scan").disabled = busy || !job?.results.length || scans.some((scan) => scan.id === job?.id);
  $("name-candidates").querySelectorAll("button").forEach((button) => { button.disabled = busy; });
}

async function searchName(onGitHub) {
  if (!$("name-form").reportValidity()) return;
  const name = $("full-name").value.trim();
  const status = $("name-status");
  const list = $("name-candidates");
  $("suggest-names").disabled = true;
  $("github-name-search").disabled = true;
  list.replaceChildren();
  status.textContent = onGitHub ? "GitHub’da aranıyor…" : "Öneriler hazırlanıyor…";
  try {
    const data = await api(onGitHub ? "/api/github-name-search" : "/api/name-candidates",
      {method: "POST", body: JSON.stringify({name})});
    if ($("full-name").value.trim() !== name) return;
    const groups = onGitHub ? [["", data.matches]] : [
      ["Sadeleştirilmiş", data.candidates],
      ["Özgün karakterli", data.accented_candidates],
    ];
    for (const [title, candidates] of groups) {
      if (!candidates?.length) continue;
      const group = document.createElement("div");
      group.className = "scan-actions candidate-group";
      if (title) {
        const heading = document.createElement("strong");
        heading.textContent = title;
        group.append(heading);
      }
      for (const candidate of candidates) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "secondary";
        button.textContent = "@" + candidate;
        button.addEventListener("click", () => {
          $("username").value = candidate;
          setUsernameSource(onGitHub ? "github_name" : "name_candidate");
          $("username").focus();
          status.textContent = "Kullanıcı adı seçildi. Platformları seçip aramayı başlatabilirsin.";
        });
        group.append(button);
      }
      list.append(group);
    }
    const count = groups.reduce((sum, [, candidates]) => sum + (candidates?.length ?? 0), 0);
    status.textContent = onGitHub
      ? `GitHub’da ${count} olası profil eşleşmesi bulundu.`
      : `${count} öneri bulundu.`;
    updateActions();
  } catch (error) {
    status.textContent = error.message;
  } finally {
    $("suggest-names").disabled = false;
    $("github-name-search").disabled = false;
  }
}
$("name-form").addEventListener("submit", (event) => {
  event.preventDefault();
  searchName(false);
});
$("github-name-search").addEventListener("click", () => searchName(true));
$("full-name").addEventListener("input", () => {
  $("name-status").textContent = "";
  $("name-candidates").replaceChildren();
});
function error(message) { $("error").textContent = message; $("error").hidden = !message; }
async function api(path, options = {}) {
  const response = await fetch(path, {...options, headers: {"Content-Type": "application/json", ...options.headers}});
  const data = await response.json();
  if (!response.ok) {
    let message = data.detail;
    if (Array.isArray(message)) message = "Kullanıcı adını ve platform seçimini kontrol et. 1–64 karakter: harf, rakam, alt çizgi, nokta veya tire.";
    throw new Error(message || "İstek tamamlanamadı.");
  }
  return data;
}
function updateSelection() {
  $("platform-preview").textContent = "";
  $("platform-count").textContent = selection.size;
  $("selection-note").textContent = `${selection.size} platform seçili · ${catalog.length} platform mevcut`;
  document.querySelectorAll(".preset").forEach((button) => {
    const names = button.dataset.preset === "all" ? catalog : popular;
    button.classList.toggle("selected", names.length === selection.size && names.every((name) => selection.has(name)));
  });
  $("platform-list").querySelectorAll("input").forEach((input) => { input.checked = selection.has(input.value); });
}
function buildPlatforms() {
  const fragment = document.createDocumentFragment();
  catalog.forEach((name) => {
    const label = document.createElement("label"), checkbox = document.createElement("input");
    checkbox.type = "checkbox"; checkbox.value = name;
    checkbox.addEventListener("change", () => { checkbox.checked ? selection.add(name) : selection.delete(name); updateSelection(); });
    label.append(checkbox, document.createTextNode(name)); fragment.append(label);
  });
  $("platform-list").replaceChildren(fragment); updateSelection();
}
function safeUrl(value) { try { const u = new URL(value); return ["http:", "https:"].includes(u.protocol) ? u.href : null; } catch { return null; } }

function externalLink(url, label, description) {
  const link = document.createElement("a");
  link.href = url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = label;
  if (description) link.setAttribute("aria-label", description);
  return link;
}

function archiveUrl(profile) {
  const url = new URL(profile);
  if (url.username || url.password) return null;
  url.hash = "";
  return "https://web.archive.org/web/*/" + url.href;
}

function webSearchUrl(username, site) {
  const url = new URL("https://www.google.com/search");
  url.searchParams.set("q", `"${username}" "${site.replaceAll('"', '')}"`);
  return url.href;
}
function render() {
  if (!job) return;
  const running = job.state === "running", results = job.results;
  $("username").disabled = running;
  $("search-button").disabled = running || submitting;
  $("search-button").querySelector("span:nth-child(1)").textContent = running ? "◌" : "⌕";
  $("cancel-button").hidden = !running;
  $("export-button").disabled = results.length === 0;
  $("progress-area").hidden = false;
  const checked = job.checked ?? results.length;
  $("progress").max = job.total || 1; $("progress").value = checked;
  $("progress-count").textContent = `${checked} / ${job.total} platform`;
  $("progress-label").textContent = {running: "Platformlar kontrol ediliyor…", completed: "Arama tamamlandı", cancelled: "Arama durduruldu · tamamlanan sonuçlar korundu", failed: "Arama tamamlanamadı"}[job.state];
  const scanLabel = viewingSaved ? "Kayıtlı tarama" : job.retry ? "Yeniden kontrol" : "Arama";
  $("result-subtitle").textContent = `@${job.username} · ${scanLabel} · ${job.catalog_version ?? "Katalog bilgisi yok"}`;
  $("result-source").textContent = sourceLabels.get(job.source) ?? "Kaynak kaydedilmedi";
  $("result-source-line").hidden = false;
  $("result-count").textContent = results.length;
  $("empty-state").hidden = true; $("results-toolbar").hidden = false; $("table-wrap").hidden = false;
  $("result-actions").hidden = false;
  updateActions();
  ["all", "found", "absent", "unknown"].forEach((status) => { $("count-" + status).textContent = status === "all" ? results.length : results.filter((r) => r.status === status).length; });
  const query = $("result-filter").value.toLocaleLowerCase("tr");
  const visible = results.filter((r) => (filter === "all" || r.status === filter) && r.site.toLocaleLowerCase("tr").includes(query));
  const fragment = document.createDocumentFragment();
  visible.forEach((r) => {
    const row = document.createElement("tr"), site = document.createElement("td"), initial = document.createElement("span");
    initial.className = "site-initial"; initial.textContent = r.site.slice(0, 1).toUpperCase(); site.append(initial, document.createTextNode(r.site));
    const state = document.createElement("td"), badge = document.createElement("span");
    badge.className = "status " + r.status; badge.textContent = labels[r.status] || labels.unknown; badge.title = r.detail || ""; state.append(badge);
    const url = safeUrl(r.url), linkCell = document.createElement("td");
    if (url && r.status === "found") {
      linkCell.append(externalLink(url, r.url));
      const archive = archiveUrl(url);
      if (archive) {
        linkCell.append(externalLink(archive, "Arşivde ara", `${r.site} profilini arşivde ara`));
      }
    } else if (r.status === "unknown") {
      linkCell.append(externalLink(webSearchUrl(job.username, r.site), "Web’de kontrol et", `${r.site} sonucunu web’de kontrol et`));
    } else { linkCell.textContent = "—"; }
    const reason = document.createElement("td");
    reason.textContent = r.detail || "Gerekçe kaydedilmedi.";
    const selectCell = document.createElement("td"), checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.disabled = running || submitting || viewingSaved;
    checkbox.checked = retrySelection.has(r.site);
    checkbox.setAttribute("aria-label", `${r.site} sonucunu seç`);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) retrySelection.add(r.site);
      else retrySelection.delete(r.site);
      updateActions();
    });
    selectCell.append(checkbox);
    const elapsed = document.createElement("td"); elapsed.textContent = typeof r.elapsed === "number" ? r.elapsed.toFixed(2) + " sn" : "—";
    const review = document.createElement("td");
    const reviewButton = document.createElement("button");
    reviewButton.type = "button";
    reviewButton.className = "secondary";
    reviewButton.textContent = reviewLabels.get(r.review?.status) ?? "İncelenmedi";
    reviewButton.setAttribute("aria-label", `${r.site} incelemesi: ${reviewButton.textContent}`);
    reviewButton.disabled = running || submitting;
    reviewButton.addEventListener("click", () => openReview(r));
    review.append(reviewButton);
    row.append(selectCell, site, state, linkCell, reason, elapsed, review); fragment.append(row);
  });
  $("results-body").replaceChildren(fragment); $("no-matches").hidden = visible.length > 0;
  if (job.error) error(job.error);
}
async function poll() {
  if (!job || job.state !== "running") return;
  const active = job;
  try {
    const snapshot = await api(`/api/searches/${active.id}`);
    if (job !== active) return;
    job = snapshot; pollingErrors = 0; error(""); render();
    if (job.state === "running") timer = setTimeout(poll, 800);
    else sessionStorage.removeItem("sherlock-active");
  } catch (e) {
    if (job !== active) return;
    pollingErrors++; error("Arama durumu alınamadı. " + e.message);
    timer = setTimeout(poll, Math.min(1000 * 2 ** Math.min(pollingErrors, 4), 10000));
  }
}
async function submitSearch(path, payload) {
  if (submitting || job?.state === "running") return;
  submitting = true;
  $("search-button").disabled = true;
  updateActions();
  error("");
  try {
    const result = await api(path, {method:"POST", body:JSON.stringify(payload)});
    clearTimeout(timer); filter = "all"; $("result-filter").value = "";
    retrySelection.clear();
    document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("selected", b.dataset.filter === "all"));
    job = result;
    viewingSaved = false;
    if (job.state === "running") {
      sessionStorage.setItem("sherlock-active", job.id);
      poll();
    } else {
      sessionStorage.removeItem("sherlock-active");
    }
  } catch (e) {
    error(e.message);
  } finally {
    submitting = false;
    $("search-button").disabled = job?.state === "running";
    render();
  }
}
$("search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!selection.size) return error("En az bir platform seçin.");
  submitSearch("/api/searches", {
    username: $("username").value.trim(),
    source: usernameSource,
    sites: [...selection],
    timeout: Number($("timeout").value),
  });
});
function retry(sites) {
  if (job && !viewingSaved && sites.length) return submitSearch(`/api/searches/${job.id}/retry`, {sites, timeout:Number($("timeout").value)});
}
$("retry-selected").addEventListener("click", () => retry([...retrySelection]));
$("retry-unknown").addEventListener("click", () => retry(job.results.filter((row) => row.status === "unknown").map((row) => row.site)));
$("cancel-button").addEventListener("click", async () => {
  if (!job || job.state !== "running") return;
  const id = job.id;
  $("cancel-button").disabled = true;
  try {
    const snapshot = await api(`/api/searches/${id}`, {method:"DELETE"});
    if (job.id !== id) return;
    job = snapshot;
    clearTimeout(timer);
    sessionStorage.removeItem("sherlock-active");
    render();
  } catch (e) {
    if (job.id === id) error(e.message);
  } finally {
    $("cancel-button").disabled = false;
  }
});
function csvCell(value) {
  let text = String(value ?? "");
  if (/^[\t\r\n]|^\s*[=+\-@]/u.test(text)) text = "'" + text;
  return '"' + text.replaceAll('"', '""') + '"';
}

$("export-button").addEventListener("click", () => {
  if (!job) return;
  const rows = [["Kullanıcı adı", "Platform", "Durum", "Profil URL", "Süre (sn)", "Açıklama",
    "Kullanıcı adı kaynağı", "HTTP", "Katalog", "İnceleme durumu", "İnceleme notu", "İnceleme kaynağı"]];
  for (const result of job.results) {
    rows.push([
      job.username, result.site, labels[result.status], result.url, result.elapsed, result.detail,
      sourceLabels.get(job.source) ?? "Kaynak kaydedilmedi", result.http_status, result.catalog_version,
      reviewLabels.get(result.review?.status) ?? "İncelenmedi", result.review?.note, result.review?.url,
    ]);
  }
  const csv = rows.map((row) => row.map(csvCell).join(",")).join("\r\n") + "\r\n";
  const url = URL.createObjectURL(new Blob(["\ufeff", csv], {type: "text/csv;charset=utf-8"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = `sherlock-${job.id.slice(0, 8)}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
$("toggle-platforms").addEventListener("click", () => { const show = $("platform-picker").hidden; $("platform-picker").hidden = !show; $("toggle-platforms").setAttribute("aria-expanded", String(show)); });
$("platform-filter").addEventListener("input", () => { const q = $("platform-filter").value.toLowerCase(); $("platform-list").querySelectorAll("label").forEach((l) => { l.hidden = !l.textContent.toLowerCase().includes(q); }); });
document.querySelectorAll(".preset").forEach((button) => button.addEventListener("click", () => { selection = new Set(button.dataset.preset === "all" ? catalog : popular); updateSelection(); }));
document.querySelectorAll(".tab").forEach((button) => button.addEventListener("click", () => { filter = button.dataset.filter; document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("selected", b === button)); render(); }));
$("result-filter").addEventListener("input", render);
function showCatalog(revision, message = "") {
  $("catalog-version").textContent = message ? `${revision.version} · ${message}` : revision.version;
  $("catalog-update").disabled = false;
  $("catalog-rollback").disabled = !revision.rollback;
}

async function changeCatalog(action) {
  const priorRollback = !$("catalog-rollback").disabled;
  $("catalog-update").disabled = true;
  $("catalog-rollback").disabled = true;
  const priorText = $("catalog-version").textContent;
  $("catalog-version").textContent = "Katalog işlemi sürüyor…";
  try {
    const result = await api(`/api/catalog/${action}`, {method:"POST"});
    const {catalog: revision} = await api("/api/sites");
    const message = action === "update" ? `${result.changed_rules} güncel kural etkin` : "Önceki katalog geri yüklendi";
    showCatalog(revision, message);
  } catch (e) {
    $("catalog-version").textContent = `${priorText} · ${e.message}`;
    $("catalog-update").disabled = false;
    $("catalog-rollback").disabled = !priorRollback;
  }
}
$("catalog-update").addEventListener("click", () => changeCatalog("update"));
$("catalog-rollback").addEventListener("click", () => changeCatalog("rollback"));

function refreshHistory() {
  for (const id of ["baseline", "comparison", "third-candidate"]) {
    const select = $(id);
    const previous = select.value;
    select.replaceChildren(new Option("Tarama seç", ""));
    for (const scan of scans) {
      const date = new Date(scan.started_at * 1000).toLocaleString("tr");
      const source = sourceLabels.get(scan.source) ?? "Kaynak kaydedilmedi";
      select.add(new Option(`@${scan.username} · ${date} · ${scan.results.length} sonuç · ${source}`, scan.id));
    }
    if (scans.some((scan) => scan.id === previous)) select.value = previous;
  }
  $("compare-scans").disabled = scans.length < 2;
  $("compare-candidates").disabled = new Set(scans.map((scan) => scan.username)).size < 2;
  $("delete-scan").disabled = scans.length === 0;
  updateActions();
  document.dispatchEvent(new Event("sherlock:history-updated"));
}

function setHistory(next, message) {
  try {
    localStorage.setItem(historyKey, JSON.stringify(next));
    scans = next;
    refreshHistory();
    $("comparison-results").replaceChildren();
    $("candidate-matrix").hidden = true;
    $("candidate-message").textContent = "";
    $("history-message").textContent = message;
    return true;
  } catch {
    $("history-message").textContent = "Tarayıcı kaydı kullanılamıyor veya depolama alanı dolu.";
    return false;
  }
}
$("save-scan").addEventListener("click", () => {
  if (!job || job.state === "running") return;
  if (scans.length >= 20) {
    $("history-message").textContent = "20 kayıt sınırına ulaşıldı. Yeni bir tarama kaydetmek için eski bir kaydı sil.";
    return;
  }
  setHistory([job, ...scans], "Tarama bu tarayıcıya kaydedildi.");
});

$("baseline").addEventListener("change", updateActions);
function openSavedScan(id) {
  if (submitting || job?.state === "running") return;
  const saved = scans.find((scan) => scan.id === id);
  if (!saved) return;
  job = structuredClone(saved);
  viewingSaved = true;
  retrySelection.clear();
  filter = "all";
  $("result-filter").value = "";
  document.querySelectorAll(".tab").forEach((tab) => tab.classList.toggle("selected", tab.dataset.filter === "all"));
  error("");
  render();
  $("results-title").scrollIntoView({block: "nearest"});
}
$("open-scan").addEventListener("click", () => openSavedScan($("baseline").value));

function openReview(result) {
  reviewSite = result.site;
  $("review-title").textContent = `${result.site} · @${job.username}`;
  $("review-status").value = reviewLabels.has(result.review?.status) ? result.review.status : "unreviewed";
  $("review-note").value = result.review?.note ?? "";
  $("review-url").value = result.review?.url ?? "";
  $("review-error").textContent = "";
  $("review-dialog").showModal();
}

$("close-review").addEventListener("click", () => $("review-dialog").close());
$("review-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const result = job?.results.find((row) => row.site === reviewSite);
  if (!result || job.state === "running") return;
  const input = $("review-url").value.trim();
  const url = input ? safeUrl(input) : "";
  if (input && !url) {
    $("review-error").textContent = "HTTP veya HTTPS bağlantısı gir.";
    return;
  }
  const prior = result.review;
  result.review = {status: $("review-status").value, note: $("review-note").value.trim(), url};
  if (scans.some((scan) => scan.id === job.id)
      && !setHistory(scans.map((scan) => scan.id === job.id ? structuredClone(job) : scan), "İnceleme kayda işlendi.")) {
    result.review = prior;
    $("review-error").textContent = "İnceleme kaydedilemedi. Tarayıcı depolamasını kontrol et.";
    return;
  }
  $("review-dialog").close();
  render();
});

$("compare-candidates").addEventListener("click", () => {
  const choices = ["baseline", "comparison", "third-candidate"].map((id) => scans.find((scan) => scan.id === $(id).value));
  const selected = choices.filter(Boolean);
  const output = $("candidate-matrix");
  output.hidden = true;
  if (!choices[0] || !choices[1] || new Set(selected.map((scan) => scan.username)).size !== selected.length) {
    $("candidate-message").textContent = "Karşılaştırmak için farklı kullanıcı adlarına ait iki veya üç kayıt seç.";
    return;
  }
  const sites = [...new Set(selected.flatMap((scan) => scan.results.map((row) => row.site)))].sort();
  const bySite = selected.map((scan) => new Map(scan.results.map((row) => [row.site, row])));
  const table = document.createElement("table");
  const header = table.createTHead().insertRow();
  for (const label of ["Platform", ...selected.map((scan) => "@" + scan.username)]) {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = label;
    header.append(cell);
  }
  const body = table.createTBody();
  for (const site of sites) {
    const row = body.insertRow();
    row.insertCell().textContent = site;
    for (const lookup of bySite) {
      const result = lookup.get(site);
      const cell = row.insertCell();
      const status = labels[result?.status] ?? "Kontrol edilmedi";
      const url = result?.status === "found" && safeUrl(result.url);
      if (url) cell.append(externalLink(url, status));
      else cell.textContent = status;
      if (result) {
        const review = document.createElement("small");
        review.textContent = reviewLabels.get(result.review?.status) ?? "İncelenmedi";
        cell.append(review);
      }
    }
  }
  output.replaceChildren(table);
  output.hidden = false;
  $("candidate-message").textContent = `${selected.length} aday · ${sites.length} platform`;
});

let previewRequest = 0;
$("preview-platforms").addEventListener("click", async () => {
  const username = $("username").value.trim();
  const sites = [...selection];
  const request = ++previewRequest;
  const output = $("platform-preview");
  if (!username || !sites.length) {
    output.textContent = "Önce kullanıcı adı yaz ve platform seç.";
    return;
  }
  output.textContent = "Biçimler kontrol ediliyor…";
  try {
    const result = await api("/api/platform-preview", {method: "POST", body: JSON.stringify({username, sites})});
    if (request !== previewRequest || username !== $("username").value.trim()
        || sites.length !== selection.size || !sites.every((site) => selection.has(site))) return;
    const incompatible = result.incompatible.length ? result.incompatible.join(", ") : "yok";
    output.textContent = `Biçime uymayanlar: ${incompatible}. ${result.no_rule.length} platform için biçim kuralı yok.`;
  } catch (error) {
    if (request === previewRequest && output.textContent) output.textContent = error.message;
  }
});
$("delete-scan").addEventListener("click", () => {
  const id = $("baseline").value;
  if (!id) {
    $("history-message").textContent = "Silmek istediğin kaydı önceki tarama listesinden seç.";
    return;
  }
  setHistory(scans.filter((scan) => scan.id !== id), "Tarama kaydı silindi.");
});

function describeChange(before, after) {
  if (before === "absent" && after === "found") return "Yeni eşleşme";
  if (before === "found" && after === "unknown") return "Artık doğrulanamıyor";
  if (before === "found" && after === "absent") return "Profil artık bulunamadı";
  if (after === "found") return "Eşleşme görüldü";
  return "Durum değişti";
}

$("compare-scans").addEventListener("click", () => {
  const before = scans.find((scan) => scan.id === $("baseline").value);
  const after = scans.find((scan) => scan.id === $("comparison").value);
  const list = $("comparison-results");
  list.replaceChildren();
  if (!before || !after || before.id === after.id || before.username !== after.username || before.started_at > after.started_at) {
    $("history-message").textContent = "Aynı kullanıcı adına ait iki farklı taramayı tarih sırasıyla seç.";
    return;
  }
  const oldRows = new Map(before.results.map((row) => [row.site, row.status]));
  const newRows = new Map(after.results.map((row) => [row.site, row.status]));
  for (const site of [...new Set([...oldRows.keys(), ...newRows.keys()])].sort()) {
    const left = oldRows.get(site), right = newRows.get(site);
    if (left === right) continue;
    const item = document.createElement("li");
    item.textContent = `${site} · ${describeChange(left, right)} · ${labels[left] ?? "Kontrol edilmedi"} → ${labels[right] ?? "Kontrol edilmedi"}`;
    list.append(item);
  }
  $("history-message").textContent = list.children.length ? `${list.children.length} platformda fark var.` : "Sonuç durumlarında fark yok.";
});

async function init() {
  try {
    const stored = JSON.parse(localStorage.getItem(historyKey) || "[]");
    if (Array.isArray(stored)) scans = stored.filter((scan) => typeof scan?.id === "string" && Array.isArray(scan.results)).slice(0, 20);
  } catch {
    $("history-message").textContent = "Yerel tarama kayıtları okunamadı.";
  }
  refreshHistory();
  try {
    const data = await api("/api/sites"); catalog = data.sites; popular = data.popular; selection = new Set(popular); buildPlatforms();
    showCatalog(data.catalog);
    const active = sessionStorage.getItem("sherlock-active");
    if (active) {
      try {
        job = await api(`/api/searches/${active}`);
        $("username").value = job.username;
        setUsernameSource(sourceLabels.has(job.source) ? job.source : "manual");
        render();
        poll();
      } catch {
        sessionStorage.removeItem("sherlock-active");
      }
    }
  } catch(e) { error("Platformlar yüklenemedi: " + e.message); $("search-button").disabled = true; }
}
init();
