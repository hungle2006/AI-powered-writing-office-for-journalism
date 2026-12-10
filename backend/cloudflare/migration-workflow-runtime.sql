-- Additive extension of ai_workflows. No changes to identity, vault or old drafts.
CREATE TABLE IF NOT EXISTS ai_workflow_runtime_jobs(
 owner_id TEXT NOT NULL,workflow_id TEXT NOT NULL,project_id TEXT NOT NULL,
 project_revision INTEGER NOT NULL,project_sha256 TEXT NOT NULL,
 control TEXT NOT NULL DEFAULT 'queued' CHECK(control IN('queued','paused','cancelled')),
 priority INTEGER NOT NULL DEFAULT 0,version INTEGER NOT NULL DEFAULT 1,
 updated_at INTEGER NOT NULL,events_json TEXT NOT NULL DEFAULT '[]',
 PRIMARY KEY(owner_id,workflow_id),
 FOREIGN KEY(owner_id,workflow_id) REFERENCES ai_workflows(owner_id,workflow_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS ai_workflow_runtime_nodes(
 owner_id TEXT NOT NULL,workflow_id TEXT NOT NULL,task_id TEXT NOT NULL,request_id TEXT NOT NULL,
 role TEXT NOT NULL,kind TEXT NOT NULL,tool TEXT,deps_json TEXT NOT NULL,input_json TEXT NOT NULL,
 state TEXT NOT NULL,version INTEGER NOT NULL DEFAULT 1,lease TEXT,expires_at INTEGER,
 prepared_sha256 TEXT,result_json TEXT,error_code TEXT,updated_at INTEGER NOT NULL,
 events_json TEXT NOT NULL DEFAULT '[]',attempts INTEGER NOT NULL DEFAULT 0,
 PRIMARY KEY(owner_id,workflow_id,task_id),UNIQUE(owner_id,request_id),
 FOREIGN KEY(owner_id,workflow_id) REFERENCES ai_workflows(owner_id,workflow_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS workflow_runtime_ready ON ai_workflow_runtime_nodes(owner_id,workflow_id,state);
CREATE TABLE IF NOT EXISTS ai_workflow_memory(
 owner_id TEXT NOT NULL,project_id TEXT NOT NULL,memory_id TEXT NOT NULL,scope TEXT NOT NULL,
 agent_id TEXT,session_id TEXT,title TEXT NOT NULL,content TEXT NOT NULL,provenance_json TEXT NOT NULL,
 version INTEGER NOT NULL DEFAULT 1,updated_at INTEGER NOT NULL,expires_at INTEGER NOT NULL,
 PRIMARY KEY(owner_id,project_id,memory_id),FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);
