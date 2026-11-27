-- ----------------------------
-- AI 智能体模型凭证同步表
-- ----------------------------
create table if not exists ai_agent_model_binding (
  binding_id       bigserial       not null,
  model_id         bigint          not null,
  credential_id    varchar(255)    not null,
  credential_type  varchar(64)     not null,
  model_class      varchar(64)     not null default '',
  config_hash      char(64)        not null,
  sync_status      char(1)         not null default '0',
  sync_message     varchar(500)    default null,
  synced_at        timestamp(3) with time zone,
  create_time      timestamp(3) with time zone,
  update_time      timestamp(3) with time zone,
  primary key (binding_id)
);
comment on table ai_agent_model_binding is 'AI智能体模型凭证同步表';
comment on column ai_agent_model_binding.binding_id is '绑定主键';
comment on column ai_agent_model_binding.model_id is 'AI模型ID';
comment on column ai_agent_model_binding.credential_id is 'AgentScope凭证ID';
comment on column ai_agent_model_binding.credential_type is 'AgentScope凭证类型';
comment on column ai_agent_model_binding.model_class is 'AgentScope模型实现类';
comment on column ai_agent_model_binding.config_hash is '配置哈希';
comment on column ai_agent_model_binding.sync_status is '同步状态(0成功,1待同步,2不支持,3失败)';
comment on column ai_agent_model_binding.sync_message is '同步消息';
comment on column ai_agent_model_binding.synced_at is '同步时间';
comment on column ai_agent_model_binding.create_time is '创建时间';
comment on column ai_agent_model_binding.update_time is '更新时间';
create unique index if not exists uk_ai_agent_model_model on ai_agent_model_binding (model_id);

-- ----------------------------
-- AI 智能体用户代理表
-- ----------------------------
create table if not exists ai_agent_profile (
  profile_id           bigserial       not null,
  user_id              bigint          not null,
  agent_key            varchar(64)     not null default 'default',
  agentscope_agent_id  varchar(255)    default null,
  name                 varchar(100)    not null,
  system_prompt        text            default null,
  sync_status          char(1)         not null default '1',
  sync_message         varchar(500)    default null,
  synced_at            timestamp(3) with time zone,
  create_time          timestamp(3) with time zone,
  update_time          timestamp(3) with time zone,
  primary key (profile_id)
);
comment on table ai_agent_profile is 'AI智能体用户代理表';
comment on column ai_agent_profile.profile_id is '代理主键';
comment on column ai_agent_profile.user_id is '用户ID';
comment on column ai_agent_profile.agent_key is '代理键';
comment on column ai_agent_profile.agentscope_agent_id is 'AgentScope代理ID';
comment on column ai_agent_profile.name is '代理名称';
comment on column ai_agent_profile.system_prompt is '系统提示词';
comment on column ai_agent_profile.sync_status is '同步状态(0成功,1待同步,2不支持,3失败)';
comment on column ai_agent_profile.sync_message is '同步消息';
comment on column ai_agent_profile.synced_at is '同步时间';
comment on column ai_agent_profile.create_time is '创建时间';
comment on column ai_agent_profile.update_time is '更新时间';
create unique index if not exists uk_ai_agent_profile_user_key on ai_agent_profile (user_id, agent_key);
