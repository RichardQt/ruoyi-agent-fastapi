from pathlib import Path

import pytest

from plugins.core.discovery.registry import PluginRegistry
from plugins.core.discovery.scanner import PluginScanner
from plugins.core.management.entity.vo.schemas import PluginModel
from plugins.core.validation.structure import PluginStructureChecker

BACKEND_ROOT = Path(__file__).resolve().parents[3]
PROJECT_ROOT = BACKEND_ROOT.parent

EXPECTED_AI_PERMISSIONS = {
    'ai:model:list',
    'ai:model:add',
    'ai:model:edit',
    'ai:model:remove',
    'ai:model:query',
    'ai:model:test',
    'ai:chat:list',
    'ai:agent:chat',
    'ai:agent:sync',
    'ai:agent:orchestration',
    'ai:agent:app',
    'ai:knowledge:list',
    'ai:knowledge:chat',
    'ai:knowledge:graph',
}
EXPECTED_AI_PYTHON_DEPENDENCIES: list[str] = []
EXPECTED_AI_VUE2_NPM_DEPENDENCIES = [
    '@antv/infographic==0.2.20',
    '@terrastruct/d2==0.1.33',
    'katex==0.16.28',
    'markstream-vue2==2.0.19',
    'mermaid==11.17.2',
    'shiki==3.23.0',
    'stream-diffs==0.0.2',
]
EXPECTED_AI_VUE3_NPM_DEPENDENCIES = [
    '@antv/infographic==0.2.20',
    '@terrastruct/d2==0.1.33',
    'katex==0.19.0',
    'markstream-vue==2.0.19',
    'mermaid==12.2.0',
    'shiki==3.23.0',
    'stream-diffs==0.0.2',
]
EXPECTED_AI_VUE3_NPM_DEV_DEPENDENCIES = ['vite-plugin-monaco-editor-esm==2.0.3']


def test_ai_plugin_template_can_be_discovered() -> None:
    """校验仓库内 AI 插件可以被插件扫描器读取。"""
    plugin = PluginScanner(BACKEND_ROOT / 'plugins').load_manifest(BACKEND_ROOT / 'plugins' / 'ai' / 'plugin.yaml')

    assert plugin.manifest.id == 'ai'
    assert plugin.manifest.version == '0.2.3'
    assert plugin.manifest.backend.module == 'plugins.ai'
    assert plugin.manifest.backend.migrations == [
        'migrations/mysql/001_init.sql',
        'migrations/postgresql/001_init.sql',
        'migrations/mysql/002_agent_platform.sql',
        'migrations/postgresql/002_agent_platform.sql',
        'migrations/mysql/003_knowledge_route_name.sql',
        'migrations/postgresql/003_knowledge_route_name.sql',
        'migrations/mysql/004_knowledge_dataset_meta.sql',
        'migrations/postgresql/004_knowledge_dataset_meta.sql',
    ]
    assert plugin.manifest.backend.seeds == [
        'seeds/mysql/ai_provider_type.sql',
        'seeds/postgresql/ai_provider_type.sql',
    ]

    menus = plugin.manifest.frontend.menus
    assert [menu.name for menu in menus] == ['AI 管理', '知识库', '智能体']
    assert [child.component for child in menus[0].children] == ['plugin/ai/model/index']
    assert [child.component for child in menus[1].children] == [
        'plugin/ai/knowledge/index',
        'plugin/ai/knowledge-chat/index',
        'plugin/ai/knowledge-graph/index',
    ]
    assert [child.component for child in menus[2].children] == [
        'plugin/ai/orchestration/index',
        'plugin/ai/apps/index',
        'plugin/ai/agent-chat/index',
    ]
    assert menus[1].children[0].route_name == 'KnowledgeBase'
    assert menus[2].children[2].route_name == 'AgentChat'

    assert set(plugin.manifest.permission_codes) == EXPECTED_AI_PERMISSIONS
    assert plugin.manifest.permission_name_map['ai:model:add'] == '新增模型'
    assert plugin.manifest.dependencies.python == EXPECTED_AI_PYTHON_DEPENDENCIES
    assert plugin.manifest.config.items == []


def test_ai_plugin_vue2_frontend_dependencies() -> None:
    """校验 Vue 2 项目的 AI 插件声明 Vue 2 专属前端依赖。"""
    plugin = PluginScanner(BACKEND_ROOT / 'plugins').load_manifest(BACKEND_ROOT / 'plugins' / 'ai' / 'plugin.yaml')

    dependencies = plugin.manifest.dependencies.resolve_frontend('vue2')
    assert set(dependencies.npm) == set(EXPECTED_AI_VUE2_NPM_DEPENDENCIES)
    assert dependencies.npm_dev == []


def test_ai_plugin_vue3_frontend_dependencies() -> None:
    """校验 Vue 3 项目的 AI 插件声明 Vue 3 专属前端依赖。"""
    plugin = PluginScanner(BACKEND_ROOT / 'plugins').load_manifest(BACKEND_ROOT / 'plugins' / 'ai' / 'plugin.yaml')

    dependencies = plugin.manifest.dependencies.resolve_frontend('vue3')
    assert set(dependencies.npm) == set(EXPECTED_AI_VUE3_NPM_DEPENDENCIES)
    assert dependencies.npm_dev == EXPECTED_AI_VUE3_NPM_DEV_DEPENDENCIES


@pytest.mark.parametrize('frontend_framework', ['vue2', 'vue3', 'react'])
def test_ai_plugin_runtime_paths_exist(frontend_framework: str) -> None:
    """校验 AI 插件后端和前端运行路径存在。"""
    plugin = PluginScanner(BACKEND_ROOT / 'plugins').load_manifest(BACKEND_ROOT / 'plugins' / 'ai' / 'plugin.yaml')
    registry = PluginRegistry.build(
        [plugin],
        [
            PluginModel(
                plugin_id='ai',
                plugin_name='AI 管理',
                version='0.2.3',
                installed_version='0.2.3',
                enabled='0',
                status='installed',
            )
        ],
    )

    assert registry.get_enabled_controller_dirs() == [BACKEND_ROOT / 'plugins' / 'ai' / 'controller']
    assert registry.get_enabled_entity_do_dirs() == [BACKEND_ROOT / 'plugins' / 'ai' / 'entity' / 'do']
    assert (BACKEND_ROOT / 'plugins' / 'ai' / 'controller').is_dir()
    assert (BACKEND_ROOT / 'plugins' / 'ai' / 'entity' / 'do').is_dir()
    frontend_root = PROJECT_ROOT / 'ruoyi-fastapi-frontend' / frontend_framework / 'web'
    suffix = '.jsx' if frontend_framework == 'react' else '.vue'
    assert (frontend_root / 'plugins' / 'ai' / 'views' / 'model' / f'index{suffix}').is_file()
    assert (frontend_root / 'plugins' / 'ai' / 'views' / 'chat' / f'index{suffix}').is_file()
    assert (frontend_root / 'plugins' / 'ai' / 'views' / 'agent-chat' / f'index{suffix}').is_file()
    assert not (frontend_root / 'src' / 'api' / 'ai').exists()
    assert not (frontend_root / 'src' / 'views' / 'ai').exists()


@pytest.mark.parametrize('frontend_framework', ['vue2', 'vue3', 'react'])
def test_ai_plugin_structure_check_passes(frontend_framework: str) -> None:
    """校验 AI 插件目录满足插件结构检查。"""
    plugin = PluginScanner(BACKEND_ROOT / 'plugins').load_manifest(BACKEND_ROOT / 'plugins' / 'ai' / 'plugin.yaml')
    frontend_root = PROJECT_ROOT / 'ruoyi-fastapi-frontend' / frontend_framework / 'web'
    result = PluginStructureChecker(BACKEND_ROOT, frontend_root / 'plugins').check(plugin)

    assert result.ok is True
    assert result.failed_items == []


def test_ai_plugin_agno_chat_is_archived() -> None:
    """校验 Agno 旧对话已归档且不再参与插件路由扫描。"""
    plugin_root = BACKEND_ROOT / 'plugins' / 'ai'

    assert not (plugin_root / 'controller' / 'ai_chat_controller.py').exists()
    assert not (plugin_root / 'service' / 'ai_chat_service.py').exists()
    assert (plugin_root / 'legacy' / 'agno' / 'controller' / 'ai_chat_controller.py').is_file()
    assert (plugin_root / 'legacy' / 'agno' / 'service' / 'ai_chat_service.py').is_file()
    assert 'agno' not in (plugin_root / 'plugin.yaml').read_text(encoding='utf-8').lower()


def test_ai_plugin_sql_assets_own_ai_schema_and_seed_data() -> None:
    """校验 AI 插件通过 SQL migration 和 seed 管理自身数据。"""
    plugin_root = BACKEND_ROOT / 'plugins' / 'ai'
    mysql_migration = (plugin_root / 'migrations' / 'mysql' / '001_init.sql').read_text(encoding='utf-8')
    postgres_migration = (plugin_root / 'migrations' / 'postgresql' / '001_init.sql').read_text(encoding='utf-8')
    mysql_agent_migration = (plugin_root / 'migrations' / 'mysql' / '002_agent_platform.sql').read_text(
        encoding='utf-8'
    )
    postgres_agent_migration = (plugin_root / 'migrations' / 'postgresql' / '002_agent_platform.sql').read_text(
        encoding='utf-8'
    )
    mysql_route_migration = (plugin_root / 'migrations' / 'mysql' / '003_knowledge_route_name.sql').read_text(
        encoding='utf-8'
    )
    postgres_route_migration = (plugin_root / 'migrations' / 'postgresql' / '003_knowledge_route_name.sql').read_text(
        encoding='utf-8'
    )
    mysql_kb_meta_migration = (plugin_root / 'migrations' / 'mysql' / '004_knowledge_dataset_meta.sql').read_text(
        encoding='utf-8'
    )
    postgres_kb_meta_migration = (
        plugin_root / 'migrations' / 'postgresql' / '004_knowledge_dataset_meta.sql'
    ).read_text(encoding='utf-8')
    mysql_seed = (plugin_root / 'seeds' / 'mysql' / 'ai_provider_type.sql').read_text(encoding='utf-8')
    postgres_seed = (plugin_root / 'seeds' / 'postgresql' / 'ai_provider_type.sql').read_text(encoding='utf-8')

    for sql_content in (mysql_migration, postgres_migration):
        assert '-- AI模型表' in sql_content
        assert '-- AI对话配置表' in sql_content
        assert 'create table ai_models' in sql_content
        assert 'create table ai_chat_config' in sql_content
    for sql_content in (mysql_agent_migration, postgres_agent_migration):
        assert 'create table if not exists ai_agent_model_binding' in sql_content
        assert 'create table if not exists ai_agent_profile' in sql_content
        assert 'drop table' not in sql_content
    for sql_content in (mysql_kb_meta_migration, postgres_kb_meta_migration):
        assert 'create table if not exists ai_knowledge_dataset_meta' in sql_content
        assert 'drop table' not in sql_content
    assert 'unique key uk_ai_kb_dataset_meta_dataset' in mysql_kb_meta_migration
    assert 'create unique index if not exists uk_ai_kb_dataset_meta_dataset' in postgres_kb_meta_migration
    assert 'unique key uk_ai_agent_model_model' in mysql_agent_migration
    assert 'unique key uk_ai_agent_profile_user_key' in mysql_agent_migration
    assert 'create unique index if not exists uk_ai_agent_model_model' in postgres_agent_migration
    assert 'create unique index if not exists uk_ai_agent_profile_user_key' in postgres_agent_migration
    for sql_content in (mysql_route_migration, postgres_route_migration):
        assert "set route_name = 'KnowledgeBase'" in sql_content
        assert "component = 'plugin/ai/knowledge/index'" in sql_content
        assert 'delete from' not in sql_content.lower()
    for sql_content in (mysql_seed, postgres_seed):
        assert '-- 初始化-字典类型表数据' in sql_content
        assert '-- 初始化-字典数据表数据' in sql_content
        assert 'ai_provider_type' in sql_content
        assert 'OpenAI' in sql_content
    assert 'sysdate()' in mysql_seed
    assert 'current_timestamp' not in mysql_seed
    assert 'current_timestamp' in postgres_seed
    assert 'sysdate()' not in postgres_seed
    assert 'auto_increment' in mysql_migration
    assert 'engine=innodb' in mysql_migration
    assert 'bigserial' not in mysql_migration
    assert 'comment on column' not in mysql_migration
    assert 'bigserial' in postgres_migration
    assert 'comment on column' in postgres_migration
    assert 'auto_increment' not in postgres_migration
    assert 'engine=innodb' not in postgres_migration
