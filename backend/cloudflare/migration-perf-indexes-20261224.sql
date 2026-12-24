-- Additive D1 indexes to eliminate full table scans on workflow runtime queries
CREATE INDEX IF NOT EXISTS idx_runtime_nodes_owner_updated
  ON ai_workflow_runtime_nodes(owner_id, updated_at DESC, task_id);
CREATE INDEX IF NOT EXISTS idx_runtime_nodes_owner_busy
  ON ai_workflow_runtime_nodes(owner_id, state)
  WHERE state IN ('planning','retrieving','researching','reading','analyzing','computing','writing','reviewing');
