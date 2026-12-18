// Pure planning layer; no network calls or provisioning.
const providers = {
  modal: [['browser'], ['browser', 'computer-use']],
  northflank: [['html'], ['metadata']],
  cloudflare: [['queue', 'html', 'browser'], ['intelligence']],
  render: [['search'], ['document']],
  codespaces: [['development'], ['test']]
};

export const registry = Object.freeze(Object.entries(providers).flatMap(([provider, roles]) =>
  roles.map((capabilities, i) => Object.freeze({
    id: provider + '-0' + (i + 1),
    provider,
    capabilities: Object.freeze(capabilities),
    production: provider !== 'codespaces',
    maintenance: provider === 'modal'
  }))));

export function plan({capability, production = true, units = 1}, states = {}, quotas = {}, now = Date.now()) {
  if (!Number.isSafeInteger(units) || units <= 0) throw new TypeError('Invalid units');
  const eligible = registry.filter(node => {
    // Exclude maintenance before touching health or quota. A stale ready
    // receipt cannot reopen Modal in either development or Production.
    if (node.maintenance || !node.capabilities.includes(capability) || (production && !node.production)) return false;
    const state = states[node.id];
    if (state?.maintenance === true || state?.enabled !== true || state?.healthy !== true || state?.busy !== false) return false;
    const quota = quotas[node.provider];
    return quota?.hardStopVerified === true && Number.isFinite(quota.validUntil) && quota.validUntil > now &&
      Number.isSafeInteger(quota.remaining) && quota.remaining >= units;
  });
  return {status: eligible.length ? 'candidate' : 'wait', candidates: eligible.map(node => node.id)};
}
