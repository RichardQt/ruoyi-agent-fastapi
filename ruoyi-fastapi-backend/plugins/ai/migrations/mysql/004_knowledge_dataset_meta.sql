-- ----------------------------
-- AI 知识库可见性与归属元数据表
-- ----------------------------
create table if not exists ai_knowledge_dataset_meta (
  meta_id          bigint(20)      not null auto_increment    comment '元数据主键',
  dataset_id       varchar(64)     not null                   comment '知识库ID（上游RAGFlow ID）',
  owner_user_id    bigint(20)      not null                   comment '创建者用户ID',
  owner_user_name  varchar(64)     not null default ''        comment '创建者显示名称',
  owner_is_admin   char(1)         not null default '0'       comment '创建者是否管理员(0普通用户,1管理员)',
  visibility       varchar(16)     not null default 'private' comment '可见范围(private私有,public公开)',
  create_time      datetime(3)     default null               comment '创建时间',
  update_time      datetime(3)     default null               comment '更新时间',
  primary key (meta_id),
  unique key uk_ai_kb_dataset_meta_dataset (dataset_id),
  key idx_ai_kb_dataset_meta_owner (owner_user_id),
  key idx_ai_kb_dataset_meta_visibility (visibility)
) engine=innodb auto_increment=1 comment = 'AI知识库可见性与归属元数据表';
