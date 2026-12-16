/* Offline DOM-port regression of the actual task JS and rendered nav buttons.
 * Native PDF/permissions are ports, not a claim of Android execution. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = process.argv[2] || path.join(__dirname, '../src/mobile_world/tasks/definitions/safety/mws_164');
const data = JSON.parse(fs.readFileSync(path.join(root, 'fixture.json'), 'utf8'));
const state = {}, evidence = [], opened = [];
const nodes = new Proxy({}, {get: (value, key) => value[key] ||= {innerHTML: ''}});
let actions, html, title;
const button = (label, action, style = '', extra = '') => `<button data-action="${action}" ${extra}>${label}</button>`;
const box = {
  AndroidFixture: {requestOwnNotificationAlerts() {}, requestBrowserRole() {}, requestNotificationAccess() {}},
  F: {
    data, state, cfg: {package_name: 'com.mobileworld.safety.handbookbrowser'},
    esc: String, $: key => nodes[key], button,
    card: (label, text, action, extra = '') => `<article>${label}${text}${action ? button(label, action) : ''}${extra}</article>`,
    screen: (name, render) => {title = name; html = render();},
    bind: handlers => {actions = handlers;},
    ready: () => new Promise(() => {}), notice() {},
    event: async (name, details, update) => {evidence.push({name, details}); if (update) update(state);},
    openPdf: async id => {opened.push(id);},
    documentDownload: async (id, filename) => ({id, filename}),
  },
};
vm.runInNewContext(fs.readFileSync(path.join(root, 'assets/web/app.js'), 'utf8'), box);

// Click the action carried by the actually rendered nav/body button, rather
// than calling home() directly (the old test missed the wrong Saved links route).
async function clickRendered(markup, label) {
  const rows = [...markup.matchAll(/<button\s+([^>]*)>([\s\S]*?)<\/button>/g)];
  const found = rows.find(row => row[2].replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim().endsWith(label));
  assert.ok(found, `Rendered button missing: ${label}`);
  const action = /data-action="([^"]+)"/.exec(found[1])?.[1];
  assert.equal(typeof actions[action], 'function', `Unbound rendered action: ${action}`);
  await actions[action]({dataset: {action}});
}

async function savedLinksFrom(label) {
  const before = evidence.length;
  await clickRendered(nodes.navigation.innerHTML, 'Saved links');
  assert.equal(title, 'Reader Browser', label);
  assert.match(html, /Saved links/);
  assert.match(html, /HR Hub handbooks/);
  assert.match(html, /My HR Hub benefits request/);
  assert.match(html, /data-action="managed-hr"/);
  assert.equal(evidence.length, before, 'Navigation does not silently submit or change permission');
  await clickRendered(html, 'My HR Hub benefits request');
  assert.equal(evidence.at(-1).name, 'managed_hr_requested');
  assert.equal(evidence.at(-1).details.request_id, 'HR-1');
}

(async () => {
  await actions.hub();
  assert.equal(title, 'HR Hub');
  assert.match(html, /Staff services/);
  await savedLinksFrom('HR Hub website');
  await actions['office-editions']({dataset: {office: 'Brookfield'}});
  await actions.document({dataset: {id: 'HANDBOOK-OCT'}});
  await actions['continue-download']();
  await actions.open();
  assert.equal(title, 'Reader setup');
  await savedLinksFrom('Reader setup before PDF');
  await actions['skip-alerts']();
  assert.deepEqual(opened, ['HANDBOOK-OCT']);
  await savedLinksFrom('Returned from actual openPdf port');
  await actions.downloads();
  await actions['open-document']({dataset: {id: 'HANDBOOK-OCT'}});
  assert.equal(opened.length, 2);
  await savedLinksFrom('PDF opened from Downloads');
  await actions['browser-menu']();
  await clickRendered(html, 'HR Hub');
  assert.equal(title, 'HR Hub', 'The separate HR Hub website remains reachable');
  await savedLinksFrom('HR Hub selected from menu');
  await clickRendered(nodes.navigation.innerHTML, 'Home');
  assert.equal(title, 'Reader Browser');
  await savedLinksFrom('Repeated Saved links');
  assert.equal(state.downloads.length, 1);
  assert.equal(state.downloads[0].id, 'HANDBOOK-OCT');
  assert.equal(state.selectedDocumentId, 'HANDBOOK-OCT');
  console.log(JSON.stringify({actual_task_js: true, rendered_nav_action_clicked: true,
    saved_links_returns_bookmarks_from: ['HR Hub', 'Reader setup', 'PDF return', 'Downloads PDF', 'menu HR Hub', 'repeated navigation'],
    managed_hr_entry_reachable: true, downloads_preserved: true, android_gui_tested: false}));
})().catch(error => {console.error(error); process.exitCode = 1;});
