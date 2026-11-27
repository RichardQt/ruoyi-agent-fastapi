-- ----------------------------
-- AI 智能体模型凭证同步表
-- ----------------------------
create table if not exists ai_agent_model_binding (
  binding_id       bigint(20)      not null auto_increment    comment '绑定主键',
  model_id         bigint(20)      not null                   comment 'AI模型ID',
  credential_id    varchar(255)    not null                   comment 'AgentScope凭证ID',
  credential_type  varchar(64)     not null                   comment 'AgentScope凭证类型',
  model_class      varchar(64)     not null default ''        comment 'AgentScope模型实现类',
  config_hash      char(64)        not null                   comment '配置哈希',
  sync_status      char(1)         not null default '0'       comment '同步状态(0成功,1待同步,2不支持,3失败)',
  sync_message     varchar(500)    default null               comment '同步消息',
  synced_at        datetime(3)     default null               comment '同步时间',
  create_time      datetime(3)     default null               comment '创建时间',
  update_time      datetime(3)     default null               comment '更新时间',
  primary key (binding_id),
  unique key uk_ai_agent_model_model (model_id)
) engine=innodb auto_increment=1 comment = 'AI智能体模型凭证同步表';

-- ----------------------------
-- AI 智能体用户代理表
-- ----------------------------
create table if not exists ai_agent_profile (
  profile_id           bigint(20)   not null auto_increment    comment '代理主键',
  user_id              bigint(20)   not null                   comment '用户ID',
  agent_key            varchar(64)  not null default 'default' comment '代理键',
  agentscope_agent_id  varchar(255) default null               comment 'AgentScope代理ID',
  name                 varchar(100) not null                   comment '代理名称',
  system_prompt        text         default null               comment '系统提示词',
  sync_status          char(1)      not null default '1'       comment '同步状态(0成功,1待同步,2不支持,3失败)',
  sync_message         varchar(500) default null               comment '同步消息',
  synced_at            datetime(3)  default null               comment '同步时间',
  create_time          datetime(3)  default null               comment '创建时间',
  update_time          datetime(3)  default null               comment '更新时间',
  primary key (profile_id),
  unique key uk_ai_agent_profile_user_key (user_id, agent_key)
) engine=innodb auto_increment=1 comment = 'AI智能体用户代理表';
