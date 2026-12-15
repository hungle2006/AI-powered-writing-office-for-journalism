// Approval and narrow eligibility policy. Effects and leases stay in the existing Harness.
const protocol = 'office.harness-background.v1';
const initialTools = new Set(['statistics']);
const maxGrantSeconds = 15 * 60;
import {backgroundModelFlag,requireBackgroundModel,validateModelConsent,modelReceiptPredicate} from './workflow-background-model.mjs';

function reject(status, message) {
  throw Object.assign(new Error(message), {status});
}

export function requireBackgroundFlag(env) {
  if (env.OFFICE_HARNESS_BACKGROUND_ENABLED !== '1') reject(503, 'Background Harness disabled');
}

function requirePilotNode(node,env) {
  if(node.kind==='model'){
    if(env[backgroundModelFlag]!=='1')reject(409,'Task not eligible for background approval');
    return requireBackgroundModel(env,node);
  }
  const spec = JSON.parse(node.input_json);
  if (node.kind !== 'tool' || !initialTools.has(node.tool) ||
      JSON.parse(node.deps_json).length !== 0 || spec.memory_ids.length !== 0) {
    reject(409, 'Task not eligible for background approval');
  }
}

export function requireBackgroundClaim(env, node, phase) {
  requireBackgroundFlag(env);
  requirePilotNode(node,env);
  const modelPhases={atlas:'analyzing',sofia:'researching',leo:'analyzing',noah:'analyzing',
    oliver:'reviewing',kai:'reviewing',mia:'writing',eva:'reviewing',emma:'writing',luna:'writing',hugo:'reviewing',iris:'writing'};
  if (phase !== (node.kind==='model'?modelPhases[node.role]:'computing')) reject(409, 'Unexpected background phase');
}

// Shared receipt predicate: discovery is a hint, only the atomic UPDATE may grant a lease.
export const backgroundReceipt = (node = 'n') => `
      g.owner_id=${node}.owner_id AND g.workflow_id=${node}.workflow_id AND g.task_id=${node}.task_id
      AND g.node_version=${node}.version AND g.job_version=j.version AND g.input_sha256=${node}.prepared_sha256
      AND g.approved_at<=? AND g.expires_at>?
`;

// A claim and an exact model grant must agree with discovery about dependencies.
export const runnableDependencies = (node = 'n') => `NOT EXISTS(
    SELECT 1 FROM json_each(${node}.deps_json) dep
    LEFT JOIN ai_workflow_runtime_nodes prior
      ON prior.owner_id=${node}.owner_id AND prior.workflow_id=${node}.workflow_id AND prior.task_id=dep.value
    LEFT JOIN ai_task_reviews review ON review.owner_id=prior.owner_id AND review.request_id=prior.request_id
    WHERE prior.state IS NULL OR prior.state!='completed' OR review.decision IN('rejected','revision_requested')
)`;

// Anchor each wake at the owner + unexpired grant range. Without this index,
// a long-lived account can scan all retained approvals on every cron tick.
export const backgroundCandidatesSQL = `
    SELECT n.workflow_id,n.task_id,n.version,n.prepared_sha256 AS input_sha256
    FROM ai_workflow_background_grants g INDEXED BY workflow_background_live
    JOIN ai_workflow_runtime_nodes n ON n.owner_id=g.owner_id AND n.workflow_id=g.workflow_id AND n.task_id=g.task_id
    JOIN ai_workflow_runtime_jobs j ON j.owner_id=n.owner_id AND j.workflow_id=n.workflow_id
    JOIN projects p ON p.owner_id=j.owner_id AND p.id=j.project_id
    WHERE g.owner_id=? AND ${backgroundReceipt()} AND n.state='waiting_approval' AND n.attempts=0
      AND n.kind='tool' AND n.tool='statistics' AND j.control='queued' AND p.revision=j.project_revision
    ORDER BY j.priority DESC,g.approved_at,n.workflow_id,n.task_id LIMIT 2
`;

export async function listBackgroundCandidates(db, env, owner, now, {statisticsOnly=false}={}) {
  requireBackgroundFlag(env);
  const sql=!statisticsOnly&&env[backgroundModelFlag]==='1'&&env.OFFICE_AI_PROVIDER_QUOTA_ENABLED==='1'?backgroundCandidatesSQL.replace("n.kind='tool' AND n.tool='statistics'",
    `((n.kind='tool' AND n.tool='statistics') OR (n.kind='model' AND ${modelReceiptPredicate()} AND ${runnableDependencies()}))`).replace('LIMIT 2','LIMIT 1'):backgroundCandidatesSQL;
  const {results} = await db.prepare(sql).bind(owner,now,now).all();
  return {protocol,candidates:results};
}

export async function recordBackgroundGrant(db, env, owner, job, node, d, now) {
  requireBackgroundFlag(env);
  if (d.protocol !== protocol || d.consent !== true || d.free !== true ||
      !Number.isSafeInteger(d.version) || d.version < 1 ||
      !Number.isSafeInteger(d.job_version) || d.job_version < 1 ||
      typeof d.input_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(d.input_sha256)) {
    reject(400, 'Invalid exact background approval');
  }
  requirePilotNode(node,env);
  const capsule=node.kind==='model'?await validateModelConsent(env,owner,job,node,d,now):null;

  const expiry = Math.min(now + maxGrantSeconds, job.created_at + 7200);
  if (expiry <= now) reject(409, 'Background approval deadline reached');
  const identity = [owner, node.workflow_id, node.task_id, d.version, d.job_version, d.input_sha256];
  const q = (sql, ...params) => db.prepare(sql).bind(...params);
  // Every condition that can change is rechecked in SQLite, not just in the Node snapshot.
  // Identical requests reuse the receipt without extending it. An expired one requires a new preview.
  const joins = `
      FROM ai_workflow_runtime_nodes n
      JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id)
      JOIN projects p ON p.owner_id=j.owner_id AND p.id=j.project_id`;
  const current = `
      WHERE n.owner_id=? AND n.workflow_id=? AND n.task_id=? AND n.version=? AND j.version=?
        AND n.prepared_sha256=? AND n.state='waiting_approval' AND n.attempts=0
        AND j.control='queued' AND p.revision=j.project_revision
  `;
  const write = q(`
    INSERT INTO ai_workflow_background_grants
      (owner_id,workflow_id,task_id,node_version,job_version,input_sha256,approved_at,expires_at)
    SELECT n.owner_id,n.workflow_id,n.task_id,n.version,j.version,n.prepared_sha256,?,?
    ${joins} ${current}
    ON CONFLICT(owner_id,workflow_id,task_id) DO UPDATE SET
      node_version=excluded.node_version,job_version=excluded.job_version,input_sha256=excluded.input_sha256,
      approved_at=excluded.approved_at,expires_at=excluded.expires_at
    WHERE ai_workflow_background_grants.node_version < excluded.node_version
    RETURNING approved_at
  `, now, expiry, ...identity);
  const read = q(`
    SELECT g.approved_at,g.expires_at ${joins}
    JOIN ai_workflow_background_grants g ON g.owner_id=n.owner_id AND g.workflow_id=n.workflow_id
      AND g.task_id=n.task_id AND g.node_version=n.version
      AND g.job_version=j.version AND g.input_sha256=n.prepared_sha256
    ${current} AND g.expires_at>?
  `, ...identity, now);
  const capsuleWrite=capsule?q(`INSERT INTO ai_workflow_background_model_payloads
    (owner_id,workflow_id,task_id,node_version,input_sha256,consent_json,payload_fingerprint,provider,model,vault_revision,reserved_tokens)
    SELECT g.owner_id,g.workflow_id,g.task_id,g.node_version,g.input_sha256,?,?,?,?,?,?
    FROM ai_workflow_background_grants g
    JOIN ai_workflow_runtime_nodes n USING(owner_id,workflow_id,task_id)
    JOIN ai_role_vault v ON v.owner_id=n.owner_id AND v.role=n.role
    WHERE g.owner_id=? AND g.workflow_id=? AND g.task_id=? AND g.node_version=? AND g.input_sha256=?
      AND v.revision=? AND n.state='waiting_approval' AND n.attempts=0
      AND ${runnableDependencies()}
    ON CONFLICT(owner_id,workflow_id,task_id) DO UPDATE SET
     node_version=excluded.node_version,input_sha256=excluded.input_sha256,consent_json=excluded.consent_json,
     payload_fingerprint=excluded.payload_fingerprint,provider=excluded.provider,model=excluded.model,
     vault_revision=excluded.vault_revision,reserved_tokens=excluded.reserved_tokens
    WHERE ai_workflow_background_model_payloads.node_version<excluded.node_version
    RETURNING node_version`,capsule.raw,capsule.fingerprint,capsule.provider,capsule.model,capsule.vault_revision,capsule.reserved_tokens,
    owner,node.workflow_id,node.task_id,d.version,d.input_sha256,capsule.vault_revision):null;
  const batch=await db.batch([write,...(capsuleWrite?[capsuleWrite]:[]),read]);
  const written=batch[0],rows=batch.at(-1);
  const receipt = rows.results?.[0];
  if (!receipt) reject(409, 'Approval expired or task changed; preview again');
  if(capsule){
    const saved=await q(`SELECT consent_json FROM ai_workflow_background_model_payloads
      WHERE owner_id=? AND workflow_id=? AND task_id=? AND node_version=? AND input_sha256=?`,
      owner,node.workflow_id,node.task_id,d.version,d.input_sha256).first();
    if(saved?.consent_json!==capsule.raw)reject(409,'Exact model capsule unavailable');
  }
  return {protocol, recorded: true, newly_recorded: written.results?.length === 1,
    dispatched: false, approved_at: receipt.approved_at, expires_at: receipt.expires_at};
}
