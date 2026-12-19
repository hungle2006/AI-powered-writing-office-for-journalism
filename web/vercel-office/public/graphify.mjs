const REPO = "https://github.com/hungle2006/AI-powered-writing-office-for-journalism";
const PAGE = 12, RESULTS_PER_PAGE = 8, MAP_LIMIT_PER_SIDE = 4;
const $ = id => document.getElementById(id);
let snapshot = null, selected = -1, adj = [], loading = false;
let resultPage = 1, neighborLimit = PAGE, activeView = "list";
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
export {indexGraph, filterGraph, contextFor};

function status(text) { $("status").textContent = text; }
function metric(label, value) {
  const el = element("div", undefined, "metric");
  el.append(element("span", label), element("strong", number(value)));
  return el;
}
function resultButton(n, i) {
  const button = element("button", undefined, "result");
  button.type = "button";
  button.setAttribute("aria-current", String(i === selected));
  button.append(element("strong", n[0]), element("small", n[1] + (n[2] ? ":" + n[2] : "")));
  button.onclick = () => select(i, true);
  return button;
}
function renderList(focusFirst = false) {
  if (!snapshot) return;
  const query = $("search").value, group = $("group").value;
  const matches = filterGraph(snapshot, query, group);
  const pageCount = Math.max(1, Math.ceil(matches.length / RESULTS_PER_PAGE));
  resultPage = Math.min(pageCount, Math.max(1, resultPage));
  const offset = (resultPage - 1) * RESULTS_PER_PAGE;
  const visible = matches.slice(offset, offset + RESULTS_PER_PAGE);
  $("count").textContent = pageCount > 1
    ? number(offset + 1) + "–" + number(offset + visible.length) + " / " + number(matches.length) + " kết quả"
    : number(matches.length) + " kết quả";
  $("result-pages").hidden = pageCount === 1;
  $("prev-results").disabled = resultPage === 1;
  $("next-results").disabled = resultPage === pageCount;
  $("result-page").textContent = "Trang " + number(resultPage) + "/" + number(pageCount);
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
function renderNeighbors(edges, focusNew = false) {
  const visible = edges.slice(0,neighborLimit);
  const sections = [];
  const newlyShown = visible[neighborLimit-PAGE];
  let focusTarget;
  for (const [dir, label] of [["→","Liên kết đi từ thành phần này"],["←","Liên kết đến thành phần này"]]) {
    const group = visible.filter(edge => edge.direction === dir);
    if (!group.length) continue;
    const block = element("section", undefined, "relation-group");
    const rows = element("div", undefined, "relation-list");
    block.append(element("h3", label), rows);
    for (const edge of group) {
      const n = snapshot.nodes[edge.id], button = element("button", undefined, "neighbor");
      const mode = edge.confidence === "INFERRED" ? "Suy ra" : "Trích xuất";
      button.type = "button";
      button.append(element("strong", n[0]), element("small", mode + " · " + edge.relation + " · " + n[1]));
      button.onclick = () => select(edge.id, true);
      if (focusNew && edge === newlyShown) focusTarget = button;
      rows.append(button);
    }
    sections.push(block);
  }
  $("neighbors").replaceChildren(...(sections.length ? sections : [element("p", "Bản đồ không ghi nhận liên kết trực tiếp cho mục này.", "muted")]));
  $("more-neighbors").hidden = edges.length <= neighborLimit;
  if (focusTarget) focusTarget.focus();
}
// Keep both directions when the same symbol connects in both ways.
function mapEdges(edges, direction) {
  const unique = new Map();
  for (const edge of edges) {
    if (edge.direction !== direction) continue;
    const previous = unique.get(edge.id);
    if (!previous || (previous.confidence === "INFERRED" && edge.confidence !== "INFERRED")) {
      unique.set(edge.id, edge);
    }
  }
  return [...unique.values()].sort((a,b) => (a.confidence === "INFERRED") - (b.confidence === "INFERRED"));
}

function mapLane(edges, incoming) {
  const lane = element("section", undefined, "map-lane " + (incoming ? "incoming" : "outgoing"));
  const heading = element("h4");
  heading.append(element("span", incoming ? "Dẫn tới mục này" : "Đi từ mục này"), element("span", number(edges.length), "lane-count"));
  lane.append(heading);
  const stack = element("div", undefined, "map-stack");
  for (const edge of edges.slice(0, MAP_LIMIT_PER_SIDE)) {
    const [name, path] = snapshot.nodes[edge.id];
    const inferred = edge.confidence === "INFERRED";
    const button = element("button", undefined, "map-node" + (inferred ? " inferred" : ""));
    button.type = "button";
    button.title = path;
    button.append(element("strong", name), element("small", path.split("/").pop()),
      element("span", inferred ? "Suy ra" : "Trích xuất", "node-kind"));
    button.onclick = () => select(edge.id, true);
    stack.append(button);
  }
  lane.append(edges.length ? stack : element("p", "Không có liên kết", "lane-empty"));
  if (edges.length > MAP_LIMIT_PER_SIDE) {
    const more = element("button", "+" + number(edges.length - MAP_LIMIT_PER_SIDE) + " trong danh sách", "map-more");
    more.type = "button";
    more.onclick = () => {
      setView("list");
      $("show-list").focus();
    };
    lane.append(more);
  }
  return lane;
}

function renderMap() {
  if (selected < 0) return;
  const direct = adj[selected], current = snapshot.nodes[selected];
  const incoming = mapEdges(direct, "←"), outgoing = mapEdges(direct, "→");
  const focus = element("div", undefined, "map-focus");
  const arrows = [incoming, outgoing].map(edges => {
    const arrow = element("span", "→", "map-arrow");
    arrow.setAttribute("aria-hidden", "true");
    if (!edges.length) arrow.classList.add("inactive");
    return arrow;
  });
  focus.append(element("span", "Đang xem", "eyebrow"), element("strong", current[0]),
    element("small", current[1].split("/").pop()));
  $("map").replaceChildren(mapLane(incoming, true), arrows[0], focus, arrows[1], mapLane(outgoing, false));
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
function select(i, focus = false) {
  if (!snapshot?.nodes[i]) return;
  selected = i;
  neighborLimit = PAGE;
  $("selection-empty").hidden = true;
  $("selection").hidden = false;
  const n = snapshot.nodes[i], direct = adj[i];
  $("selected-name").textContent = n[0];
  $("selected").replaceChildren(openLink(n[1] + (n[2] ? ":L" + n[2] : ""),sourceLink(n[1],n[2])),
    element("span", number(direct.length) + " liên kết trực tiếp"));
  $("context").value = contextFor(snapshot,i,direct);
  renderNeighbors(direct);
  setView(activeView);
  renderList();
  if (focus) $("inspect-title").focus();
}
function clear() {
  snapshot = null; selected = -1; adj = [];
  activeView = "list"; resultPage = 1; neighborLimit = PAGE;
  $("workspace").hidden = true;
  $("selection").hidden = true;
  $("selection-empty").hidden = false;
  $("context-panel").open = false;
  for (const id of ["map","selected","results","neighbors","changed","metrics"]) $(id).replaceChildren();
  $("selected-name").textContent = "";
  $("context").value = "";
}
async function load() {
  if (loading) return;
  loading = true;
  $("reload").disabled = true;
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
    snapshot = data.snapshot;
    if (snapshot?.schema !== "office.graphify.web.v1" || !snapshot.nodes?.length) throw Error("Bản đồ không hợp lệ.");
    adj = indexGraph(snapshot);
    const groups = [...new Set(snapshot.nodes.map(n => n[3]))].sort((a,b) => a-b);
    $("metrics").replaceChildren(metric("Thành phần",snapshot.nodes.length),metric("Liên kết",snapshot.edges.length),
      metric("Nhóm",groups.length),metric("Nút đồ thị gốc",snapshot.total_nodes));
    $("revision").textContent = "Commit " + snapshot.commit.slice(0,12);
    $("freshness").textContent = data.freshness === "match" ? "Khớp bản đang triển khai" :
      data.freshness === "different" ? "Commit bản đồ khác bản đang triển khai" : "Chưa xác minh commit bản đang triển khai";
    $("source").href = REPO + "/commit/" + snapshot.commit;
    $("group").replaceChildren(new Option("Tất cả",""), ...groups.map(g => new Option("Nhóm " + g,String(g))));
    $("changed").replaceChildren(...(snapshot.changed.length ? snapshot.changed.map(path => openLink(path,sourceLink(path),"file-link")) :
      [element("p","Không có tệp thay đổi được ghi trong bản này.","muted")]));
    $("workspace").hidden = false;
    renderList();
    status("Đã tải bản đồ · " + $("freshness").textContent + " · Không gọi AI");
  } catch (e) {
    clear();
    status(e.message || "Không kết nối được.");
  } finally {
    loading = false;
    $("reload").disabled = false;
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
  $("more-neighbors").onclick = () => {neighborLimit += PAGE; renderNeighbors(adj[selected],true);};
  $("show-list").onclick = () => setView("list");
  $("show-map").onclick = () => setView("map");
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
