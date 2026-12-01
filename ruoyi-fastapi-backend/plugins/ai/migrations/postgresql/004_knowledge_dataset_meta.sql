-- ----------------------------
-- AI 知识库可见性与归属元数据表
-- ----------------------------
create table if not exists ai_knowledge_dataset_meta (
  meta_id          bigserial       not null,
  dataset_id       varchar(64)     not null,
  owner_user_id    bigint          not null,
  owner_user_name  varchar(64)     not null default '',
  owner_is_admin   char(1)         not null default '0',
  visibility       varchar(16)     not null default 'private',
  create_time      timestamp(3) with time zone,
  update_time      timestamp(3) with time zone,
  primary key (meta_id)
);
comment on table ai_knowledge_dataset_meta is 'AI知识库可见性与归属元数据表';
comment on column ai_knowledge_dataset_meta.meta_id is '元数据主键';
comment on column ai_knowledge_dataset_meta.dataset_id is '知识库ID（上游RAGFlow ID）';
comment on column ai_knowledge_dataset_meta.owner_user_id is '创建者用户ID';
comment on column ai_knowledge_dataset_meta.owner_user_name is '创建者显示名称';
comment on column ai_knowledge_dataset_meta.owner_is_admin is '创建者是否管理员(0普通用户,1管理员)';
comment on column ai_knowledge_dataset_meta.visibility is '可见范围(private私有,public公开)';
comment on column ai_knowledge_dataset_meta.create_time is '创建时间';
comment on column ai_knowledge_dataset_meta.update_time is '更新时间';
create unique index if not exists uk_ai_kb_dataset_meta_dataset on ai_knowledge_dataset_meta (dataset_id);
create index if not exists idx_ai_kb_dataset_meta_owner on ai_knowledge_dataset_meta (owner_user_id);
create index if not exists idx_ai_kb_dataset_meta_visibility on ai_knowledge_dataset_meta (visibility);
