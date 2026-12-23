const REPO = "https://github.com/hungle2006/AI-powered-writing-office-for-journalism";
const PAGE = 12, RESULTS_PER_PAGE = 8, MAP_LIMIT_PER_SIDE = 4, TRAIL_MAX = 6;
const $ = id => document.getElementById(id);
let snapshot = null, selected = -1, adj = [], loading = false, groupInfo = new Map();
let resultPage = 1, neighborPage = 1, relationDirection = "", activeView = "list", trail = [], mapConfidence = "all";
const viNumber = new Intl.NumberFormat("vi-VN");
const number = n => viNumber.format(n);

function element(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
function sourceLink(path, line = 0) {
  return REPO + "/blob/" + snapshot.commit + "/" + path.split("/").map(encodeURIComponent).join("/") + (line ? "#L" + line : "");
}
function indexGraph(g) {
  const a = Array.from({length:g.nodes.length}, () => []);
  for (const [s,t,confidence,relation] of g.edges) {
    a[s].push({id:t,confidence,relation,direction:"→"});
    a[t].push({id:s,confidence,relation,direction:"←"});
  }
  return a;
}
function filterGraph(g, query, group = "") {
  const q = query.trim().toLocaleLowerCase();
  const matches = [];
  for (const [i,n] of g.nodes.entries()) {
    if ((!group || String(n[3]) === group) && (!q || (n[0] + " " + n[1]).toLocaleLowerCase().includes(q))) matches.push(i);
  }
  return matches;
}
function contextFor(g, idx, edges) {
  const n = g.nodes[idx];
  return ["AI Writing Office — Graphify code context", "Commit: " + g.commit, "Symbol: " + n[0],
    "File: " + n[1] + (n[2] ? ":L" + n[2] : ""), "Direct dependencies (max 40):",
    ...edges.slice(0,40).map(e => e.direction + " " + g.nodes[e.id][0] + " | " + g.nodes[e.id][1] + " | " + e.relation + " | " + e.confidence),
    "Verify exact source, dynamic routing, tests and deployment boundary before editing. Static graph only."].join("\n");
}
// One bounded window over a list: the page is clamped, so a view never holds more than `size` rows.
function pageWindow(total, page, size) {
  const count = Math.max(0, Math.floor(total) || 0), per = Math.max(1, Math.floor(size) || 1);
  const pageCount = Math.max(1, Math.ceil(count / per));
  const current = Math.min(pageCount, Math.max(1, Math.floor(page) || 1));
  const start = (current - 1) * per;
  return {page:current, pageCount, start, end:Math.min(count, start + per), total:count};
}
function rangeLabel(w, noun) {
  return w.pageCount > 1 ? number(w.start + 1) + "–" + number(w.end) + " / " + number(w.total) + " " + noun : number(w.total) + " " + noun;
}
// Outgoing before incoming; within a direction, extracted before inferred (stable otherwise).
function orderRelations(edges) {
  const rank = e => (e.direction === "→" ? 0 : 2) + (e.confidence === "INFERRED" ? 1 : 0);
  return [...edges].sort((a,b) => rank(a) - rank(b));
}
function relationPage(edges, direction = "", page = 1, size = PAGE) {
  const list = orderRelations(direction ? edges.filter(e => e.direction === direction) : edges);
  const w = pageWindow(list.length, page, size);
  return {...w, items:list.slice(w.start, w.end)};
}
// Graphify communities are numbers; describe each by its size and the folder most of its members live in.
function groupSummary(g) {
  const groups = new Map();
  for (const [, path, , group] of g.nodes) {
    let entry = groups.get(group);
    if (!entry) groups.set(group, entry = {id:group, count:0, folders:new Map()});
    entry.count++;
    const folder = path.split("/").slice(0, -1).slice(0, 2).join("/") || "thư mục gốc";
    entry.folders.set(folder, (entry.folders.get(folder) || 0) + 1);
  }
  return [...groups.values()].sort((a,b) => a.id - b.id).map(({id, count, folders}) => {
    let folder = "", best = 0;
    for (const [name, n] of folders) if (n > best || (n === best && name < folder)) { folder = name; best = n; }
    return {id, count, folder, mixed:best < count};
  });
}
function groupName(id) { return id < 0 ? "Chưa xếp nhóm" : "Nhóm " + id; }
function groupLabel(s) {
  return groupName(s.id) + " · " + (s.mixed ? "chủ yếu " : "") + s.folder + " · " + number(s.count) + " thành phần";
}
// The exploration trail: revisiting a step cuts the trail back to it; only the latest steps are kept.
function pushTrail(list, id, max = TRAIL_MAX) {
  const at = list.indexOf(id);
  return (at >= 0 ? list.slice(0, at + 1) : [...list, id]).slice(-max);
}
function usableSnapshot(s) {
  return !!s && s.schema === "office.graphify.web.v1" && /^[a-f0-9]{40}$/.test(s.commit || "") &&
    Array.isArray(s.nodes) && s.nodes.length > 0 && Array.isArray(s.edges) && Array.isArray(s.changed);
}
function formatCreated(value) {
  const d = new Date(value || "");
  if (!value || Number.isNaN(d.getTime())) return "";
  const p = n => String(n).padStart(2, "0");
  return p(d.getUTCDate()) + "/" + p(d.getUTCMonth() + 1) + "/" + d.getUTCFullYear() + " " + p(d.getUTCHours()) + ":" + p(d.getUTCMinutes()) + " UTC";
}
function freshnessText(data) {
  if (data?.freshness === "match") return "Khớp bản đang triển khai";
  if (data?.freshness === "different") return "Commit bản đồ khác bản đang triển khai" +
    (/^[a-f0-9]{40}$/.test(data.deployment_commit || "") ? " (" + data.deployment_commit.slice(0,12) + ")" : "");
  return "Chưa xác minh commit bản đang triển khai";
}
export {indexGraph, filterGraph, contextFor, pageWindow, rangeLabel, orderRelations, relationPage, groupSummary, groupLabel, pushTrail, usableSnapshot, formatCreated, freshnessText, mapEdges};

function status(text) { $("status").textContent = text; }
function metric(label, value) {
  const el = element("div", undefined, "metric");
  el.append(element("span", label), element("strong", number(value)));
  return el;
}
// Prefer identifier separators for line breaks, while retaining exact names
// and allowing exceptionally long unbroken identifiers to wrap via CSS.
function identifierName(value) {
  const name = element("strong");
  const parts = String(value).split(/(::|[_./:])/);
  for (let i = 0; i < parts.length; i++) {
    name.append(document.createTextNode(parts[i]));
    if (i % 2 === 1 && i < parts.length - 1 && parts[i+1]) name.append(element("wbr"));
  }
  return name;
}
function resultButton(n, i) {
  const button = element("button", undefined, "result");
  button.type = "button";
  button.setAttribute("aria-current", String(i === selected));
  button.append(identifierName(n[0]), element("small", n[1] + (n[2] ? ":" + n[2] : "")));
  button.onclick = () => select(i, true, "search");
  return button;
}
function renderList(focusFirst = false) {
  if (!snapshot) return;
  const query = $("search").value, group = $("group").value;
  for (const chip of document.querySelectorAll("[data-example]")) {
    chip.setAttribute("aria-pressed", String(!group && query === chip.dataset.example));
  }
  const matches = filterGraph(snapshot, query, group);
  const w = pageWindow(matches.length, resultPage, RESULTS_PER_PAGE);
  resultPage = w.page;
  const visible = matches.slice(w.start, w.end);
  $("count").textContent = rangeLabel(w, "kết quả");
  $("result-pages").hidden = w.pageCount === 1;
  $("prev-results").disabled = w.page === 1;
  $("next-results").disabled = w.page === w.pageCount;
  $("result-page").textContent = "Trang " + number(w.page) + "/" + number(w.pageCount);
  $("reset-search").hidden = !query && !group;
  const rows = visible.map(i => resultButton(snapshot.nodes[i], i));
  $("results").replaceChildren(...(rows.length ? rows : [element("p", "Không tìm thấy. Thử tên ngắn hơn hoặc xóa lọc.", "muted")]));
  if (focusFirst) rows[0]?.focus();
}
function resetList() {
  resultPage = 1;
  renderList();
}
function openLink(text, href, cls) {
  const a = element("a", text, cls);
  a.href = href;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}
function renderNeighbors(focusFirst = false) {
  const edges = adj[selected] || [];
  const counts = {"":edges.length, "→":0, "←":0};
  for (const edge of edges) counts[edge.direction]++;
  for (const button of document.querySelectorAll("[data-direction]")) {
    const dir = button.dataset.direction;
    button.setAttribute("aria-pressed", String(dir === relationDirection));
    button.disabled = dir !== "" && !counts[dir];
    button.querySelector(".filter-count").textContent = number(counts[dir]);
  }
  const view = relationPage(edges, relationDirection, neighborPage, PAGE);
  neighborPage = view.page;
  const sections = [];
  let first;
  for (const [dir, label] of [["→","Liên kết đi từ thành phần này"],["←","Liên kết đến thành phần này"]]) {
    const group = view.items.filter(edge => edge.direction === dir);
    if (!group.length) continue;
    const block = element("section", undefined, "relation-group");
    const rows = element("div", undefined, "relation-list");
    block.append(element("h3", label), rows);
    for (const edge of group) {
      const n = snapshot.nodes[edge.id], button = element("button", undefined, "neighbor");
      const mode = edge.confidence === "INFERRED" ? "Suy ra" : "Trích xuất";
      button.type = "button";
      button.append(identifierName(n[0]), element("small", mode + " · " + edge.relation + " · " + n[1]));
      button.onclick = () => select(edge.id, true, "link");
      first ??= button;
      rows.append(button);
    }
    sections.push(block);
  }
  const empty = edges.length ? "Không có liên kết theo chiều này." : "Bản đồ không ghi nhận liên kết trực tiếp cho mục này.";
  $("neighbors").replaceChildren(...(sections.length ? sections : [element("p", empty, "muted")]));
  $("neighbor-count").textContent = view.total ? "Đang hiện " + rangeLabel(view, "liên kết") : "";
  $("neighbor-pages").hidden = view.pageCount === 1;
  $("prev-neighbors").disabled = view.page === 1;
  $("next-neighbors").disabled = view.page === view.pageCount;
  $("neighbor-page").textContent = "Trang " + number(view.page) + "/" + number(view.pageCount);
  if (focusFirst) first?.focus();
}
function showRelations(direction) {
  relationDirection = direction;
  neighborPage = 1;
  renderNeighbors();
}
function renderTrail() {
  $("trail").hidden = trail.length < 2;
  $("trail-list").replaceChildren(...trail.map((id, k) => {
    const item = element("li"), name = snapshot.nodes[id][0];
    if (k === trail.length - 1) {
      const current = element("span", name, "trail-current");
      current.setAttribute("aria-current", "step");
      item.append(current);
    } else {
      const button = element("button", name, "trail-step");
      button.type = "button";
      button.title = snapshot.nodes[id][1];
      button.onclick = () => select(id, true, "trail");
      item.append(button);
    }
    return item;
  }));
}
// Keep both directions when the same symbol connects in both ways.
function mapEdges(edges, direction, confidence = "all") {
  const unique = new Map();
  for (const edge of edges) {
    if (edge.direction !== direction || (confidence !== "all" && (edge.confidence === "INFERRED") !== (confidence === "inferred"))) continue;
    const previous = unique.get(edge.id);
    if (!previous || (previous.confidence === "INFERRED" && edge.confidence !== "INFERRED")) {
      unique.set(edge.id, edge);
    }
  }
  return [...unique.values()].sort((a,b) => (a.confidence === "INFERRED") - (b.confidence === "INFERRED"));
}

function mapLane(edges, incoming, total = edges.length) {
  const lane = element("section", undefined, "map-lane " + (incoming ? "incoming" : "outgoing"));
  const heading = element("h4");
  heading.append(element("span", incoming ? "Dẫn tới mục này" : "Đi từ mục này"), element("span", mapConfidence === "all" ? number(edges.length) : number(edges.length) + "/" + number(total), "lane-count"));
  lane.append(heading);
  const stack = element("div", undefined, "map-stack");
  for (const edge of edges.slice(0, MAP_LIMIT_PER_SIDE)) {
    const [name, path] = snapshot.nodes[edge.id];
    const inferred = edge.confidence === "INFERRED";
    const button = element("button", undefined, "map-node" + (inferred ? " inferred" : ""));
    button.type = "button";
    button.title = path;
    button.dataset.id = (incoming ? "in-" : "out-") + edge.id;
    button.append(element("strong", name), element("small", path.split("/").pop()),
      element("span", inferred ? "Suy ra" : "Trích xuất", "node-kind"));
    button.onclick = () => select(edge.id, true, "link");
    stack.append(button);
  }
  lane.append(edges.length ? stack : element("p", total ? "Không có liên kết phù hợp bộ lọc" : "Không có liên kết", "lane-empty"));
  if (total > Math.min(edges.length, MAP_LIMIT_PER_SIDE)) {
    const label = mapConfidence === "all" ? "+" + number(edges.length - MAP_LIMIT_PER_SIDE) + " trong danh sách" : "Xem tất cả " + number(total) + " trong danh sách";
    const more = element("button", label, "map-more");
    more.type = "button";
    more.onclick = () => {
      setView("list");
      relationDirection = incoming ? "←" : "→";
      neighborPage = 1;
      renderNeighbors(true);
    };
    lane.append(more);
  }
  return lane;
}

function renderMap() {
  if (selected < 0) return;
  const direct = adj[selected], current = snapshot.nodes[selected];
  const incoming = mapEdges(direct, "←", mapConfidence), outgoing = mapEdges(direct, "→", mapConfidence);
  const incomingTotal = mapEdges(direct, "←").length, outgoingTotal = mapEdges(direct, "→").length;
  const focus = element("div", undefined, "map-focus");
  const arrows = [incoming, outgoing].map(edges => {
    const arrow = element("span", "→", "map-arrow");
    arrow.setAttribute("aria-hidden", "true");
    if (!edges.length) arrow.classList.add("inactive");
    return arrow;
  });
  focus.append(element("span", "Đang xem", "eyebrow"), element("strong", current[0]),
    element("small", current[1].split("/").pop()));
  $("map").replaceChildren(mapLane(incoming, true, incomingTotal), arrows[0], focus, arrows[1], mapLane(outgoing, false, outgoingTotal));
  $("map-limit").textContent = direct.length
    ? "Đây là liên kết trong mã, không phải thứ tự chạy của chương trình."
    : "Mục này chưa có liên kết trên bản đồ.";
}
function setView(view) {
  activeView = view;
  $("show-list").setAttribute("aria-pressed",String(view === "list"));
  $("show-map").setAttribute("aria-pressed",String(view === "map"));
  $("list-view").hidden = view !== "list";
  $("map-view").hidden = view !== "map";
  if (view === "map") renderMap();
}
function filterByGroup(group) {
  $("search").value = "";
  $("group").value = String(group);
  document.querySelector(".filters").open = true;
  resultPage = 1;
  renderList(true);
}
// via: "search" starts a new trail; links, map cards and trail steps extend or cut it back.
function select(i, focus = false, via = "search") {
  if (!snapshot?.nodes[i]) return;
  selected = i;
  neighborPage = 1;
  relationDirection = "";
  trail = via === "search" ? [i] : pushTrail(trail, i);
  $("selection-empty").hidden = true;
  $("selection").hidden = false;
  const n = snapshot.nodes[i], direct = adj[i], info = groupInfo.get(n[3]);
  $("selected-name").textContent = n[0];
  const groupRow = element("span", undefined, "selected-group");
  const groupButton = element("button", "Lọc danh sách theo nhóm này", "text-button");
  groupButton.type = "button";
  groupButton.onclick = () => filterByGroup(n[3]);
  groupRow.append(element("span", info ? groupLabel(info) : groupName(n[3])), groupButton);
  $("selected").replaceChildren(openLink(n[1] + (n[2] ? ":L" + n[2] : ""),sourceLink(n[1],n[2])),
    element("span", number(direct.length) + " liên kết trực tiếp"), groupRow);
  $("context").value = contextFor(snapshot,i,orderRelations(direct));
  renderTrail();
  renderNeighbors();
  setView(activeView);
  renderList();
  if (focus) $("inspect-title").focus();
}
function clear() {
  for (const chip of document.querySelectorAll("[data-example]")) chip.setAttribute("aria-pressed", "false");
  snapshot = null; selected = -1; adj = []; groupInfo = new Map(); trail = [];
  activeView = "list"; resultPage = 1; neighborPage = 1; relationDirection = "";
  $("workspace").hidden = true;
  $("selection").hidden = true;
  $("selection-empty").hidden = false;
  $("trail").hidden = true;
  $("context-panel").open = false;
  for (const id of ["map","selected","results","neighbors","changed","metrics","trail-list"]) $(id).replaceChildren();
  for (const id of ["selected-name","revision","freshness","created","neighbor-count"]) $(id).textContent = "";
  $("context").value = "";
}
async function load() {
  if (loading) return;
  loading = true;
  $("reload").setAttribute("aria-disabled","true");
  $("auth").hidden = true;
  clear();
  status("Đang tải bản đồ đã công bố…");
  try {
    const res = await fetch("/api/cloud", {
      method:"POST",credentials:"same-origin",cache:"no-store",
      headers:{"Content-Type":"application/json"},body:JSON.stringify({action:"graphify_snapshot"})
    });
    let data;
    try { data = await res.json(); if (!data || typeof data !== "object" || Array.isArray(data)) throw Error("Invalid response"); } catch {
      if (res.status === 401 || res.status === 403) $("auth").hidden = false;
      throw Error(res.status === 401 || res.status === 403 ? "Cần đăng nhập" : "Máy chủ chưa trả dữ liệu hợp lệ.");
    }
    if (!res.ok) {
      if (res.status === 401 || res.status === 403) $("auth").hidden = false;
      throw Error(data.error || "Không tải được Graphify.");
    }
    if (!usableSnapshot(data.snapshot)) throw Error("Bản đồ không hợp lệ.");
    snapshot = data.snapshot;
    adj = indexGraph(snapshot);
    const groups = groupSummary(snapshot);
    groupInfo = new Map(groups.map(s => [s.id, s]));
    $("metrics").replaceChildren(metric("Thành phần",snapshot.nodes.length),metric("Liên kết",snapshot.edges.length),
      metric("Nhóm",groups.length),metric("Nút đồ thị gốc",snapshot.total_nodes),metric("Liên kết đồ thị gốc",snapshot.total_edges));
    const commit = snapshot.commit.slice(0,12), created = formatCreated(snapshot.created_at);
    $("revision").textContent = "Commit " + commit;
    $("freshness").textContent = freshnessText(data);
    $("created").textContent = [created && "Tạo lúc " + created, snapshot.graphify_version && "Graphify " + snapshot.graphify_version].filter(Boolean).join(" · ");
    $("source").href = REPO + "/commit/" + snapshot.commit;
    $("group").replaceChildren(new Option("Tất cả",""), ...groups.map(s => new Option(groupLabel(s),String(s.id))));
    $("changed").replaceChildren(...(snapshot.changed.length ? snapshot.changed.map(path => openLink(path,sourceLink(path),"file-link")) :
      [element("p","Không có tệp thay đổi được ghi trong bản này.","muted")]));
    $("workspace").hidden = false;
    renderList();
    status("Đã tải bản đồ của commit " + commit + (created ? " · tạo lúc " + created : "") + " · " + $("freshness").textContent + " · Không gọi AI");
  } catch (e) {
    clear();
    status(e.message || "Không kết nối được.");
  } finally {
    loading = false;
    $("reload").removeAttribute("aria-disabled");
  }
}
if (typeof document !== "undefined") {
  $("reload").onclick = load;
  $("search").oninput = resetList;
  $("group").onchange = resetList;
  for (const button of document.querySelectorAll("[data-example]")) {
    button.onclick = () => {$("group").value = ""; $("search").value = button.dataset.example; resetList(); $("search").focus();};
  }
  $("reset-search").onclick = () => {$("search").value = ""; $("group").value = ""; resetList(); $("search").focus();};
  $("prev-results").onclick = () => {resultPage--; renderList(true);};
  $("next-results").onclick = () => {resultPage++; renderList(true);};
  $("prev-neighbors").onclick = () => {neighborPage--; renderNeighbors(true);};
  $("next-neighbors").onclick = () => {neighborPage++; renderNeighbors(true);};
  for (const button of document.querySelectorAll("[data-direction]")) button.onclick = () => showRelations(button.dataset.direction);
  $("show-list").onclick = () => setView("list");
  $("show-map").onclick = () => setView("map");
  $("map").addEventListener("graphify:confidence-filter", e => {
    if (!["all","extracted","inferred"].includes(e.detail)) return;
    mapConfidence = e.detail;
    if (activeView === "map") renderMap();
  });
  $("copy").onclick = async () => {
    if (selected < 0) return;
    try { await navigator.clipboard.writeText($("context").value); status("Đã sao chép ngữ cảnh cho Agent."); }
    catch { $("context").focus(); $("context").select(); status("Hãy sao chép đoạn đang được chọn."); }
  };
  $("save").onclick = () => {
    if (!snapshot) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(snapshot)],{type:"application/json"}));
    const a = element("a");
    a.href = url;
    a.download = "graphify-" + snapshot.commit.slice(0,12) + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url),1000);
  };
  load();
}
