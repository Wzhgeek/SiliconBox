BEGIN;

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TABLE IF NOT EXISTS projects (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  code VARCHAR(64) UNIQUE NOT NULL,
  name VARCHAR(255) NOT NULL,
  scenario_type VARCHAR(64) NOT NULL CHECK (scenario_type ~ '^[a-z][a-z0-9_]{1,63}$'),
  status VARCHAR(32) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'processing', 'ready', 'archived', 'error')),
  description TEXT,
  demo_dataset_code VARCHAR(64),
  created_by VARCHAR(64),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  name VARCHAR(255) NOT NULL,
  source_type VARCHAR(32) NOT NULL CHECK (source_type IN ('upload', 'demo', 'manual')),
  file_type VARCHAR(32) NOT NULL CHECK (file_type IN ('pdf', 'docx', 'txt', 'md', 'json', 'csv')),
  storage_path TEXT NOT NULL,
  content_text TEXT,
  parse_status VARCHAR(32) NOT NULL DEFAULT 'pending' CHECK (parse_status IN ('pending', 'running', 'success', 'failed')),
  parse_error TEXT,
  meta_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  job_type VARCHAR(32) NOT NULL CHECK (job_type IN ('parse', 'extract', 'graph_sync', 'agent_init', 'simulate', 'simulation', 'report', 'industry_import', 'industry_review', 'industry_report')),
  status VARCHAR(32) NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'success', 'failed', 'cancelled')),
  progress NUMERIC(5,2) NOT NULL DEFAULT 0,
  request_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  error_message TEXT,
  started_at TIMESTAMPTZ,
  finished_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS entities (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  entity_code VARCHAR(64) NOT NULL,
  entity_type VARCHAR(32) NOT NULL CHECK (entity_type IN ('person', 'org', 'place', 'event', 'evidence', 'resource')),
  name VARCHAR(255) NOT NULL,
  summary TEXT,
  description TEXT,
  attrs_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  confidence_score NUMERIC(5,4),
  source_document_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  first_seen_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(project_id, entity_code)
);

CREATE TABLE IF NOT EXISTS relationships (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  relation_code VARCHAR(64) NOT NULL,
  from_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
  to_entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
  relation_type VARCHAR(64) NOT NULL CHECK (relation_type IN (
    'knows', 'supports', 'opposes', 'participates_in', 'located_at',
    'caused_by', 'owns', 'suggests', 'conflicts_with'
  )),
  directionality VARCHAR(16) NOT NULL DEFAULT 'directed' CHECK (directionality IN ('directed', 'undirected')),
  weight NUMERIC(8,4),
  confidence_score NUMERIC(5,4),
  attrs_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  source_document_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(project_id, relation_code),
  CHECK (from_entity_id <> to_entity_id)
);

CREATE TABLE IF NOT EXISTS simulation_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  parent_run_id UUID REFERENCES simulation_runs(id) ON DELETE SET NULL,
  based_on_branch_id UUID,
  run_name VARCHAR(255) NOT NULL,
  scenario_type VARCHAR(64) NOT NULL CHECK (scenario_type ~ '^[a-z][a-z0-9_]{1,63}$'),
  status VARCHAR(32) NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'success', 'failed')),
  max_rounds INT NOT NULL DEFAULT 10 CHECK (max_rounds > 0),
  current_round INT NOT NULL DEFAULT 0 CHECK (current_round >= 0),
  stop_reason VARCHAR(64),
  config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  summary_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  started_at TIMESTAMPTZ,
  finished_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS agents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
  role_type VARCHAR(64) NOT NULL CHECK (char_length(btrim(role_type)) > 0),
  status VARCHAR(32) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'disabled')),
  goals_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  beliefs_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  traits_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  knowledge_scope_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  relations_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  action_space_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  persona_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  init_source VARCHAR(32) NOT NULL DEFAULT 'template' CHECK (init_source IN ('template', 'llm', 'manual')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(project_id, entity_id)
);

CREATE TABLE IF NOT EXISTS hypothesis_branches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  run_id UUID NOT NULL REFERENCES simulation_runs(id) ON DELETE CASCADE,
  parent_branch_id UUID REFERENCES hypothesis_branches(id) ON DELETE SET NULL,
  source_state_id UUID,
  branch_name VARCHAR(255) NOT NULL,
  trigger_type VARCHAR(32) NOT NULL CHECK (trigger_type IN ('auto', 'intervention', 'manual')),
  trigger_round_no INT NOT NULL CHECK (trigger_round_no >= 0),
  trigger_reason TEXT,
  probability_score NUMERIC(5,4),
  risk_score NUMERIC(5,4),
  branch_status VARCHAR(32) NOT NULL DEFAULT 'generated' CHECK (branch_status IN ('generated', 'simulated', 'merged', 'discarded')),
  branch_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS world_states (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  run_id UUID NOT NULL REFERENCES simulation_runs(id) ON DELETE CASCADE,
  branch_id UUID REFERENCES hypothesis_branches(id) ON DELETE SET NULL,
  round_no INT NOT NULL CHECK (round_no >= 0),
  snapshot_json JSONB NOT NULL,
  state_hash VARCHAR(128),
  is_checkpoint BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (run_id, branch_id, round_no)
);

ALTER TABLE hypothesis_branches
  ADD CONSTRAINT fk_hypothesis_branches_source_state
  FOREIGN KEY (source_state_id) REFERENCES world_states(id) ON DELETE CASCADE;

ALTER TABLE simulation_runs
  ADD CONSTRAINT fk_simulation_runs_based_on_branch
  FOREIGN KEY (based_on_branch_id) REFERENCES hypothesis_branches(id) ON DELETE SET NULL;

CREATE TABLE IF NOT EXISTS timeline_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  run_id UUID REFERENCES simulation_runs(id) ON DELETE CASCADE,
  branch_id UUID REFERENCES hypothesis_branches(id) ON DELETE SET NULL,
  event_code VARCHAR(64) NOT NULL,
  event_type VARCHAR(32) NOT NULL CHECK (event_type IN ('extracted', 'simulated', 'intervention', 'system')),
  title VARCHAR(255) NOT NULL,
  description TEXT,
  happened_at_label VARCHAR(64),
  happened_at_ts TIMESTAMPTZ,
  round_no INT,
  importance_score NUMERIC(5,2),
  cause_event_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  related_entity_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(project_id, event_code)
);

CREATE TABLE IF NOT EXISTS interventions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  run_id UUID REFERENCES simulation_runs(id) ON DELETE CASCADE,
  branch_id UUID REFERENCES hypothesis_branches(id) ON DELETE CASCADE,
  target_round_no INT,
  intervention_type VARCHAR(32) NOT NULL CHECK (intervention_type IN (
    'info_exposed', 'evidence_revealed', 'public_statement', 'manual_adjustment'
  )),
  title VARCHAR(255) NOT NULL,
  raw_input TEXT NOT NULL,
  normalized_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  impact_scope_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  status VARCHAR(32) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'applied', 'failed')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  applied_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS reports (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  run_id UUID REFERENCES simulation_runs(id) ON DELETE CASCADE,
  branch_id UUID REFERENCES hypothesis_branches(id) ON DELETE CASCADE,
  report_type VARCHAR(32) NOT NULL CHECK (report_type IN ('simple', 'detailed')),
  title VARCHAR(255) NOT NULL,
  status VARCHAR(32) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'ready', 'failed')),
  report_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  markdown_content TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scenario_definitions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scenario_type VARCHAR(64) UNIQUE NOT NULL,
  display_name VARCHAR(255) NOT NULL,
  description VARCHAR(2000),
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  version_no INTEGER NOT NULL DEFAULT 1,
  config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  published_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scenario_role_templates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scenario_id UUID NOT NULL REFERENCES scenario_definitions(id) ON DELETE CASCADE,
  role_type VARCHAR(64) NOT NULL,
  display_name VARCHAR(255) NOT NULL,
  entity_match_rules JSONB NOT NULL DEFAULT '{}'::jsonb,
  config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (scenario_id, role_type)
);

CREATE TABLE IF NOT EXISTS scenario_rule_configs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scenario_id UUID NOT NULL REFERENCES scenario_definitions(id) ON DELETE CASCADE,
  config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scenario_interaction_templates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scenario_id UUID NOT NULL REFERENCES scenario_definitions(id) ON DELETE CASCADE,
  template_code VARCHAR(64) NOT NULL,
  display_name VARCHAR(255) NOT NULL,
  config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (scenario_id, template_code)
);

CREATE TABLE IF NOT EXISTS scenario_graph_policies (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scenario_id UUID NOT NULL REFERENCES scenario_definitions(id) ON DELETE CASCADE,
  policy_code VARCHAR(64) NOT NULL,
  display_name VARCHAR(255) NOT NULL,
  config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (scenario_id, policy_code)
);

CREATE TABLE IF NOT EXISTS scenario_report_templates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scenario_id UUID NOT NULL REFERENCES scenario_definitions(id) ON DELETE CASCADE,
  template_code VARCHAR(64) NOT NULL,
  display_name VARCHAR(255) NOT NULL,
  config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (scenario_id, template_code)
);

CREATE TABLE IF NOT EXISTS scenario_config_errors (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scenario_id UUID REFERENCES scenario_definitions(id) ON DELETE SET NULL,
  scenario_type VARCHAR(64) NOT NULL,
  code VARCHAR(64) NOT NULL,
  message VARCHAR(500) NOT NULL,
  field_errors JSONB NOT NULL DEFAULT '[]'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scenario_templates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scenario_type VARCHAR(64) NOT NULL CHECK (scenario_type ~ '^[a-z][a-z0-9_]{1,63}$'),
  template_code VARCHAR(64) UNIQUE NOT NULL,
  name VARCHAR(255) NOT NULL,
  description TEXT,
  rule_config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  agent_seed_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  branch_strategy_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS llm_providers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  provider_code VARCHAR(64) UNIQUE NOT NULL,
  display_name VARCHAR(255) NOT NULL,
  provider_kind VARCHAR(64) NOT NULL,
  transport_kind VARCHAR(64) NOT NULL DEFAULT 'openai_compatible',
  endpoint_type VARCHAR(64) NOT NULL DEFAULT 'chat_completions',
  base_url TEXT,
  api_key TEXT,
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  health_status VARCHAR(32) NOT NULL DEFAULT 'unknown',
  config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS llm_models (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  provider_id UUID REFERENCES llm_providers(id) ON DELETE SET NULL,
  base_url TEXT,
  api_key TEXT,
  model_code VARCHAR(128) UNIQUE NOT NULL,
  display_name VARCHAR(255) NOT NULL,
  model_family VARCHAR(64),
  context_window INT,
  upstream_model_id VARCHAR(128),
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  capabilities_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  tags_json JSONB NOT NULL DEFAULT '[]'::jsonb,
  config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS llm_model_catalog (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  provider_id UUID NOT NULL REFERENCES llm_providers(id) ON DELETE CASCADE,
  model_code VARCHAR(128) NOT NULL,
  display_name VARCHAR(255) NOT NULL,
  model_family VARCHAR(64),
  context_window INT,
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  capabilities_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  pricing_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  source_meta_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(provider_id, model_code)
);

CREATE TABLE IF NOT EXISTS llm_routing_policies (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  policy_code VARCHAR(128) UNIQUE NOT NULL,
  name VARCHAR(255) NOT NULL,
  task_type VARCHAR(64) NOT NULL,
  mode VARCHAR(64) NOT NULL DEFAULT 'default',
  project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
  provider_id UUID REFERENCES llm_providers(id) ON DELETE SET NULL,
  model_id UUID REFERENCES llm_models(id) ON DELETE SET NULL,
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  priority INT NOT NULL DEFAULT 100,
  config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS llm_routing_candidates (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  policy_id UUID NOT NULL REFERENCES llm_routing_policies(id) ON DELETE CASCADE,
  order_no INT NOT NULL DEFAULT 1,
  provider_id UUID REFERENCES llm_providers(id) ON DELETE SET NULL,
  model_id UUID REFERENCES llm_models(id) ON DELETE SET NULL,
  enabled BOOLEAN NOT NULL DEFAULT TRUE,
  config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(policy_id, order_no)
);

CREATE INDEX IF NOT EXISTS idx_projects_scenario_type ON projects(scenario_type);
CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);
CREATE INDEX IF NOT EXISTS idx_documents_project_id ON documents(project_id);
CREATE INDEX IF NOT EXISTS idx_documents_parse_status ON documents(parse_status);
CREATE INDEX IF NOT EXISTS idx_jobs_project_id ON jobs(project_id);
CREATE INDEX IF NOT EXISTS idx_jobs_type_status ON jobs(job_type, status);
CREATE INDEX IF NOT EXISTS idx_entities_project_id ON entities(project_id);
CREATE INDEX IF NOT EXISTS idx_entities_type ON entities(entity_type);
CREATE INDEX IF NOT EXISTS idx_relationships_project_id ON relationships(project_id);
CREATE INDEX IF NOT EXISTS idx_relationships_from_to ON relationships(from_entity_id, to_entity_id);
CREATE INDEX IF NOT EXISTS idx_relationships_type ON relationships(relation_type);
CREATE INDEX IF NOT EXISTS idx_simulation_runs_project_id ON simulation_runs(project_id);
CREATE INDEX IF NOT EXISTS idx_simulation_runs_status ON simulation_runs(status);
CREATE INDEX IF NOT EXISTS idx_agents_project_id ON agents(project_id);
CREATE INDEX IF NOT EXISTS idx_agents_role_type ON agents(role_type);
CREATE INDEX IF NOT EXISTS idx_hypothesis_branches_run_id ON hypothesis_branches(run_id);
CREATE INDEX IF NOT EXISTS idx_hypothesis_branches_source_state_id ON hypothesis_branches(source_state_id);
CREATE INDEX IF NOT EXISTS idx_world_states_run_id ON world_states(run_id);
CREATE INDEX IF NOT EXISTS idx_world_states_branch_round ON world_states(branch_id, round_no);
CREATE INDEX IF NOT EXISTS idx_timeline_events_project_id ON timeline_events(project_id);
CREATE INDEX IF NOT EXISTS idx_timeline_events_run_id ON timeline_events(run_id);
CREATE INDEX IF NOT EXISTS idx_timeline_events_branch_id ON timeline_events(branch_id);
CREATE INDEX IF NOT EXISTS idx_timeline_events_round_no ON timeline_events(round_no);
CREATE INDEX IF NOT EXISTS idx_interventions_project_id ON interventions(project_id);
CREATE INDEX IF NOT EXISTS idx_interventions_run_id ON interventions(run_id);
CREATE INDEX IF NOT EXISTS idx_reports_project_id ON reports(project_id);
CREATE INDEX IF NOT EXISTS idx_reports_run_branch ON reports(run_id, branch_id);
CREATE INDEX IF NOT EXISTS idx_scenario_definitions_type ON scenario_definitions(scenario_type);
CREATE INDEX IF NOT EXISTS idx_scenario_definitions_enabled ON scenario_definitions(enabled);
CREATE INDEX IF NOT EXISTS idx_scenario_role_templates_scenario_id ON scenario_role_templates(scenario_id);
CREATE INDEX IF NOT EXISTS idx_scenario_rule_configs_scenario_id ON scenario_rule_configs(scenario_id);
CREATE INDEX IF NOT EXISTS idx_scenario_interaction_templates_scenario_id ON scenario_interaction_templates(scenario_id);
CREATE INDEX IF NOT EXISTS idx_scenario_graph_policies_scenario_id ON scenario_graph_policies(scenario_id);
CREATE INDEX IF NOT EXISTS idx_scenario_report_templates_scenario_id ON scenario_report_templates(scenario_id);
CREATE INDEX IF NOT EXISTS idx_scenario_config_errors_scenario_id ON scenario_config_errors(scenario_id);
CREATE INDEX IF NOT EXISTS idx_scenario_config_errors_scenario_type ON scenario_config_errors(scenario_type);
CREATE INDEX IF NOT EXISTS idx_llm_providers_code ON llm_providers(provider_code);
CREATE INDEX IF NOT EXISTS idx_llm_models_code ON llm_models(model_code);
CREATE INDEX IF NOT EXISTS idx_llm_models_provider_id ON llm_models(provider_id);
CREATE INDEX IF NOT EXISTS idx_llm_model_catalog_provider_id ON llm_model_catalog(provider_id);
CREATE INDEX IF NOT EXISTS idx_llm_routing_task_mode ON llm_routing_policies(task_type, mode);
CREATE INDEX IF NOT EXISTS idx_llm_routing_project_id ON llm_routing_policies(project_id);
CREATE INDEX IF NOT EXISTS idx_llm_routing_candidates_policy_id ON llm_routing_candidates(policy_id);
CREATE INDEX IF NOT EXISTS idx_llm_routing_candidates_provider_id ON llm_routing_candidates(provider_id);
CREATE INDEX IF NOT EXISTS idx_llm_routing_candidates_model_id ON llm_routing_candidates(model_id);
CREATE INDEX IF NOT EXISTS idx_scenario_templates_type ON scenario_templates(scenario_type);

DROP TRIGGER IF EXISTS trg_projects_updated_at ON projects;
CREATE TRIGGER trg_projects_updated_at
BEFORE UPDATE ON projects
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_documents_updated_at ON documents;
CREATE TRIGGER trg_documents_updated_at
BEFORE UPDATE ON documents
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_entities_updated_at ON entities;
CREATE TRIGGER trg_entities_updated_at
BEFORE UPDATE ON entities
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_relationships_updated_at ON relationships;
CREATE TRIGGER trg_relationships_updated_at
BEFORE UPDATE ON relationships
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_agents_updated_at ON agents;
CREATE TRIGGER trg_agents_updated_at
BEFORE UPDATE ON agents
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_reports_updated_at ON reports;
CREATE TRIGGER trg_reports_updated_at
BEFORE UPDATE ON reports
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_llm_providers_updated_at ON llm_providers;
CREATE TRIGGER trg_llm_providers_updated_at
BEFORE UPDATE ON llm_providers
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_llm_models_updated_at ON llm_models;
CREATE TRIGGER trg_llm_models_updated_at
BEFORE UPDATE ON llm_models
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_llm_model_catalog_updated_at ON llm_model_catalog;
CREATE TRIGGER trg_llm_model_catalog_updated_at
BEFORE UPDATE ON llm_model_catalog
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_llm_routing_policies_updated_at ON llm_routing_policies;
CREATE TRIGGER trg_llm_routing_policies_updated_at
BEFORE UPDATE ON llm_routing_policies
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_llm_routing_candidates_updated_at ON llm_routing_candidates;
CREATE TRIGGER trg_llm_routing_candidates_updated_at
BEFORE UPDATE ON llm_routing_candidates
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

COMMIT;
