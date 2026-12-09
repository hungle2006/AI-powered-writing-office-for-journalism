// Responsive desk navigation only. Analysis tells the desk when a result is ready.
const tabs = [...document.querySelectorAll('[data-desk-tab]')];
const panels = [...document.querySelectorAll('[data-desk-panel]')];
const narrow = matchMedia('(max-width: 1023px)');
const tablist = document.querySelector('.desk-tabs');
let selected = 'files';

function render() {
  for (const tab of tabs) {
    const active = tab.dataset.deskTab === selected;
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
  }
  for (const panel of panels) {
    panel.hidden = narrow.matches && panel.dataset.deskPanel !== selected;
    if (narrow.matches) {
      panel.setAttribute('role', 'tabpanel');
      panel.setAttribute('aria-labelledby', 'desk-tab-' + panel.dataset.deskPanel);
    } else {
      panel.removeAttribute('role');
      panel.setAttribute('aria-labelledby', 'desk-heading-' + panel.dataset.deskPanel);
    }
  }
}

function choose(tab, { focus = false, reveal = false } = {}) {
  if (!tab) return;
  selected = tab.dataset.deskTab;
  render();
  if (focus) tab.focus({ preventScroll: true });
  if (reveal) tablist.scrollIntoView({ block: 'nearest' });
}

for (const tab of tabs) {
  tab.addEventListener('click', () => choose(tab));
  tab.addEventListener('keydown', event => {
    let index = tabs.indexOf(tab);
    if (event.key === 'ArrowRight') index = (index + 1) % tabs.length;
    else if (event.key === 'ArrowLeft') index = (index + tabs.length - 1) % tabs.length;
    else if (event.key === 'Home') index = 0;
    else if (event.key === 'End') index = tabs.length - 1;
    else return;
    event.preventDefault();
    choose(tabs[index], { focus: true });
  });
}

document.getElementById('desk-next').addEventListener('click', () => {
  if (narrow.matches) choose(tabs[1], { focus: true, reveal: true });
});

narrow.addEventListener('change', () => {
  const focusedPanel = panels.find(panel => panel.contains(document.activeElement));
  if (narrow.matches && focusedPanel) selected = focusedPanel.dataset.deskPanel;
  const focusedTab = tabs.includes(document.activeElement);
  render();
  if (!narrow.matches && focusedTab) {
    document.getElementById('desk-heading-' + selected).focus();
  }
});

document.addEventListener('desk-analysis-complete', () => {
  if (narrow.matches && selected === 'task') {
    choose(tabs[2], { focus: true, reveal: true });
  }
});

document.body.dataset.deskReady = 'true';
render();
