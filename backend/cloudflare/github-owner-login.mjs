const expirySeconds=86400;
const ghId=x=>typeof x==='string'&&/^[1-9][0-9]{0,17}$/.test(x);
const cloudId=x=>typeof x==='string'&&/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(x);
const epoch=x=>typeof x==='string'&&/^[a-f0-9]{32}$/.test(x);

export function githubPolicy(env){
 if(env.OFFICE_AUTH_ENV!=='production'||env.OFFICE_GITHUB_LOGIN_ENABLED!=='1')return null;
 const githubId=env.OFFICE_GITHUB_LOGIN_USER_ID,ownerId=env.OFFICE_GITHUB_LOGIN_CLOUD_OWNER_ID,policyEpoch=env.OFFICE_GITHUB_LOGIN_EPOCH;
 return ghId(githubId)&&cloudId(ownerId)&&epoch(policyEpoch)?{githubId,ownerId,policyEpoch}:null;
}
export async function githubOwner(q,policy,allowed){
 if(!policy)return null;
 const owner=await q('SELECT u.id,u.email FROM users u JOIN office_google_accounts g ON g.user_id=u.id WHERE u.id=?',policy.ownerId).first();
 return owner&&allowed(owner.email)?owner:null;
}
export async function githubLoginReady(q,policy,allowed){
 if(!policy)return false;
 try{
  await q('SELECT token_hash FROM office_github_sessions LIMIT 1').first();
  return !!(await githubOwner(q,policy,allowed));
 }catch{return false}
}
export async function issueGitHubSession(q,db,owner,policy,tokenHash,now){
 await db.batch([
  q('DELETE FROM office_github_sessions WHERE expires<=?',now),
  q('INSERT INTO office_github_sessions(token_hash,user_id,github_id,policy_epoch,expires) VALUES(?,?,?,?,?)',
    tokenHash,owner.id,policy.githubId,policy.policyEpoch,now+expirySeconds),
 ]);
}
export async function readGitHubSession(q,policy,tokenHash,now){
 if(!policy)return null;
 // A revoked/mismatched policy does not authenticate, even if the old hash remains.
 try{return await q('SELECT u.id,u.email FROM office_github_sessions s JOIN users u ON u.id=s.user_id JOIN office_google_accounts g ON g.user_id=u.id WHERE s.token_hash=? AND s.expires>? AND s.user_id=? AND s.github_id=? AND s.policy_epoch=?',
   tokenHash,now,policy.ownerId,policy.githubId,policy.policyEpoch).first()}
 catch{return null}
}
