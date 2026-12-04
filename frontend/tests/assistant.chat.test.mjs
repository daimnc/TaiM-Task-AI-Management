// Stage 2B: exercise the active legacy mock and the real Assistant page without a browser.
import test from 'node:test';
import assert from 'node:assert/strict';
import { api } from '../js/api/client.js';
import { CONFIG } from '../js/config.js';
import page from '../js/pages/assistant.js';

const tick = () => new Promise(resolve => setTimeout(resolve, 0));
const XSS = '<img src=x onerror=alert(1)>';

function setup() {
  const reg = {};
  const fresh = () => ({
    _html: '', innerHTML: '', textContent: '', value: '', checked: false,
    disabled: false, inert: false, scrollTop: 0, scrollHeight: 10,
    onclick: null, oninput: null, onsubmit: null, dataset: {},
    classList: { add() {}, remove() {} },
    focus() {},
    querySelector(selector) { return selector === 'input[name="message"]' ? reg['#message'] : null; }
  });
  const prompts = [0, 1, 2].map(i => {
    const button = fresh(); button.dataset.prompt = String(i); return button;
  });
  const el = {
    _html: '',
    get innerHTML() { return this._html; },
    set innerHTML(value) {
      this._html = value;
      for (const id of ['#chat', '#assistant-form', '#message', '#ai-consent', '#clear-chat', '#char-count', '#source', '#notice']) {
        reg[id] = fresh();
      }
      reg['#assistant-form'].querySelector = selector => {
        if (selector === 'input[name="message"]') return reg['#message'];
        if (selector === 'button[type="submit"]') return reg['#send-button'];
        return null;
      };
      reg['#send-button'] = fresh();
      reg['#ai-consent'].disabled = /id="ai-consent" disabled/.test(value);
    },
    querySelector(selector) { return reg[selector] ?? null; },
    querySelectorAll(selector) { return selector === '[data-prompt]' ? prompts : []; }
  };
  const calls = [];
  let respond = async () => ({ reply: 'A safe sample response.', source: 'rule-based', mock: false, aiGenerated: false, notice: 'Rule-based response.' });
  api.askAssistant = async body => { calls.push(body); return respond(body); };
  page.render(el);
  return { el, reg, calls, prompts, setRespond(fn) { respond = fn; } };
}

test('active legacy mock returns the complete browser-demo response contract', async () => {
  const previous = CONFIG.USE_MOCK;
  CONFIG.USE_MOCK = true;
  try {
    const result = await api.askAssistant({ message: 'What should I work on first?', history: [], aiConsent: false });
    assert.equal(typeof result.reply, 'string');
    assert.equal(result.mock, true);
    assert.equal(result.aiGenerated, false);
    assert.equal(result.source, 'mock-client');
    assert.match(result.notice, /No backend or external AI provider was contacted/);
  } finally {
    CONFIG.USE_MOCK = previous;
  }
});

test('real-mode page explains provider processing and starts with consent unchecked', () => {
  const { el, reg } = setup();
  assert.match(el.innerHTML, /Allow AI processing for this conversation/);
  assert.match(el.innerHTML, /Groq or Google Gemini/);
  assert.equal(reg['#ai-consent'].checked, false);
  assert.equal(reg['#ai-consent'].disabled, false);
  assert.match(el.innerHTML, /Your message is processed by your TAiM backend/);
});

test('browser-demo disclosure says no backend/provider is contacted and disables irrelevant consent', () => {
  const previous = CONFIG.USE_MOCK;
  CONFIG.USE_MOCK = true;
  try {
    const { el, reg } = setup();
    assert.match(el.innerHTML, /keyword-based sample responses in your browser/);
    assert.match(el.innerHTML, /not sent to the TAiM backend, Groq, or Google Gemini/);
    assert.equal(reg['#ai-consent'].checked, false);
    assert.equal(reg['#ai-consent'].disabled, true);
    assert.match(el.innerHTML, /Browser demo mode: no backend or external AI provider is contacted/);
  } finally {
    CONFIG.USE_MOCK = previous;
  }
});

test('the active browser-demo response is labelled Browser demo in the page', async () => {
  const previous = CONFIG.USE_MOCK;
  CONFIG.USE_MOCK = true;
  try {
    const { reg, setRespond } = setup();
    setRespond(async () => ({ reply: 'Keyword demo reply.', source: 'mock-client', mock: true, aiGenerated: false, notice: 'No provider request was made.' }));
    reg['#message'].value = 'Question';
    reg['#assistant-form'].onsubmit({ preventDefault() {} });
    await tick();
    assert.equal(reg['#source'].textContent, 'Browser demo');
    assert.equal(reg['#notice'].textContent, 'No provider request was made.');
  } finally {
    CONFIG.USE_MOCK = previous;
  }
});

test('sending sends the expected contract and turns consent off after a rule-based fallback', async () => {
  const { reg, calls } = setup();
  reg['#ai-consent'].checked = true;
  reg['#message'].value = 'What should I do first?';
  reg['#assistant-form'].onsubmit({ preventDefault() {} });
  await tick();
  assert.equal(calls.length, 1);
  assert.equal(calls[0].message, 'What should I do first?');
  assert.deepEqual(calls[0].history, [{ role: 'assistant', text: 'Hello! I can help you prioritize academic tasks, think through deadlines, and organize your workload.' }]);
  assert.equal(calls[0].aiConsent, true);
  assert.equal(reg['#ai-consent'].checked, false);
  assert.equal(reg['#source'].textContent, 'Rule-based');
  assert.equal(reg['#notice'].textContent, 'Rule-based response.');
  assert.equal(reg['#message'].value, '');
});


test('AI provider responses keep consent checked for the next message', async () => {
  const { reg, calls, setRespond } = setup();
  setRespond(async () => ({ reply: 'AI response.', source: 'groq', aiGenerated: true, mock: false, notice: 'Generated by Groq.' }));
  reg['#ai-consent'].checked = true;
  reg['#message'].value = 'First question'; reg['#assistant-form'].onsubmit({ preventDefault() {} }); await tick();
  assert.equal(calls[0].aiConsent, true); assert.equal(reg['#ai-consent'].checked, true);
  reg['#message'].value = 'Second question'; reg['#assistant-form'].onsubmit({ preventDefault() {} }); await tick();
  assert.equal(calls[1].aiConsent, true); assert.equal(reg['#ai-consent'].checked, true);
});

test('request errors preserve a checked consent choice for retry', async () => {
  const { reg, setRespond } = setup();
  setRespond(async () => { throw new Error('Network unavailable'); });
  reg['#ai-consent'].checked = true; reg['#message'].value = 'Question';
  reg['#assistant-form'].onsubmit({ preventDefault() {} }); await tick();
  assert.equal(reg['#ai-consent'].checked, true);
});

test('unticked consent is sent as false on the next message', async () => {
  const { reg, calls } = setup();
  reg['#message'].value = 'Second question';
  reg['#assistant-form'].onsubmit({ preventDefault() {} });
  await tick();
  assert.equal(calls[0].aiConsent, false);
});

test('clear chat resets messages and notices without changing persistent consent', async () => {
  const { reg } = setup();
  reg['#ai-consent'].checked = true;
  reg['#source'].textContent = 'Groq AI';
  reg['#notice'].textContent = 'Old notice';
  reg['#clear-chat'].onclick();
  assert.equal(reg['#ai-consent'].checked, true);
  assert.equal(reg['#source'].textContent, 'Not sent');
  assert.match(reg['#notice'].textContent, /TAiM backend/);
  assert.match(reg['#chat'].innerHTML, /Chat cleared/);
});

test('a pending request blocks duplicate sends and prevents clearing the chat', async () => {
  const { reg, calls, setRespond } = setup();
  let release;
  setRespond(() => new Promise(resolve => { release = () => resolve({ reply: 'Finished.', source: 'rule-based', notice: '' }); }));
  reg['#message'].value = 'Question';
  reg['#assistant-form'].onsubmit({ preventDefault() {} });
  await tick();
  assert.equal(reg['#assistant-form'].inert, true);
  reg['#clear-chat'].onclick();
  reg['#assistant-form'].onsubmit({ preventDefault() {} });
  await tick();
  assert.equal(calls.length, 1);
  assert.match(reg['#chat'].innerHTML, /Thinking/);
  release();
  await tick();
  assert.equal(reg['#assistant-form'].inert, false);
  assert.match(reg['#chat'].innerHTML, /Finished/);
});


test('conversation history sent to the API never exceeds the latest six prior messages', async () => {
  const { reg, calls } = setup();
  for (let i = 1; i <= 4; i++) {
    reg['#message'].value = `Question ${i}`;
    reg['#assistant-form'].onsubmit({ preventDefault() {} });
    await tick();
  }
  assert.equal(calls.length, 4);
  assert.ok(calls.every(call => call.history.length <= 6));
  assert.equal(calls[3].history.length, 6);
  assert.deepEqual(calls[3].history.map(item => item.text), [
    'Question 1', 'A safe sample response.', 'Question 2', 'A safe sample response.', 'Question 3', 'A safe sample response.'
  ]);
});

test('HTTP 429 is distinguished from ordinary request failures', async () => {
  const { reg, setRespond } = setup();
  setRespond(async () => { const error = new Error('Slow down'); error.status = 429; throw error; });
  reg['#message'].value = 'Question';
  reg['#assistant-form'].onsubmit({ preventDefault() {} });
  await tick();
  assert.equal(reg['#source'].textContent, 'Rate limited');
  assert.match(reg['#notice'].textContent, /request limit/);
  assert.match(reg['#chat'].innerHTML, /Slow down/);
  setRespond(async () => { const error = new Error('Network unavailable'); error.status = 503; throw error; });
  reg['#message'].value = 'Another question';
  reg['#assistant-form'].onsubmit({ preventDefault() {} });
  await tick();
  assert.equal(reg['#source'].textContent, 'Request failed');
  assert.match(reg['#chat'].innerHTML, /Network unavailable/);
});

test('malformed API responses are rejected and hostile response text is escaped', async () => {
  const { reg, setRespond } = setup();
  setRespond(async () => ({ reply: '   ' }));
  reg['#message'].value = 'Question';
  reg['#assistant-form'].onsubmit({ preventDefault() {} });
  await tick();
  assert.match(reg['#chat'].innerHTML, /invalid response/);
  setRespond(async () => ({ reply: XSS, source: 'rule-based', notice: XSS }));
  reg['#message'].value = 'Another question';
  reg['#assistant-form'].onsubmit({ preventDefault() {} });
  await tick();
  assert.doesNotMatch(reg['#chat'].innerHTML, /<img/);
  assert.equal(reg['#notice'].textContent, XSS); // textContent renders as text, not HTML
});

test('suggested prompts populate the input and update the character count', () => {
  const { reg, prompts } = setup();
  prompts[0].onclick();
  assert.equal(reg['#message'].value, 'What should I work on first?');
  assert.equal(reg['#char-count'].textContent, `${reg['#message'].value.length} / 1000`);
});
