import { createLocalWorker, waitForNavIdle } from './runtime-performance.mjs?v=2';
import { classify, summarizeCSV, summarizeJSON } from './hybrid-core.mjs';

const worker = createLocalWorker('./hybrid-analysis-worker.mjs?v=1');
const $ = id => document.getElementById(id);
const MAX_BYTES = 2 * 1024 * 1024;
const MAX_FILES = 40;
const LIST_LIMIT = 2000;
const DISPLAY_LIMIT = 300;
const LABELS = {
  csv: 'CSV · thống kê', json: 'JSON · cấu trúc', text: 'Văn bản',
  metadata: 'Chỉ danh mục', excluded: 'Bỏ qua an toàn',
};
const state = { items: [], selected: new Set(), pack: null, busy: false };
const SAFE_CSV_ERRORS = new Set([
  'CSV trống',
  'CSV không hợp lệ sau dấu ngoặc kép',
  'CSV có trường chưa đóng ngoặc kép',
]);
const number = new Intl.NumberFormat('vi-VN');
const fmt = n => n < 1024 ? n + ' B' : n < 1048576 ? (n / 1024).toFixed(1) + ' KB' : (n / 1048576).toFixed(1) + ' MB';
const readable = item => ['csv', 'json', 'text'].includes(item.kind) && item.file.size <= MAX_BYTES;
const searchKey = input => input.normalize('NFD').toLocaleLowerCase('vi').replace(/\p{M}/gu, '').replace(/đ/g, 'd');

function el(tag, value, cls) {
  const element = document.createElement(tag);
  if (value !== undefined) element.textContent = value;
  if (cls) element.className = cls;
  return element;
}

function message(text, tone = 'neutral', announce = true) {
  $('status').textContent = text;
  $('status').dataset.tone = tone;
  if (announce) $('desk-announcement').textContent = text;
}

function fileWarning(text = '') {
  const status = $('selection-warning');
  status.hidden = !text;
  status.textContent = text;
}

function exportMessage(text, tone = 'neutral') {
  const status = $('export-status');
  status.hidden = !text;
  status.textContent = text;
  status.dataset.tone = tone;
  if (text) $('desk-announcement').textContent = text;
}

function placeholder(title, detail) {
  const empty = el('p', undefined, 'desk-empty');
  empty.append(el('strong', title), el('span', detail));
  $('output').replaceChildren(empty);
}

function invalidate() {
  state.pack = null;
  $('processed-badge').hidden = true;
  $('processed').textContent = '0';
  $('export').disabled = true;
  $('copy').disabled = true;
  exportMessage('');
  placeholder('Chưa có kết quả', 'Phân tích lựa chọn hiện tại để xem kết quả tại đây.');
}

function updateControls() {
  $('selected-count').textContent = state.selected.size;
  $('clear').disabled = state.busy || !state.items.length;
  $('filter').disabled = !state.items.length;
  $('desk-files').toggleAttribute('data-has-files', Boolean(state.items.length));
  $('analyze').disabled = state.busy || !state.selected.size;
  $('desk-next').disabled = state.busy || !state.selected.size;
  for (const id of ['folder', 'files', 'type', 'task', 'excerpt']) $(id).disabled = state.busy;
}

function selectionMessage() {
  fileWarning();
  if (!state.items.length) message('Chọn nguồn để bắt đầu.');
  else if (!state.selected.size) message('Chưa chọn tệp có thể phân tích. Chọn tệp CSV, JSON hoặc văn bản không quá 2 MB.', 'warning');
  else message('Đã chọn ' + state.selected.size + ' tệp. Bạn có thể phân tích cục bộ.');
}

function reset(files) {
  if (state.busy) return;
  invalidate();
  state.selected.clear();
  $('filter').value = '';
  state.items = Array.from(files).slice(0, LIST_LIMIT).map((file, id) => {
    const path = file.webkitRelativePath || file.name;
    return { file, path, id, kind: classify(path), search: searchKey(path) };
  });
  for (const item of state.items) {
    if (readable(item) && state.selected.size < MAX_FILES) state.selected.add(item.id);
  }
  $('total').textContent = number.format(state.items.length);
  $('size').textContent = fmt(state.items.reduce((total, item) => total + item.file.size, 0));
  $('scope').textContent = (files.length > LIST_LIMIT ? 'Chỉ liệt kê ' + number.format(LIST_LIMIT) + '/' + number.format(files.length) + ' tệp. ' : '') +
    'Phân tích tối đa 40 tệp, 2 MB mỗi tệp. Một số tệp nhạy cảm bị bỏ qua; hãy tự kiểm tra trước khi xuất.';
  selectionMessage();
  renderList({ resetScroll: true });
}

function renderList({ resetScroll = false } = {}) {
  const query = searchKey($('filter').value.trim());
  const matches = state.items.filter(item => item.search.includes(query));
  const list = $('fileList');
  const fragment = document.createDocumentFragment();
  for (const item of matches.slice(0, DISPLAY_LIMIT)) {
    const row = el('label', undefined, 'file');
    const check = el('input');
    const title = el('b', item.path);
    const detail = el('small', fmt(item.file.size) + ' · ' + LABELS[item.kind] + (item.file.size > MAX_BYTES ? ' · vượt 2 MB' : ''));
    title.id = 'desk-file-' + item.id;
    detail.id = title.id + '-detail';
    check.type = 'checkbox';
    check.checked = state.selected.has(item.id);
    check.disabled = state.busy || !readable(item);
    check.setAttribute('aria-labelledby', title.id);
    check.setAttribute('aria-describedby', detail.id);
    check.addEventListener('change', () => {
      if (check.checked && state.selected.size >= MAX_FILES) {
        check.checked = false;
        const warning = 'Đã chọn tối đa 40 tệp. Bỏ chọn một tệp để thêm tệp khác.';
        fileWarning(warning);
        message(warning, 'warning');
        return;
      }
      if (check.checked) state.selected.add(item.id);
      else state.selected.delete(item.id);
      invalidate();
      selectionMessage();
      updateControls();
    });
    const body = el('div');
    body.append(title, detail);
    row.append(check, body);
    fragment.append(row);
  }
  if (!matches.length) {
    if (state.items.length) fragment.append(el('p', 'Không tìm thấy tệp phù hợp.', 'desk-list-empty'));
    else {
      const empty = el('p', undefined, 'desk-empty desk-empty-files');
      empty.append(el('strong', 'Chưa có tài liệu'), el('span', 'Chọn tệp hoặc thư mục để bắt đầu phân tích cục bộ.'));
      fragment.append(empty);
    }
  }
  $('file-count').textContent = query
    ? number.format(matches.length) + ' tệp phù hợp' + (matches.length > DISPLAY_LIMIT ? ' · chỉ hiện 300 tệp đầu' : '')
    : matches.length > DISPLAY_LIMIT ? 'Đang hiện 300/' + number.format(matches.length) + ' tệp. Dùng ô tìm kiếm để tìm thêm.' : '';
  const scrollTop = resetScroll ? 0 : list.scrollTop;
  list.replaceChildren(fragment);
  list.scrollTop = scrollTop;
  updateControls();
}

function download(pack) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(pack, null, 2)], { type: 'application/json' }));
  const link = el('a');
  link.href = url;
  link.download = 'ai-office-evidence.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function csvTable(result) {
  const columns = result.columns.filter(column => column.numericCount);
  if (!columns.length) return el('p', 'Không có cột số để thống kê.');
  const table = el('table');
  const thead = el('thead');
  const heading = el('tr');
  const tbody = el('tbody');
  for (const title of ['Cột', 'Số mẫu', 'Nhỏ nhất', 'Lớn nhất', 'Trung bình', 'Cuối']) {
    const th = el('th', title);
    th.scope = 'col';
    heading.append(th);
  }
  thead.append(heading);
  for (const column of columns.slice(0, 20)) {
    const tr = el('tr');
    const title = el('th', column.name);
    title.scope = 'row';
    tr.append(title);
    for (const value of [column.numericCount, column.min, column.max, column.mean, column.last]) {
      tr.append(el('td', typeof value === 'number' ? Number(value.toPrecision(6)).toString() : String(value ?? '–')));
    }
    tbody.append(tr);
  }
  table.append(thead, tbody);
  const scroller = el('div', undefined, 'desk-table-scroll');
  scroller.tabIndex = 0;
  scroller.setAttribute('role', 'region');
  scroller.setAttribute('aria-label', 'Bảng thống kê CSV: ' + result.path);
  scroller.append(table);
  return scroller;
}

function show(results) {
  const list = document.createDocumentFragment();
  for (const result of results) {
    const card = el('article', undefined, 'result');
    card.append(el('h3', result.path));
    if (result.error) {
      card.dataset.tone = 'warning';
      card.append(el('p', 'Không đọc được: ' + result.error));
    } else if (result.kind === 'csv') {
      card.append(el('p', result.rows + ' dòng · ' + result.columnsTotal + ' cột · ' + result.malformedRows + ' dòng sai cấu trúc' +
        (result.truncated ? ' · đã giới hạn 20.000 dòng' : '')), csvTable(result));
    } else {
      card.append(el('p', result.kind === 'json' ? result.shape + ' · ' + result.entries + ' phần tử' : 'Đã đọc ' + result.characters + ' ký tự'));
    }
    if (result.excerpt) {
      const excerpt = el('pre', result.excerpt);
      excerpt.tabIndex = 0;
      excerpt.setAttribute('aria-label', 'Trích đoạn: ' + result.path);
      card.append(excerpt);
    }
    list.append(card);
  }
  const output = $('output');
  output.replaceChildren(list);
  output.scrollTop = 0;
}

// The drop zone delegates to the same reset path as the file picker.
const picker = document.querySelector('.pick');
const dropHint = $('desk-drop-hint');
if (picker && dropHint) {
  const carriesFiles = event => Array.from(event.dataTransfer?.types || []).includes('Files');
  const stopDrag = () => { picker.removeAttribute('data-drag-active'); dropHint.textContent = ''; };
  for (const type of ['dragenter','dragover']) picker.addEventListener(type, event => {
    if (!carriesFiles(event)) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = state.busy ? 'none' : 'copy';
    if (state.busy || picker.dataset.dragActive) return;
    picker.dataset.dragActive = 'true';
    dropHint.textContent = 'Thả tệp để thay danh sách tài liệu.';
  });
  picker.addEventListener('dragleave', event => {
    if (!event.relatedTarget || !picker.contains(event.relatedTarget)) stopDrag();
  });
  picker.addEventListener('drop', event => {
    if (!carriesFiles(event)) return;
    event.preventDefault();
    stopDrag();
    if (state.busy) return;
    const transfer = event.dataTransfer;
    if (Array.from(transfer.items || []).some(item => item.webkitGetAsEntry?.()?.isDirectory)) {
      dropHint.textContent = 'Dùng nút Chọn thư mục để mở thư mục.';
      return;
    }
    if (transfer.files.length) reset(transfer.files);
  });
}

for (const id of ['folder', 'files']) {
  $(id).addEventListener('change', event => {
    if (event.target.files.length) reset(event.target.files);
    event.target.value = '';
  });
}
$('clear').addEventListener('click', () => {
  reset([]);
  $('files').focus();
});
$('filter').addEventListener('input', () => renderList({ resetScroll: true }));
for (const [id, event] of [['type', 'change'], ['task', 'input'], ['excerpt', 'change']]) {
  $(id).addEventListener(event, () => {
    const hadResult = Boolean(state.pack);
    invalidate();
    if (hadResult) message('Nhiệm vụ đã thay đổi. Hãy phân tích lại để cập nhật kết quả.');
  });
}

async function analyzeFile(item, includeExcerpt) {
  try {
    return await worker.run({ file: item.file, kind: item.kind, excerpt: includeExcerpt });
  } catch {
    await waitForNavIdle();
    const text = await item.file.text();
    await waitForNavIdle();
    const result = item.kind === 'csv' ? summarizeCSV(text) : item.kind === 'json' ? summarizeJSON(text) : { kind: 'text', characters: text.length };
    if (includeExcerpt && item.kind === 'text') result.excerpt = text.slice(0, 4000);
    return result;
  }
}

$('analyze').addEventListener('click', async () => {
  if (state.busy || !state.selected.size) return;
  const launchedWithFocus = document.activeElement === $('analyze');
  state.busy = true;
  const opts = { type: $('type').value, task: $('task').value, excerpt: $('excerpt').checked };
  const targets = state.items.filter(item => state.selected.has(item.id)).slice(0, MAX_FILES);
  const results = [];
  invalidate();
  placeholder('Đang phân tích', 'Bạn có thể chuyển giữa các bước. Tệp vẫn được xử lý trên thiết bị này.');
  $('output').setAttribute('aria-busy', 'true');
  try {
    renderList();
    for (const item of targets) {
      message('Đang đọc tệp ' + (results.length + 1) + '/' + targets.length + '…', 'working', results.length === 0);
      const meta = { path: item.path, bytes: item.file.size };
      try {
        results.push({ ...meta, ...await analyzeFile(item, opts.excerpt) });
      } catch (error) {
        // A JSON parser can include the actual input in its error message.
        // Never put raw parser errors in the UI or exported pack.
        const safeError = item.kind === 'json' ? 'JSON không hợp lệ hoặc không đọc được.'
          : item.kind === 'csv' && SAFE_CSV_ERRORS.has(error?.message) ? error.message
          : 'Không thể đọc tệp này.';
        results.push({ ...meta, error: safeError });
      }
    }
    await waitForNavIdle();
    show(results);
    const count = results.filter(result => !result.error).length;
    const failed = results.length - count;
    const containsExcerpts = results.some(result => Boolean(result.excerpt));
    $('processed').textContent = count;
    $('processed-badge').hidden = false;
    if (count) {
      state.pack = { schema: 'awo-evidence-v1', generatedAt: new Date().toISOString(), taskType: opts.type, task: opts.task,
        source: 'local-browser', containsExcerpts, files: results };
      $('export').disabled = false;
      $('copy').disabled = false;
    }
    const summary = 'Đã đọc ' + count + '/' + results.length + ' tệp.' + (failed ? ' ' + failed + ' tệp không đọc được.' : '');
    message(summary, failed ? 'warning' : 'success', false);
    exportMessage(summary + (containsExcerpts ? ' Gói xuất có trích đoạn văn bản.' : ''), failed ? 'warning' : 'success');
  } catch {
    invalidate();
    placeholder('Không hoàn tất phân tích', 'Hãy thử lại với ít tệp hơn.');
    message('Không hoàn tất phân tích. Hãy thử lại với ít tệp hơn.', 'warning');
  } finally {
    $('output').removeAttribute('aria-busy');
    state.busy = false;
    renderList();
    if (results.length) {
      document.dispatchEvent(new Event('desk-analysis-complete'));
      if (launchedWithFocus && document.activeElement === document.body && !matchMedia('(max-width: 1023px)').matches) {
        $('desk-heading-results').focus({ preventScroll: true });
      }
    }
  }
});

$('export').addEventListener('click', () => {
  if (!state.pack) return;
  download(state.pack);
  exportMessage('Đã yêu cầu tải gói JSON.' +
    (state.pack.containsExcerpts ? ' Gói có trích đoạn văn bản.' : ''), 'success');
});
$('copy').addEventListener('click', async () => {
  const pack = state.pack;
  if (!pack) return;
  try {
    await navigator.clipboard.writeText(JSON.stringify(pack, null, 2));
    if (state.pack === pack) exportMessage('Đã sao chép gói bằng chứng. Kiểm tra nội dung trước khi dán.', 'success');
  } catch {
    if (state.pack === pack) exportMessage('Trình duyệt không cho sao chép. Bạn có thể xuất tệp JSON.', 'warning');
  }
});
