const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname, '..', 'privAI.html'), 'utf8');
const script = html.match(/<script id="answer-ui">([\s\S]*?)<\/script>/)[1];
class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.className = ''; this.textContent = '';
    this.classList = {add: name => {this.className += ' ' + name;}}; }
  append(el) { this.children.push(el); }
  replaceChildren() { this.children = []; this.textContent = ''; }
}
const context = {document: {createElement: tag => new Element(tag)}};
vm.runInNewContext(script, context);
const ui = context.AnswerUI;
const sources = [{source: 'roles.md', heading: '역할'}];
const missing = ['Other의 역할 (검색 근거 부족)'];
const verification = {method: 'deterministic_requirement_copy', passed: null, missing_items: missing};
const text = '검색된 Wiki 원문에서 확인한 항목:\n- Tool의 역할: API\n  [출처: roles.md#역할]\n\n확인하지 못한 항목:\n- Other의 역할 (검색 근거 부족)\n질문 전체가 해결된 것은 아닙니다.';
const flatten = node => [node.textContent, ...node.children.map(flatten)].join('\n');

test('original download is shown only for registered upload identities', () => {
  const good = 'Uploads/test-0123456789.md';
  const other = 'Uploads/../test-0123456789.md';
  const out = new Element('div');
  ui.render(out, '답변', null, [{source:good,heading:'PDF 2페이지'}, {source:other,heading:'제목'}],
    new Map([[good, '시험성적서.pdf'], [other, '표시만']]));
  const find = node => [...(node.tag === 'a' ? [node.href] : []), ...node.children.flatMap(find)];
  assert.deepEqual(find(out), ['/documents/original/test-0123456789.md']);
  assert.match(flatten(out), /시험성적서.pdf · PDF 2페이지/);
});

test('qualified battery copy preserves target and caution as partial evidence', () => {
  const missing = ['원문 기록을 넘는 확정 판매 사양·보장 여부'];
  const text = '검색된 Wiki 원문에서 확인한 항목:\n- 배터리 목표·사양 관련 원문:\n배터리 운용 목표는 7시간이다. 개발 설계 기준이며 최종 사양 확인이 필요하다.\n[출처: product.md#사양]\n\n확인하지 못한 항목:\n- ' + missing[0] + '\n확인한 항목만 답했으며 질문 전체가 해결된 것은 아닙니다.';
  const p = ui.plan(text, {method: 'deterministic_requirement_copy', passed: null, missing_items: missing}, [{source:'product.md',heading:'사양'}]);
  assert.equal(p.kind, 'partial');
  assert.match(p.confirmed, /목표는 7시간/);
  assert.match(p.confirmed, /최종 사양 확인/);
  assert.equal(p.missing.length, 1);
  assert.ok(!p.confirmed.includes('확인하지 못한 항목:'));
});

test('feature comparison copy keeps original ownership and negative conditions visible', () => {
  const missing = ['원문에 없는 기능 차이는 추정하지 않음'];
  const original = '제품 B는 제품 A의 기능에 태그 탐지를 추가했다.\n제품 A의 태그 지원 여부는 확정하지 않는다.';
  const text = '검색된 Wiki 원문에서 확인한 항목:\n- 추가 기능 비교 관련 원문:\n' + original + '\n[출처: features.md#기능]\n\n확인하지 못한 항목:\n- ' + missing[0] + '\n확인한 항목만 답했으며 질문 전체가 해결된 것은 아닙니다.';
  const p = ui.plan(text, {method:'deterministic_requirement_copy',passed:null,missing_items:missing}, [{source:'features.md',heading:'기능'}]);
  assert.equal(p.kind, 'partial');
  assert.ok(p.confirmed.includes(original));
  assert.ok(!p.confirmed.includes('제품 A는 제품 B의 기능에'));
  assert.equal(p.missing.length, 1);
});

test('partial copy splits confirmed evidence without calling full answer verified', () => {
  const p = ui.plan(text, verification, sources);
  assert.equal(p.kind, 'partial');
  assert.ok(p.confirmed.includes('Tool의 역할: API'));
  assert.ok(!p.confirmed.includes('Other의 역할'));
  assert.match(p.scope, /전체가 해결된 것은 아닙니다/);
});
test('role conflict labels are preserved', () => {
  const p = ui.plan(text, {...verification, missing_items: ['Other의 역할 (원문 값 충돌)']}, sources);
  assert.match(p.missing[0], /원문 값 충돌/);
});
test('failed verification never promotes copied content to confirmed', () => {
  const p = ui.plan(text, {...verification, passed: false}, sources);
  assert.equal(p.kind, 'blocked'); assert.equal(p.confirmed, '');
});
test('model text imitating headings is not recognized as verified source extraction', () => {
  const p = ui.plan(text, {passed: null, method: 'source_attached_semantic_review_needed'}, sources);
  assert.equal(p.kind, 'review'); assert.equal(p.confirmed, '');
});
test('missing sources or unsupported body layout do not get a confirmed heading', () => {
  assert.equal(ui.plan(text, verification, []).confirmed, '');
  assert.equal(ui.plan('그냥 답변', verification, sources).confirmed, '');
  assert.equal(ui.plan('검색된 Wiki 원문에서 확인한 항목:\n응답 중단', verification, sources).confirmed, '');
});
test('full copy still states limitations instead of universal accuracy', () => {
  const p = ui.plan('검색된 Wiki 원문에서 확인한 항목:\n- Tool: API', {...verification, passed: true, missing_items: []}, sources);
  assert.equal(p.kind, 'copied'); assert.match(p.scope, /보장하지 않습니다/);
});
test('numeric success is not labeled full semantic verification', () => {
  const p = ui.plan('숫자 답변', {passed: true, method: 'numeric_subset_semantic_review_needed'}, sources);
  assert.equal(p.kind, 'review'); assert.match(p.scope, /전체의 의미 정확성을 보장하지 않습니다/);
});
test('missing arrays and malformed issues cannot crash the renderer', () => {
  const out = new Element('div');
  ui.render(out, '안내', {passed: false, issues: null, missing_items: 'not-an-array'}, null);
  assert.match(flatten(out), /답변 보류/);
});
test('HTML and untrusted sources are always text and raw answer remains accessible', () => {
  const out = new Element('div');
  ui.render(out, '<img src=x onerror=alert(1)>', {passed: null}, [{source: '<script>', heading: '제목'}]);
  assert.match(flatten(out), /<img/);
  assert.match(flatten(out), /전체 응답 원문 보기/);
  assert.equal(out.children.filter(x => x.tag === 'img' || x.tag === 'script').length, 0);
});
test('CRLF source copy is supported and full original stays unmodified', () => {
  const raw = text.replace(/\n/g, '\r\n'); const out = new Element('div');
  ui.render(out, raw, verification, sources);
  assert.equal(out.children.at(-1).children.at(-1).textContent, raw);
  assert.match(flatten(out), /원문에서 확인한 내용/);
});
test('only Korean UI labels are present in the presentation script', () => {
  assert.ok(!/[\u3040-\u30ff]/u.test(script));
});

const noEvidence = '요청한 판단을 뒷받침하는 명시적 근거를 확인하지 못했습니다.\n\n기존 속도표로 USB 이전 후 결과를 보장하지 않습니다.\n\n확인하지 못한 항목:\n- Other의 역할 (검색 근거 부족)\n확인한 항목만 답했으며 질문 전체가 해결된 것은 아닙니다.';
test('no copied facts gets an insufficient-evidence label, not a partial answer', () => {
  const p = ui.plan(noEvidence, verification, []);
  assert.equal(p.kind, 'insufficient'); assert.equal(p.confirmed, '');
  assert.match(p.label, /근거 부족/); assert.ok(!p.label.includes('부분 답변'));
  assert.match(p.scope, /확인된 원문 항목이 없습니다/);
});
test('known missing footer appears once outside collapsed details; raw is preserved', () => {
  const out = new Element('div');
  ui.render(out, noEvidence, verification, []);
  const visible = out.children.filter(x => x.tag !== 'details').map(flatten).join('\n');
  assert.equal(visible.split(missing[0]).length - 1, 1);
  assert.ok(!visible.includes('확인하지 못한 항목:'));
  assert.match(visible, /USB 이전 후/);
  assert.equal(out.children.at(-1).children.at(-1).textContent, noEvidence);
});
test('unrecognized footer prose must not be silently hidden', () => {
  const raw = noEvidence + '\n추가 경고를 꼭 읽어주세요.';
  assert.equal(ui.plan(raw, verification, []).displayText, raw);
});
test('missing citations cannot promote a heading imitation to confirmed facts', () => {
  const p = ui.plan(text, verification, []);
  assert.equal(p.kind, 'insufficient'); assert.equal(p.confirmed, '');
});
test('failed verification keeps its blocked label and full explanation', () => {
  const p = ui.plan(noEvidence, {...verification, passed: false}, []);
  assert.equal(p.kind, 'blocked'); assert.equal(p.displayText, noEvidence);
});
