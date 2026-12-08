-- ============================================================================
-- Marketing Pulse — Migration 001: Authentication & Session Tables
-- ============================================================================
-- Safe, repeatable migration. Preserves all existing 7 tables, records,
-- constraints, and SQL analytical views.
-- ============================================================================

USE marketing_pulse;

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
