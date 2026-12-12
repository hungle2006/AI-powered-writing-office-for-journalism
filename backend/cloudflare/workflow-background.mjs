// A scoped approval receipt only. This module cannot claim work or call a provider.
const protocol = 'office.harness-background.v1';
const initialTools = new Set(['statistics']);
const maxGrantSeconds = 15 * 60;

function reject(status, message) {
  throw Object.assign(new Error(message), {status});
}

export async function recordBackgroundGrant(db, env, owner, job, node, d, now) {
  if (env.OFFICE_HARNESS_BACKGROUND_ENABLED !== '1') reject(503, 'Background Harness disabled');
  if (d.protocol !== protocol || d.consent !== true || d.free !== true ||
      !Number.isSafeInteger(d.version) || d.version < 1 ||
      !Number.isSafeInteger(d.job_version) || d.job_version < 1 ||
      typeof d.input_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(d.input_sha256)) {
    reject(400, 'Invalid exact background approval');
  }
  // Narrow offline pilot. No memory, dependent steps, network tools, or models.
  const spec = JSON.parse(node.input_json);
  if (node.kind !== 'tool' || !initialTools.has(node.tool) ||
      JSON.parse(node.deps_json).length !== 0 || spec.memory_ids.length !== 0) {
    reject(409, 'Task not eligible for background approval');
  }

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
  `, now, expiry, ...identity);
  const read = q(`
    SELECT g.approved_at,g.expires_at ${joins}
    JOIN ai_workflow_background_grants g ON g.owner_id=n.owner_id AND g.workflow_id=n.workflow_id
      AND g.task_id=n.task_id AND g.node_version=n.version
      AND g.job_version=j.version AND g.input_sha256=n.prepared_sha256
    ${current} AND g.expires_at>?
  `, ...identity, now);
  const [, rows] = await db.batch([write, read]);
  const receipt = rows.results?.[0];
  if (!receipt) reject(409, 'Approval expired or task changed; preview again');
  return {protocol, recorded: true, dispatched: false, approved_at: receipt.approved_at, expires_at: receipt.expires_at};
}
