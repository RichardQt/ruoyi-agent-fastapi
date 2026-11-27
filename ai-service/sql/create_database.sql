-- Run this as a MySQL administrator.
-- Replace <password> with a strong password and use the same value in ai-service/.env.
-- AgentScope table names are generic (agents, sessions, messages, credentials, ...),
-- so this database MUST be separate from the RuoYi main database.

CREATE DATABASE IF NOT EXISTS ruoyi_agentscope
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'ruoyi_ai'@'127.0.0.1' IDENTIFIED BY '<password>';
ALTER USER 'ruoyi_ai'@'127.0.0.1' IDENTIFIED BY '<password>';

GRANT ALL PRIVILEGES ON ruoyi_agentscope.* TO 'ruoyi_ai'@'127.0.0.1';
FLUSH PRIVILEGES;
