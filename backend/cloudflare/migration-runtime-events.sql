-- Additive event journal. Triggers commit or roll back with the existing state change.
-- Seven-day/20,000-event owner retention; no research text or credentials copied.
CREATE TABLE IF NOT EXISTS office_runtime_events(
 sequence INTEGER PRIMARY KEY AUTOINCREMENT,
 event_id TEXT NOT NULL, schema TEXT NOT NULL DEFAULT 'office.runtime-event.v1',
 owner_id TEXT NOT NULL, project_id TEXT NOT NULL, workflow_id TEXT,
 task_id TEXT, kind TEXT NOT NULL, timestamp INTEGER NOT NULL,
 idempotency_key TEXT NOT NULL, payload TEXT NOT NULL, expires_at INTEGER NOT NULL,
 UNIQUE(owner_id,event_id), UNIQUE(owner_id,idempotency_key),
 FOREIGN KEY(owner_id) REFERENCES users(id) ON DELETE CASCADE,
 FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
 FOREIGN KEY(owner_id,workflow_id) REFERENCES ai_workflows(owner_id,workflow_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS runtime_event_workflow ON office_runtime_events(owner_id,workflow_id,sequence);
CREATE INDEX IF NOT EXISTS runtime_event_project ON office_runtime_events(owner_id,project_id,sequence);
CREATE INDEX IF NOT EXISTS runtime_event_owner_sequence ON office_runtime_events(owner_id,sequence);
CREATE INDEX IF NOT EXISTS runtime_event_expiry ON office_runtime_events(owner_id,expires_at);
CREATE TABLE IF NOT EXISTS office_runtime_event_clock(
 owner_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 live_count INTEGER NOT NULL DEFAULT 0 CHECK(live_count>=0)
);
INSERT OR IGNORE INTO office_runtime_event_clock SELECT owner_id,COUNT(*) FROM office_runtime_events GROUP BY owner_id;
CREATE TRIGGER IF NOT EXISTS runtime_event_removed AFTER DELETE ON office_runtime_events BEGIN
 UPDATE office_runtime_event_clock SET live_count=MAX(0,live_count-1) WHERE owner_id=OLD.owner_id;
END;
CREATE TRIGGER IF NOT EXISTS runtime_event_retention AFTER INSERT ON office_runtime_events BEGIN
 INSERT INTO office_runtime_event_clock VALUES(NEW.owner_id,1) ON CONFLICT(owner_id) DO UPDATE SET live_count=live_count+1;
 DELETE FROM office_runtime_events WHERE owner_id=NEW.owner_id AND expires_at<=NEW.timestamp;
 DELETE FROM office_runtime_events WHERE sequence=(SELECT sequence FROM office_runtime_events WHERE owner_id=NEW.owner_id ORDER BY sequence LIMIT 1)
 AND (SELECT live_count FROM office_runtime_event_clock WHERE owner_id=NEW.owner_id)>20000;
END;
CREATE TRIGGER IF NOT EXISTS runtime_task_created AFTER INSERT ON ai_workflow_runtime_nodes BEGIN
 INSERT OR IGNORE INTO office_runtime_events(event_id,owner_id,project_id,workflow_id,task_id,kind,timestamp,idempotency_key,payload,expires_at)
 SELECT NEW.workflow_id||':'||NEW.task_id||':1:task.created',NEW.owner_id,j.project_id,NEW.workflow_id,NEW.task_id,
 'task.created',NEW.updated_at,NEW.workflow_id||':'||NEW.task_id||':1:task.created',
 json_object('agent_id',NEW.role,'tool',NEW.tool,'version',NEW.version,'state',NEW.state),NEW.updated_at+604800
 FROM ai_workflow_runtime_jobs j WHERE j.owner_id=NEW.owner_id AND j.workflow_id=NEW.workflow_id;
 INSERT OR IGNORE INTO office_runtime_events(event_id,owner_id,project_id,workflow_id,task_id,kind,timestamp,idempotency_key,payload,expires_at)
 SELECT NEW.workflow_id||':'||r.task_id||':'||s.task_id||':agent.delegated',NEW.owner_id,j.project_id,NEW.workflow_id,r.task_id,
 'agent.delegated',NEW.updated_at,NEW.workflow_id||':'||r.task_id||':'||s.task_id||':agent.delegated',
 json_object('sender',s.role,'receiver',r.role,'source_task_id',s.task_id,'execution_permission','exact_owner_approval_required'),NEW.updated_at+604800
 FROM ai_workflow_runtime_jobs j JOIN ai_workflow_runtime_nodes r USING(owner_id,workflow_id)
 JOIN ai_workflow_runtime_nodes s USING(owner_id,workflow_id)
 WHERE j.owner_id=NEW.owner_id AND j.workflow_id=NEW.workflow_id
 AND (r.task_id=NEW.task_id OR s.task_id=NEW.task_id) AND s.task_id IN(SELECT value FROM json_each(r.deps_json));
END;
CREATE TRIGGER IF NOT EXISTS runtime_task_transition AFTER UPDATE ON ai_workflow_runtime_nodes
 WHEN NEW.version!=OLD.version BEGIN
 INSERT OR IGNORE INTO office_runtime_events(event_id,owner_id,project_id,workflow_id,task_id,kind,timestamp,idempotency_key,payload,expires_at)
 SELECT NEW.workflow_id||':'||NEW.task_id||':'||NEW.version||':'||t.kind,NEW.owner_id,j.project_id,NEW.workflow_id,NEW.task_id,t.kind,NEW.updated_at,
 NEW.workflow_id||':'||NEW.task_id||':'||NEW.version||':'||t.kind,
 json_object('agent_id',NEW.role,'tool',NEW.tool,'version',NEW.version,'state',NEW.state,'error_code',NEW.error_code,'input_sha256',NEW.prepared_sha256),NEW.updated_at+604800
 FROM ai_workflow_runtime_jobs j JOIN (SELECT column1 AS kind FROM (VALUES ('task.started'),('approval.granted'),('task.completed'),('task.failed'),('task.blocked'),('provider.rate_limited'),('quota.exhausted'),('evidence.missing'),('review.failed'))) t ON CASE t.kind
  WHEN 'task.started' THEN (NEW.state IN('planning','retrieving','researching','reading','analyzing','computing','writing','reviewing') AND NEW.attempts>OLD.attempts)
  WHEN 'approval.granted' THEN (NEW.attempts>OLD.attempts AND NEW.prepared_sha256 IS NOT NULL)
  WHEN 'task.completed' THEN (NEW.state='completed' AND OLD.state!='completed')
  WHEN 'task.failed' THEN (NEW.state IN('failed','retryable_error') AND NEW.state!=OLD.state)
  WHEN 'task.blocked' THEN (NEW.state IN('waiting_dependency','waiting_approval','paused','cancelled') AND NEW.state!=OLD.state)
  WHEN 'provider.rate_limited' THEN (NEW.error_code='rate_limit' AND COALESCE(OLD.error_code,'')!='rate_limit')
  WHEN 'quota.exhausted' THEN (NEW.error_code IN('quota','quota_exceeded','quota_exhausted','daily_limit') AND COALESCE(OLD.error_code,'')!=NEW.error_code)
  WHEN 'evidence.missing' THEN (NEW.state='completed' AND OLD.state!='completed' AND
   ((NEW.tool IN('evidence','knowledge') AND json_type(NEW.result_json,'$.scientific.matches')='array' AND json_array_length(NEW.result_json,'$.scientific.matches')=0)
    OR (NEW.tool='native_search' AND json_type(NEW.result_json,'$.native_search.packet.sources')='array' AND json_array_length(NEW.result_json,'$.native_search.packet.sources')=0)))
  WHEN 'review.failed' THEN (NEW.tool='review' AND NEW.state='completed' AND OLD.state!='completed' AND
   (json_extract(NEW.result_json,'$.scientific.checks.nonempty')=0 OR json_array_length(NEW.result_json,'$.scientific.checks.unknown_source_ids')>0))
  ELSE 0 END WHERE j.owner_id=NEW.owner_id AND j.workflow_id=NEW.workflow_id;
 INSERT OR IGNORE INTO office_runtime_events(event_id,owner_id,project_id,workflow_id,task_id,kind,timestamp,idempotency_key,payload,expires_at)
 SELECT NEW.workflow_id||':'||NEW.task_id||':'||NEW.version||':'||s.task_id||':agent.handoff',NEW.owner_id,j.project_id,NEW.workflow_id,NEW.task_id,
 'agent.handoff',NEW.updated_at,NEW.workflow_id||':'||NEW.task_id||':'||NEW.version||':'||s.task_id||':agent.handoff',
 json_object('sender',s.role,'receiver',NEW.role,'source_task_id',s.task_id,'source_version',s.version,'receiver_input_sha256',NEW.prepared_sha256,'status','prepared_for_owner_review'),NEW.updated_at+604800
 FROM ai_workflow_runtime_jobs j JOIN ai_workflow_runtime_nodes s USING(owner_id,workflow_id)
 WHERE NEW.state='waiting_approval' AND j.owner_id=NEW.owner_id AND j.workflow_id=NEW.workflow_id
 AND s.state='completed' AND s.task_id IN(SELECT value FROM json_each(NEW.deps_json));
 INSERT OR IGNORE INTO office_runtime_events(event_id,owner_id,project_id,workflow_id,kind,timestamp,idempotency_key,payload,expires_at)
 SELECT NEW.workflow_id||':'||j.version||':workflow.completed',NEW.owner_id,j.project_id,NEW.workflow_id,'workflow.completed',NEW.updated_at,
 NEW.workflow_id||':'||j.version||':workflow.completed',json_object('status','completed','human_review_required',1),NEW.updated_at+604800
 FROM ai_workflow_runtime_jobs j WHERE j.owner_id=NEW.owner_id AND j.workflow_id=NEW.workflow_id AND j.control='queued'
 AND NEW.state='completed' AND NOT EXISTS(SELECT 1 FROM ai_workflow_runtime_nodes n WHERE n.owner_id=NEW.owner_id AND n.workflow_id=NEW.workflow_id AND n.state!='completed');
END;
CREATE TRIGGER IF NOT EXISTS runtime_experience_created AFTER INSERT ON ai_workflow_memory
 WHEN json_extract(CASE WHEN json_valid(NEW.content) THEN NEW.content ELSE '{}' END,'$.schema')='office.experience.v1' BEGIN
 INSERT OR IGNORE INTO office_runtime_events(event_id,owner_id,project_id,workflow_id,kind,timestamp,idempotency_key,payload,expires_at)
 VALUES(NEW.memory_id||':'||NEW.version||':experience.created',NEW.owner_id,NEW.project_id,json_extract(NEW.content,'$.source.workflow_id'),'experience.created',NEW.updated_at,
 NEW.memory_id||':'||NEW.version||':experience.created',json_object('memory_id',NEW.memory_id,'version',NEW.version,'agent_id',NEW.agent_id,'status',json_extract(NEW.content,'$.status')),NEW.updated_at+604800);
END;
CREATE TRIGGER IF NOT EXISTS runtime_skill_event AFTER INSERT ON office_skill_events BEGIN
 INSERT OR IGNORE INTO office_runtime_events(event_id,owner_id,project_id,kind,timestamp,idempotency_key,payload,expires_at)
 VALUES(NEW.event_id,NEW.owner_id,NEW.project_id,NEW.kind,NEW.timestamp,NEW.event_id,
 json_object('skill_id',NEW.skill_id,'version',NEW.version,'event_id',NEW.event_id),NEW.timestamp+604800);
END;
