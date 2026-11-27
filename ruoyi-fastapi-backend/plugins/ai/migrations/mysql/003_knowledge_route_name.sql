-- ----------------------------
-- 修复知识库目录与其首页子菜单的路由名称冲突
-- 父目录由 path 生成 Knowledge，子菜单必须使用不同名称
-- ----------------------------
update sys_menu
set route_name = 'KnowledgeBase'
where path = 'index'
  and component = 'plugin/ai/knowledge/index';
