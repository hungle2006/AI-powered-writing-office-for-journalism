import {writeFileSync} from 'node:fs';
const verifier=process.env.FERMYON_RANKING_KEY_SHA256??'';
if(!/^[0-9a-f]{64}$/.test(verifier))throw new Error('Build requires a SHA-256 verifier of a dedicated high-entropy key');
writeFileSync(new URL('auth-digest.mjs',import.meta.url),`export const RANKING_KEY_SHA256=${JSON.stringify(verifier)};\n`,{mode:0o600});
