import test from 'node:test';
import assert from 'node:assert/strict';
import {registry, plan} from './core.mjs';

const now = 100;
const ready = {enabled: true, healthy: true, busy: false};
const quota = {hardStopVerified: true, validUntil: 200, remaining: 2};

test('ten logical slots, disabled by default', () => {
  assert.equal(registry.length, 10);
  assert.deepEqual(plan({capability: 'browser'}), {status: 'wait', candidates: []});
});

test('Modal maintenance excludes ready receipts, including in development', () => {
  const modal = registry.filter(node => node.provider === 'modal');
  assert.equal(modal.length, 2);
  assert.ok(modal.every(node => node.maintenance === true));
  const states = {'modal-01': ready, 'modal-02': ready};
  for (const production of [true, false]) {
    for (const capability of ['browser', 'computer-use']) {
      assert.deepEqual(plan({capability, production}, states, {modal: quota}, now), {status: 'wait', candidates: []});
    }
  }
});

test('planning never reads Modal state or quota during maintenance', () => {
  const states = new Proxy({'cloudflare-01': ready}, {
    get(target, key) {
      assert.ok(!String(key).startsWith('modal-'), 'maintenance state was consulted');
      return target[key];
    }
  });
  const quotas = new Proxy({cloudflare: quota}, {
    get(target, key) {
      assert.notEqual(key, 'modal', 'maintenance quota was consulted');
      return target[key];
    }
  });
  assert.deepEqual(plan({capability: 'browser'}, states, quotas, now).candidates, ['cloudflare-01']);
  assert.deepEqual(plan({capability: 'computer-use'}, states, quotas, now), {status: 'wait', candidates: []});
});

test('Cloudflare Second does not replace the Primary queue or browser', () => {
  const states = {'cloudflare-01': ready, 'cloudflare-02': ready};
  const quotas = {cloudflare: quota};
  assert.deepEqual(plan({capability: 'queue'}, states, quotas, now).candidates, ['cloudflare-01']);
  assert.deepEqual(plan({capability: 'browser'}, states, quotas, now).candidates, ['cloudflare-01']);
  assert.deepEqual(plan({capability: 'intelligence'}, states, quotas, now).candidates, ['cloudflare-02']);
  assert.equal(plan({capability: 'browser'}, {'cloudflare-02': ready}, quotas, now).status, 'wait');
});

test('Render and Northflank roles are distinct candidates, not additional dispatchers', () => {
  const states = {'render-01': ready, 'render-02': ready, 'northflank-01': ready, 'northflank-02': ready};
  const quotas = {render: quota, northflank: quota};
  assert.deepEqual(plan({capability: 'search'}, states, quotas, now).candidates, ['render-01']);
  assert.deepEqual(plan({capability: 'document'}, states, quotas, now).candidates, ['render-02']);
  assert.deepEqual(plan({capability: 'html'}, states, quotas, now).candidates, ['northflank-01']);
  assert.deepEqual(plan({capability: 'metadata'}, states, quotas, now).candidates, ['northflank-02']);
  assert.equal(plan({capability: 'research'}, states, quotas, now).status, 'wait');
});

test('stale, unverified or insufficient quota and maintenance state block', () => {
  const q = {'cloudflare-01': ready};
  for (const limited of [{...quota, validUntil: now}, {...quota, hardStopVerified: false}, {...quota, remaining: 1}]) {
    assert.equal(plan({capability: 'browser', units: 2}, q, {cloudflare: limited}, now).status, 'wait');
  }
  const maintenance = {'cloudflare-01': {...ready, maintenance: true}};
  assert.equal(plan({capability: 'browser'}, maintenance, {cloudflare: quota}, now).status, 'wait');
});

test('Codespaces is development only', () => {
  const states = {'codespaces-01': ready, 'codespaces-02': ready};
  assert.equal(plan({capability: 'development'}, states, {codespaces: quota}, now).status, 'wait');
  assert.deepEqual(plan({capability: 'development', production: false}, states, {codespaces: quota}, now).candidates, ['codespaces-01']);
  assert.deepEqual(plan({capability: 'test', production: false}, states, {codespaces: quota}, now).candidates, ['codespaces-02']);
});
