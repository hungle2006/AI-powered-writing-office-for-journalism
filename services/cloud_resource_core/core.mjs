// Pure planning layer; no network calls or provisioning.
const providers = {
  modal: [['browser'], ['browser','computer-use']],
  northflank: [['html'], ['html']],
  cloudflare: [['queue','html'], ['browser']],
  render: [['search'], ['research']],
  codespaces: [['development'], ['test']]
};
export const registry = Object.freeze(Object.entries(providers).flatMap(([provider, roles]) =>
  roles.map((capabilities,i)=>Object.freeze({id:provider+'-0'+(i+1),provider,capabilities:Object.freeze(capabilities),production:provider!=='codespaces'}))));
export function plan({capability, production=true, units=1}, states={}, quotas={}, now=Date.now()) {
  if (!Number.isSafeInteger(units)||units<=0) throw new TypeError('Invalid units');
  const eligible=registry.filter(n=>{
    const s=states[n.id], q=quotas[n.provider];
    return n.capabilities.includes(capability) && (!production||n.production) &&
      s?.enabled===true && s?.healthy===true && s?.busy===false &&
      q?.hardStopVerified===true && Number.isFinite(q.validUntil) && q.validUntil>now &&
      Number.isSafeInteger(q.remaining) && q.remaining>=units;
  });
  return {status:eligible.length?'candidate':'wait',candidates:eligible.map(n=>n.id)};
}
