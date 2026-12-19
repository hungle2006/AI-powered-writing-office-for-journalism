// Candidate planner for the existing Harness. No network, credentials or queue.
const providers = {
  local: [['statistics', 'document', 'evidence', 'citation', 'knowledge']],
  modal: [['browser'], ['browser', 'computer-use']],
  northflank: [['html'], ['metadata']],
  cloudflare: [['queue', 'html', 'browser'], ['intelligence']],
  render: [['search'], ['document']],
  appwrite: [['statistics']],
  fermyon: [['citation'], ['knowledge']],
  codespaces: [['development'], ['test']]
};

export const registry = Object.freeze(Object.entries(providers).flatMap(([provider, roles]) =>
  roles.map((capabilities, i) => Object.freeze({
    id: provider + '-0' + (i + 1), provider,
    capabilities: Object.freeze(capabilities),
    production: provider !== 'codespaces',
    maintenance: provider === 'modal'
  }))));

const KEY = /^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,95}$/;
const validKey = x => typeof x === 'string' && KEY.test(x);
export const MAX_HEALTH_AGE_MS = 5 * 60 * 1000;
export const APPWRITE_PILOT_SECONDS = 30;
export const APPWRITE_PILOT_MB_SECONDS = APPWRITE_PILOT_SECONDS * 1024;
export const MAX_QUOTA_AGE_MS = 5 * 60 * 1000;
const UNITS = new Set(['requests', 'browser_seconds']);
const owns = (map, key) => map != null && Object.hasOwn(map, key) ? map[key] : null;

function fresh(row, now, maxAgeMs = null) {
  return row && Number.isSafeInteger(row.observedAt) && row.observedAt >= 0 && row.observedAt <= now
    && Number.isSafeInteger(row.validUntil) && row.validUntil > now
    && (maxAgeMs === null || now - row.observedAt <= maxAgeMs);
}

function heldReason(node, pin, state, quotas, approved, unit, units, now) {
  if (!pin || !validKey(pin.accountScope) || !validKey(pin.deploymentId)
      || (node.provider !== 'local' && !validKey(pin.poolId))) return 'not_pinned';
  if (approved && (approved.accountScope !== pin.accountScope || approved.deploymentId !== pin.deploymentId
      || approved.poolId !== pin.poolId || approved.unit !== unit || approved.units !== units)) return 'approval_changed';
  if (!fresh(state, now, MAX_HEALTH_AGE_MS) || state.accountScope !== pin.accountScope
      || state.deploymentId !== pin.deploymentId) return 'health_unknown';
  if (state.maintenance === true) return 'maintenance';
  if (state.enabled !== true || state.healthy !== true || state.busy !== false) return 'unavailable';
  if (node.provider === 'local') return null;
  const quota = owns(quotas, pin.poolId);
  if (!fresh(quota, now, MAX_QUOTA_AGE_MS) || quota.accountScope !== pin.accountScope || quota.provider !== node.provider
      || quota.unit !== unit || quota.freeEntitled !== true || quota.hardStopVerified !== true
      || !Number.isSafeInteger(quota.resetAt) || quota.resetAt <= now
      || quota.validUntil > quota.resetAt || !Number.isSafeInteger(quota.remaining) || quota.remaining < 0) {
    return 'capacity_unverified';
  }
  const proofRemainingMs = Math.min(quota.validUntil, quota.observedAt + MAX_QUOTA_AGE_MS,
    state.validUntil, state.observedAt + MAX_HEALTH_AGE_MS) - now;
  if (quota.paused !== false) return 'pool_paused';
  if (quota.remaining < units) return 'quota_exhausted';
  // Do not advertise a candidate whose proof expires during the requested run.
  // D1 and the adapter must still verify the window before dispatch.
  if (unit === 'browser_seconds' && (units >= Math.floor((quota.resetAt - now) / 1000)
      || units >= proofRemainingMs / 1000))
    return 'window_too_short';
  const approvedSeconds = approved?.maxDurationS ?? APPWRITE_PILOT_SECONDS;
  if (node.provider === 'appwrite' && (pin.poolId !== 'appwrite-org-' + pin.accountScope
      || unit !== 'requests' || units !== 1 || quota.resetAt - now <= APPWRITE_PILOT_SECONDS * 1000
      || !Number.isSafeInteger(approvedSeconds) || approvedSeconds < 1 || approvedSeconds > APPWRITE_PILOT_SECONDS
      || proofRemainingMs <= approvedSeconds * 1000
      || !Number.isSafeInteger(quota.computeRemainingMbSeconds)
      || quota.computeRemainingMbSeconds < APPWRITE_PILOT_MB_SECONDS)) return 'compute_unverified';
  return null;
}

// Maps and approved route are verified, server-held inputs. A candidate is
// never permission to send. Once a route is approved, no alternate is read.
export function plan({capability, production = true, unit = 'requests', units = 1, approved = null},
  {pins = {}, states = {}, quotas = {}, now = Date.now()} = {}) {
  if (typeof capability !== 'string' || typeof production !== 'boolean' || !UNITS.has(unit)
      || !Number.isSafeInteger(units) || units < 1 || !Number.isSafeInteger(now) || now < 0) {
    throw new TypeError('Invalid planning input');
  }
  const candidates = [], held = [];
  if (unit !== (capability === 'browser' ? 'browser_seconds' : 'requests')) {
    return {status:'wait',candidates,held};
  }
  for (const node of registry) {
    if ((approved !== null && approved.nodeId !== node.id) || !node.capabilities.includes(capability)
        || (production && !node.production)) continue;
    if (node.maintenance) {
      held.push({nodeId:node.id,reason:'maintenance'});
      continue; // In particular, never read Modal pins, health, or quota.
    }
    const reason = heldReason(node, owns(pins,node.id), owns(states,node.id), quotas, approved, unit, units, now);
    if (reason) held.push({nodeId:node.id,reason});
    else {
      candidates.push(node.id);
      // With a current local executor, don't even consider cloud providers.
      if (node.provider === 'local') break;
    }
  }
  return {status:candidates.length ? 'candidate' : 'wait', candidates, held};
}
