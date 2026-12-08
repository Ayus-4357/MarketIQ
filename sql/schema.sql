-- ============================================================================
-- Marketing Pulse — MySQL 8.0 Relational Schema (Phase 1)
-- ============================================================================
-- Supports:
--   * Multi-source B2B marketing ETL (campaigns, web events, CRM leads)
--   * Idempotent upserts via primary / unique business keys
--   * Pipeline execution auditing (etl_runs) & row-level DQ logging
--   * Downstream SQL analytics views (Phase 3) & FastAPI endpoints (Phase 4)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS marketing_pulse
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE marketing_pulse;

-- ----------------------------------------------------------------------------
-- 1. Operational Audit Tables
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS etl_runs (
  run_id             VARCHAR(40)  PRIMARY KEY,
  started_at         DATETIME     NOT NULL,
  finished_at        DATETIME     NULL,
  duration_sec       DECIMAL(10, 2) NULL,
  status             ENUM('RUNNING', 'SUCCESS', 'PARTIAL_SUCCESS', 'FAILED') NOT NULL,
  source_files       VARCHAR(255) NOT NULL,
  rows_read          INT          NOT NULL DEFAULT 0,
  rows_valid         INT          NOT NULL DEFAULT 0,
  duplicates_removed INT          NOT NULL DEFAULT 0,
  rows_quarantined   INT          NOT NULL DEFAULT 0,
  rows_loaded        INT          NOT NULL DEFAULT 0,
  error_message      TEXT         NULL,
  CONSTRAINT chk_etl_runs_counts CHECK (
    rows_read >= 0
    AND rows_valid >= 0
    AND duplicates_removed >= 0
    AND rows_quarantined >= 0
    AND rows_loaded >= 0
  ),
  INDEX idx_etl_runs_status_started (status, started_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS data_quality_issues (
  issue_id            BIGINT       AUTO_INCREMENT PRIMARY KEY,
  run_id              VARCHAR(40)  NOT NULL,
  source_name         ENUM('campaigns', 'web_events', 'crm_leads') NOT NULL,
  record_identifier   VARCHAR(120) NULL,
  issue_type          VARCHAR(60)  NOT NULL,
  severity            ENUM('ERROR', 'WARNING') NOT NULL,
  field_name          VARCHAR(80)  NULL,
  issue_detail        VARCHAR(500) NOT NULL,
  raw_payload_snippet TEXT         NULL,
  detected_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_dq_run
    FOREIGN KEY (run_id) REFERENCES etl_runs(run_id)
    ON DELETE CASCADE,
  INDEX idx_dq_run_source_severity (run_id, source_name, severity),
  INDEX idx_dq_issue_type (issue_type)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 2. Dimension Tables
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS dim_campaigns (
  campaign_id   VARCHAR(32)    PRIMARY KEY,
  campaign_name VARCHAR(150)   NOT NULL,
  channel       VARCHAR(60)    NOT NULL,
  objective     VARCHAR(80)    NOT NULL,
  status        ENUM('active', 'paused', 'completed') NOT NULL DEFAULT 'active',
  region        VARCHAR(60)    NOT NULL,
  start_date    DATE           NOT NULL,
  end_date      DATE           NULL,
  budget        DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  created_at    TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT chk_campaign_budget CHECK (budget >= 0),
  CONSTRAINT chk_campaign_dates CHECK (end_date IS NULL OR end_date >= start_date),
  INDEX idx_campaigns_channel_status (channel, status),
  INDEX idx_campaigns_region (region)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_accounts (
  account_id   VARCHAR(32)  PRIMARY KEY,
  account_name VARCHAR(150) NOT NULL,
  industry     VARCHAR(80)  NOT NULL,
  company_size VARCHAR(40)  NOT NULL,
  region       VARCHAR(60)  NOT NULL,
  created_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_accounts_industry_region (industry, region),
  INDEX idx_accounts_size (company_size)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 3. Fact Tables
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fact_campaign_performance (
  performance_id BIGINT         AUTO_INCREMENT PRIMARY KEY,
  campaign_id    VARCHAR(32)    NOT NULL,
  metric_date    DATE           NOT NULL,
  impressions    INT            NOT NULL DEFAULT 0,
  clicks         INT            NOT NULL DEFAULT 0,
  spend          DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  etl_run_id     VARCHAR(40)    NOT NULL,
  loaded_at      TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_campaign_metric_date (campaign_id, metric_date),
  CONSTRAINT fk_perf_campaign
    FOREIGN KEY (campaign_id) REFERENCES dim_campaigns(campaign_id),
  CONSTRAINT fk_perf_run
    FOREIGN KEY (etl_run_id) REFERENCES etl_runs(run_id),
  CONSTRAINT chk_perf_metrics CHECK (
    impressions >= 0
    AND clicks >= 0
    AND clicks <= impressions
    AND spend >= 0
  ),
  INDEX idx_perf_metric_date (metric_date, campaign_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fact_web_events (
  event_id        VARCHAR(40)  PRIMARY KEY,
  account_id      VARCHAR(32)  NOT NULL,
  campaign_id     VARCHAR(32)  NULL,
  session_id      VARCHAR(64)  NOT NULL,
  event_type      VARCHAR(60)  NOT NULL,
  page_url        VARCHAR(255) NOT NULL,
  event_timestamp DATETIME     NOT NULL,
  etl_run_id      VARCHAR(40)  NOT NULL,
  loaded_at       TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_event_account
    FOREIGN KEY (account_id) REFERENCES dim_accounts(account_id),
  CONSTRAINT fk_event_campaign
    FOREIGN KEY (campaign_id) REFERENCES dim_campaigns(campaign_id),
  CONSTRAINT fk_event_run
    FOREIGN KEY (etl_run_id) REFERENCES etl_runs(run_id),
  INDEX idx_web_events_account_ts (account_id, event_timestamp),
  INDEX idx_web_events_campaign_type (campaign_id, event_type)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fact_leads (
  lead_id        VARCHAR(32)    PRIMARY KEY,
  account_id     VARCHAR(32)    NOT NULL,
  campaign_id    VARCHAR(32)    NULL,
  lead_stage     ENUM('Lead', 'MQL', 'SQL', 'Opportunity', 'Closed-Won') NOT NULL,
  lead_status    ENUM('New', 'Nurturing', 'Qualified', 'Open', 'Converted', 'Disqualified') NOT NULL,
  is_converted   BOOLEAN        NOT NULL DEFAULT FALSE,
  revenue_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  created_date   DATE           NOT NULL,
  converted_date DATE           NULL,
  updated_at     DATETIME       NOT NULL,
  etl_run_id     VARCHAR(40)    NOT NULL,
  loaded_at      TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_lead_account
    FOREIGN KEY (account_id) REFERENCES dim_accounts(account_id),
  CONSTRAINT fk_lead_campaign
    FOREIGN KEY (campaign_id) REFERENCES dim_campaigns(campaign_id),
  CONSTRAINT fk_lead_run
    FOREIGN KEY (etl_run_id) REFERENCES etl_runs(run_id),
  CONSTRAINT chk_lead_revenue CHECK (revenue_amount >= 0),
  CONSTRAINT chk_lead_dates CHECK (converted_date IS NULL OR converted_date >= created_date),
  INDEX idx_leads_campaign_converted (campaign_id, is_converted),
  INDEX idx_leads_account_stage (account_id, lead_stage),
  INDEX idx_leads_created_date (created_date)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 4. Authentication & Session Tables (Migration 001)
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS users (
  user_id       BIGINT       AUTO_INCREMENT PRIMARY KEY,
  full_name     VARCHAR(120) NOT NULL,
  email         VARCHAR(255) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role          ENUM('analyst', 'admin') NOT NULL DEFAULT 'analyst',
  is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
  token_version INT          NOT NULL DEFAULT 1,
  created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_users_email (email),
  CONSTRAINT chk_users_token_version CHECK (token_version >= 1)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS password_reset_tokens (
  reset_id    BIGINT      AUTO_INCREMENT PRIMARY KEY,
  user_id     BIGINT      NOT NULL,
  token_hash  CHAR(64)    NOT NULL,
  expires_at  DATETIME    NOT NULL,
  used_at     DATETIME    NULL,
  created_at  DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_reset_token_hash (token_hash),
  CONSTRAINT fk_reset_user
    FOREIGN KEY (user_id) REFERENCES users(user_id)
    ON DELETE CASCADE,
  INDEX idx_reset_user_expires (user_id, expires_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS revoked_tokens (
  jti        VARCHAR(64) PRIMARY KEY,
  user_id    BIGINT      NOT NULL,
  expires_at DATETIME    NOT NULL,
  revoked_at DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_revoked_user
    FOREIGN KEY (user_id) REFERENCES users(user_id)
    ON DELETE CASCADE,
  INDEX idx_revoked_expires (expires_at)
) ENGINE=InnoDB;
