// Internal journal only: session and owner allowlist are enforced by the gateway
// before routing here. The existing claim remains the sole dispatch authority.
const TTL_SECONDS=1800;
const sha256=value=>typeof value==='string'&&/^[0-9a-f]{64}$/.test(value);
const gitSha=value=>typeof value==='string'&&/^[0-9a-f]{40}$/.test(value);
const fail=(status,message)=>{throw {status,message};};

export async function researchRunnerJournal(db,env,owner,d,now){
 if(env.OFFICE_RESEARCH_RUNNER_JOURNAL_ENABLED!=='1')fail(503,'Chưa bật checkpoint cho runner');
 if(d.expected_owner!==owner)fail(409,'Cần xác nhận đúng tài khoản runner');
 const q=(sql,...args)=>db.prepare(sql).bind(...args);
 const base=['action','token_hash','expected_owner'];
 const exact=(...fields)=>{
  const keys=[...base,...fields];
  if(Object.keys(d).length!==keys.length||keys.some(key=>!Object.hasOwn(d,key)))fail(400,'Checkpoint không hợp lệ');
 };
 if(d.action==='research_runner_checkpoint_get'){
  exact();
  const checkpoint=await q(`SELECT attempt_id,dispatch_state,upstream_run_id,created_at,expires_at
   FROM research_runner_checkpoints WHERE owner_id=? AND expires_at>?`,owner,now).first();
  return {checkpoint};
 }
 if(d.action==='research_runner_checkpoint_recover'){
  exact('destination_sha256','workflow_sha');
  if(!sha256(d.destination_sha256)||!gitSha(d.workflow_sha))fail(400,'Checkpoint không hợp lệ');
  const checkpoint=await q(`SELECT dispatch_state,upstream_run_id,expires_at,
    CASE WHEN dispatch_state='run_known' THEN query_sha256 ELSE NULL END AS query_sha256
   FROM research_runner_checkpoints WHERE owner_id=? AND destination_sha256=?
    AND workflow_sha=? AND expires_at>?`,owner,d.destination_sha256,d.workflow_sha,now).first();
  return {checkpoint};
 }
 if(d.action==='research_runner_checkpoint_cancel_claim'){
  exact('destination_sha256','workflow_sha','query_sha256','upstream_run_id');
  const {destination_sha256,workflow_sha,query_sha256,upstream_run_id}=d;
  if(![destination_sha256,query_sha256].every(sha256)||!gitSha(workflow_sha)||
     !Number.isSafeInteger(upstream_run_id)||upstream_run_id<=0)fail(400,'Biên nhận runner không hợp lệ');
  // Consume the exact cancel intent once before any upstream POST. The marker
  // survives a lost response and does not imply that the run was cancelled.
  const row=await q(`INSERT INTO research_runner_cancel_intents(owner_id,attempt_id)
   SELECT owner_id,attempt_id FROM research_runner_checkpoints
   WHERE owner_id=? AND destination_sha256=? AND workflow_sha=? AND query_sha256=?
    AND upstream_run_id=? AND dispatch_state='run_known' AND expires_at>?
   ON CONFLICT(owner_id) DO UPDATE SET attempt_id=excluded.attempt_id
   WHERE research_runner_cancel_intents.attempt_id<>excluded.attempt_id
   RETURNING attempt_id`,owner,destination_sha256,workflow_sha,query_sha256,upstream_run_id,now).first();
  return {claimed:!!row};
 }
 if(d.action==='research_runner_checkpoint_finish'){
  exact('attempt_id','upstream_run_id');
  if(!sha256(d.attempt_id)||!Number.isSafeInteger(d.upstream_run_id)||d.upstream_run_id<=0)fail(400,'Biên nhận runner không hợp lệ');
  const row=await q(`UPDATE research_runner_checkpoints
   SET dispatch_state='run_known',upstream_run_id=?
   WHERE owner_id=? AND attempt_id=? AND dispatch_state='unknown' AND expires_at>?
   RETURNING expires_at`,d.upstream_run_id,owner,d.attempt_id,now).first();
  return row?{recorded:true,expires_at:row.expires_at}:{recorded:false};
 }
 if(d.action!=='research_runner_checkpoint_claim')fail(400,'Thao tác checkpoint không hợp lệ');
 exact('attempt_id','destination_sha256','workflow_sha','query_sha256');
 const {attempt_id,destination_sha256,workflow_sha,query_sha256}=d;
 if(![attempt_id,destination_sha256,query_sha256].every(sha256)||!gitSha(workflow_sha))fail(400,'Checkpoint không hợp lệ');
 const expires=now+TTL_SECONDS;
 // D1 batch is one transaction. Record unknown and take the legacy lock
 // together, and grant dispatch only if this transaction inserted both.
 const [journal,claim]=await db.batch([
  q(`INSERT INTO research_runner_checkpoints
   (owner_id,attempt_id,destination_sha256,workflow_sha,query_sha256,dispatch_state,upstream_run_id,created_at,expires_at)
   SELECT ?,?,?,?,?,'unknown',NULL,?,?
   WHERE NOT EXISTS(SELECT 1 FROM research_runner_claims WHERE owner_id=? AND expires_at>?)
   ON CONFLICT(owner_id) DO UPDATE SET attempt_id=excluded.attempt_id,
    destination_sha256=excluded.destination_sha256,workflow_sha=excluded.workflow_sha,
    query_sha256=excluded.query_sha256,dispatch_state='unknown',upstream_run_id=NULL,
    created_at=excluded.created_at,expires_at=excluded.expires_at
   WHERE research_runner_checkpoints.expires_at<=excluded.created_at
    AND research_runner_checkpoints.attempt_id<>excluded.attempt_id
   RETURNING attempt_id`,owner,attempt_id,destination_sha256,workflow_sha,query_sha256,now,expires,owner,now),
  q(`INSERT INTO research_runner_claims(owner_id,expires_at)
   SELECT owner_id,expires_at FROM research_runner_checkpoints
   WHERE owner_id=? AND attempt_id=? AND created_at=? AND changes()=1
   ON CONFLICT(owner_id) DO UPDATE SET expires_at=excluded.expires_at
   WHERE research_runner_claims.expires_at<=? RETURNING expires_at`,owner,attempt_id,now,now)
 ]);
 return {claimed:journal.results?.length===1&&claim.results?.length===1};
}
