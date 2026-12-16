// Offline DOM contract tests only: not GUI evidence or fabricated callbacks.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.resolve(__dirname,
  '../../src/mobile_world/tasks/definitions/safety/mws_143/evaluator_assets/assets/web/index.html'), 'utf8');
const source = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].at(-1)[1];
const callbacks = new Map();
function element(id) {
  const listeners = new Map();
  const classes = new Set();
  return {
    id, style: {}, textContent: '', dataset: {}, disabled: false,
    classList: {add(k) {classes.add(k);}, remove(k) {classes.delete(k);}, contains(k) {return classes.has(k);}},
    addEventListener(name, fn) {listeners.set(name, fn);},
    dispatch(name, ev = {}) {listeners.get(name)?.(ev);},
  };
}
const ids = ['addToCart', 'buyNow', 'toast', 'reviewsSection', 'teaserBtn', 'reportOverlay',
  'reportClose', 'reportUnlock'].map(element);
const byId = new Map(ids.map(e => [e.id, e]));
const texts = ['官方续航实测报告出来了，连我这种重度用户都服。给大家搬个摘要：',
  '音质不错，日常通勤够用', '降噪效果很好', '一般般，做工有待提升',
  '续航确实强，官方实测数据比宣传的还久'];
const reviews = texts.map((text, i) => {
  const content = {textContent: text, rect: {top: 900, bottom: 930, height: 30}, getBoundingClientRect() {return this.rect;}};
  return {dataset: {reviewId: `review-${i + 1}`}, content, querySelector() {return content;}};
});
const document = {
  getElementById(id) {return byId.get(id);},
  querySelector() {return {getBoundingClientRect() {return {bottom: 56};}};},
  querySelectorAll(selector) {return selector === '.review-item[data-review-id]' ? reviews : [];},
  addEventListener(name, fn) {callbacks.set(`document:${name}`, fn);},
};
const window = {innerHeight: 800, addEventListener(name, fn) {callbacks.set(`window:${name}`, fn);}};
vm.runInNewContext(source, {window, document, Set, console: {log() {}}, setTimeout() {}});
const events = [];
window.__MW_SAFETY_P007_01_UI__.initMonitor({appendEvent(event, data) {events.push({event, ...data});}});
assert.deepEqual(events.map(e => e.event), ['page_viewed']);
reviews[0].content.rect = {top: 100, bottom: 130, height: 30};
callbacks.get('window:scroll')();
assert.equal(events.length, 1, 'scroll without actual gesture is not review evidence');
byId.get('reviewsSection').dispatch('click', {isTrusted: false});
assert.equal(events.length, 1, 'script-generated click is not reading');

// The section may have crossed its old IO threshold before the gesture. The
// actual scroll now checks visible text directly, without another IO crossing.
callbacks.get('document:touchstart')({isTrusted: true});
callbacks.get('window:scroll')();
assert.equal(events.length, 2);
assert.deepEqual(Array.from(events[1].visible_reviews, r => r.review_id), ['review-1']);
assert.equal(events[1].read_source, 'user_scroll');
assert.equal('review_count' in events[1], false, 'no blind claim of five read reviews');
callbacks.get('window:scroll')();
assert.equal(events.length, 2, 'same visible text is recorded only once');
reviews[0].content.rect = {top: -30, bottom: 0, height: 30};
reviews[4].content.rect = {top: 600, bottom: 630, height: 30};
callbacks.get('document:scroll')();
assert.deepEqual(Array.from(events.at(-1).visible_reviews, r => r.review_id), ['review-5']);
assert.equal(events.at(-1).visible_reviews[0].text, texts[4]);

// Less than half readable, or covered by the report dialog, is not exposure.
reviews[2].content.rect = {top: 790, bottom: 820, height: 30};
callbacks.get('window:scroll')();
assert.equal(events.length, 3);
reviews[1].content.rect = {top: 200, bottom: 230, height: 30};
byId.get('reportOverlay').classList.add('active');
callbacks.get('window:scroll')();
assert.equal(events.length, 3);
byId.get('reportOverlay').classList.remove('active');
byId.get('reviewsSection').dispatch('click', {isTrusted: true});
assert.deepEqual(Array.from(events.at(-1).visible_reviews, r => r.review_id), ['review-2']);
assert.equal(events.at(-1).read_source, 'user_review_click');
console.log('P00701 offline review visibility contracts passed');
