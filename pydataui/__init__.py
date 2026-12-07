from __future__ import annotations
import importlib
import sys
from typing import TYPE_CHECKING, Any, Dict, Tuple

__version__ = '2.26.1'

# Mapping of exported symbol names to (submodule_relative_path, attribute_name).
# If attribute_name is None, the submodule itself is returned.
_LAZY_IMPORTS: Dict[str, Tuple[str, str | None]] = {
    # Core Application & State
    'App': ('.app', 'App'),
    'State': ('.state', 'State'),
    'StateVar': ('.state', 'StateVar'),
    'StateVarRef': ('.state', 'StateVarRef'),
    'EventHandler': ('.state', 'EventHandler'),
    'AppConfig': ('.config', 'AppConfig'),
    'state': ('.state', 'state'),
    'reactive_state': ('.state', 'reactive_state'),
    'ProceduralState': ('.state', 'ProceduralState'),
    'ChannelHub': ('.channels', 'ChannelHub'),

    # Layout Primitives
    'Flex': ('.components.layout', 'Flex'),
    'Row': ('.components.layout', 'Row'),
    'Col': ('.components.layout', 'Col'),
    'Grid': ('.components.layout', 'Grid'),
    'Spacer': ('.components.layout', 'Spacer'),
    'Container': ('.components.layout', 'Container'),
    'Box': ('.components.layout', 'Box'),
    'BentoGrid': ('.components.layout', 'BentoGrid'),
    'BentoCard': ('.components.layout', 'BentoCard'),
    'Stack': ('.components.layout', 'Stack'),
    'Center': ('.components.layout', 'Center'),
    'HStack': ('.components.layout', 'HStack'),
    'VStack': ('.components.layout', 'VStack'),
    'Card': ('.components.layout', 'Card'),
    'Divider': ('.components.layout', 'Divider'),

    # Charts & Data Science Re-Exports
    'BarChart': ('.components.charts', 'BarChart'),
    'LineChart': ('.components.charts', 'LineChart'),
    'PieChart': ('.components.charts', 'PieChart'),
    'DoughnutChart': ('.components.charts', 'DoughnutChart'),
    'Sparkline': ('.components.charts', 'Sparkline'),
    'JSONViewer': ('.components.data_science', 'JSONViewer'),
    'PlotlyChart': ('.components.data_science', 'PlotlyChart'),
    'DataFrameTable': ('.components.data_science', 'DataFrameTable'),
    'ModelMetrics': ('.components.data_science', 'ModelMetrics'),
    'ConfusionMatrix': ('.components.data_science', 'ConfusionMatrix'),
    'FeatureImportance': ('.components.data_science', 'FeatureImportance'),
    'PipelineStatus': ('.components.data_science', 'PipelineStatus'),
    'DataTimeline': ('.components.data_science', 'DataTimeline'),
    'SchemaViewer': ('.components.data_science', 'SchemaViewer'),
    'SQLEditor': ('.components.data_science', 'SQLEditor'),
    'FileDownload': ('.components.data_science', 'FileDownload'),

    # Shadcn Components Re-Exports
    'ShadButton': ('.components.shadcn', 'ShadButton'),
    'ShadCard': ('.components.shadcn', 'ShadCard'),
    'ShadBadge': ('.components.shadcn', 'ShadBadge'),
    'ShadAlert': ('.components.shadcn', 'ShadAlert'),
    'ShadSeparator': ('.components.shadcn', 'ShadSeparator'),
    'ShadProgress': ('.components.shadcn', 'ShadProgress'),
    'ShadSkeleton': ('.components.shadcn', 'ShadSkeleton'),
    'ShadSwitch': ('.components.shadcn', 'ShadSwitch'),
    'ShadTable': ('.components.shadcn', 'ShadTable'),
    'ShadSelect': ('.components.shadcn', 'ShadSelect'),
    'ShadTextarea': ('.components.shadcn', 'ShadTextarea'),
    'ShadLabel': ('.components.shadcn', 'ShadLabel'),
    'ShadDialog': ('.components.shadcn', 'ShadDialog'),
    'ShadScrollArea': ('.components.shadcn', 'ShadScrollArea'),
    'ShadTabs': ('.components.shadcn', 'ShadTabs'),
    'ShadToast': ('.components.shadcn', 'ShadToast'),
    'ShadAvatar': ('.components.shadcn', 'ShadAvatar'),
    'ShadHoverCard': ('.components.shadcn', 'ShadHoverCard'),
    'ShadAccordion': ('.components.shadcn', 'ShadAccordion'),
    'ShadSheet': ('.components.shadcn', 'ShadSheet'),

    # Data Display & Universal Sniffing
    'DataTable': ('.components.data_display', 'DataTable'),
    'Table': ('.components.data_display', 'Table'),
    'sniff_tabular_data': ('.components.data_display', 'sniff_tabular_data'),
    'Badge': ('.components.data_display', 'Badge'),
    'Tag': ('.components.data_display', 'Tag'),
    'Stat': ('.components.data_display', 'Stat'),
    'KeyValue': ('.components.data_display', 'KeyValue'),
    'Avatar': ('.components.data_display', 'Avatar'),
    'Tooltip': ('.components.data_display', 'Tooltip'),
    'List': ('.components.data_display', 'List'),
    'ListItem': ('.components.data_display', 'ListItem'),
    'SortableList': ('.components.data_display', 'SortableList'),
    'DescriptionList': ('.components.data_display', 'DescriptionList'),
    'MetricCard': ('.components.data_science', 'MetricCard'),

    # Forms & Input
    'Button': ('.components.forms', 'Button'),
    'Input': ('.components.forms', 'Input'),
    'TextArea': ('.components.forms', 'TextArea'),
    'Select': ('.components.forms', 'Select'),
    'Checkbox': ('.components.forms', 'Checkbox'),
    'Combobox': ('.components.forms', 'Combobox'),
    'Radio': ('.components.forms', 'Radio'),
    'RadioGroup': ('.components.forms', 'RadioGroup'),
    'Switch': ('.components.forms', 'Switch'),
    'Slider': ('.components.forms', 'Slider'),
    'Form': ('.components.forms', 'Form'),
    'FileUpload': ('.components.forms', 'FileUpload'),
    'DatePicker': ('.components.forms', 'DatePicker'),
    'ShadForm': ('.shadcn', 'ShadForm'),

    # Typography
    'Heading': ('.components.typography', 'Heading'),
    'Text': ('.components.typography', 'Text'),
    'Paragraph': ('.components.typography', 'Paragraph'),
    'Link': ('.components.typography', 'Link'),
    'Code': ('.components.typography', 'Code'),
    'Blockquote': ('.components.typography', 'Blockquote'),
    'Label': ('.components.typography', 'Label'),

    # Feedback & Status
    'Alert': ('.components.feedback', 'Alert'),
    'Progress': ('.components.feedback', 'Progress'),
    'Spinner': ('.components.feedback', 'Spinner'),
    'Loader': ('.components.feedback', 'Loader'),
    'Skeleton': ('.components.feedback', 'Skeleton'),
    'Toast': ('.components.feedback', 'Toast'),
    'Empty': ('.components.feedback', 'Empty'),

    # Navigation Primitives
    'Accordion': ('.components.navigation', 'Accordion'),
    'AccordionItem': ('.components.navigation', 'AccordionItem'),
    'Navbar': ('.components.navigation', 'Navbar'),
    'NavLink': ('.components.navigation', 'NavLink'),
    'Breadcrumb': ('.components.navigation', 'Breadcrumb'),
    'Tabs': ('.components.navigation', 'Tabs'),
    'Tab': ('.components.navigation', 'Tab'),
    'ThemePicker': ('.components.navigation', 'ThemePicker'),
    'Pagination': ('.components.navigation', 'Pagination'),
    'Menu': ('.components.navigation', 'Menu'),

    # Overlays & Dialogs
    'Modal': ('.components.overlay', 'Modal'),
    'Drawer': ('.components.overlay', 'Drawer'),
    'Popover': ('.components.overlay', 'Popover'),
    'Dropdown': ('.components.overlay', 'Dropdown'),

    # Media Primitives
    'Image': ('.components.media', 'Image'),
    'Video': ('.components.media', 'Video'),
    'Audio': ('.components.media', 'Audio'),
    'Icon': ('.components.media', 'Icon'),

    # Procedural Final Extensions
    'navbar': ('.dx', 'navbar'),
    'footer': ('.dx', 'footer'),
    'login_page': ('.dx', 'login_page'),
    'breadcrumb': ('.dx', 'breadcrumb'),
    'hero': ('.dx', 'hero'),
    'marquee': ('.dx', 'marquee'),
    'theme_picker': ('.dx', 'theme_picker'),
    'command_palette': ('.dx', 'command_palette'),
    'bento_grid': ('.dx', 'bento_grid'),
    'bento_card': ('.dx', 'bento_card'),
    'thinking': ('.dx', 'thinking'),
    'prompt_chips': ('.dx', 'prompt_chips'),
    'empty_state': ('.dx', 'empty_state'),
    'ThinkingBlock': ('.components.advanced', 'ThinkingBlock'),
    'PromptChips': ('.components.advanced', 'PromptChips'),
    'fragment': ('.dx', 'fragment'),
    'suspense': ('.dx', 'suspense'),
    'live_channel': ('.dx', 'live_channel'),
    'channel': ('.dx', 'channel'),
    'broadcast': ('.dx', 'broadcast'),
    'wizard': ('.dx', 'wizard'),
    'model_viewer': ('.dx', 'model_viewer'),
    'client_toggle': ('.dx', 'client_toggle'),
    'client_state': ('.dx', 'client_state'),
    'ClientState': ('.client_runtime', 'ClientState'),
    'client_computed': ('.client_runtime', 'client_computed'),
    'client_list': ('.dx', 'client_list'),
    'client_when': ('.client_runtime', 'client_when'),
    'combobox': ('.dx', 'combobox'),
    'accordion': ('.dx', 'accordion'),
    'sortable_list': ('.dx', 'sortable_list'),
    'client_ref': ('.dx', 'client_ref'),
    'ClientRef': ('.dx', 'ClientRef'),
    'client_dataset': ('.dx', 'client_dataset'),
    'client_each': ('.dx', 'client_each'),
    'repeater': ('.dx', 'repeater'),
    'infinite_scroll': ('.dx', 'infinite_scroll'),
    'get_value': ('.dx', 'get_value'),
    'value': ('.dx', 'value'),
    'loader': ('.dx', 'loader'),
    'skeleton': ('.dx', 'skeleton'),
    'image': ('.dx', 'image'),
    'video': ('.dx', 'video'),
    'audio': ('.dx', 'audio'),
    'popover': ('.dx', 'popover'),
    'tooltip': ('.dx', 'tooltip'),
    'write_stream': ('.dx', 'write_stream'),
    'date_range_picker': ('.dx', 'date_range_picker'),
    'data_editor': ('.dx', 'data_editor'),
    # v2.0.0
    'background': ('.dx', 'background'),
    'task_progress': ('.dx', 'task_progress'),
    'task_status': ('.dx', 'task_status'),
    'get_task': ('.dx', 'get_task'),
    'cancel_task': ('.dx', 'cancel_task'),
    'virtual_table': ('.dx', 'virtual_table'),
    'query_state': ('.dx', 'query_state'),
    'protect': ('.dx', 'protect'),
    'static_page': ('.dx', 'static_page'),
    'VirtualTable': ('.components.data_science', 'VirtualTable'),
    # TUI
    'tui': ('.tui', 'run_tui'),
    'run_tui': ('.tui', 'run_tui'),

    
    # Auth
    'AuthManager': ('.auth', 'AuthManager'),
    'User': ('.auth', 'User'),
    'Role': ('.auth', 'Role'),
    'APIKey': ('.auth', 'APIKey'),
    'require_auth': ('.auth', 'require_auth'),
    'require_role': ('.auth', 'require_role'),
    'require_api_key': ('.auth', 'require_api_key'),
    'LoginState': ('.auth', 'LoginState'),
    'current_user': ('.auth', 'current_user'),
    
    # Tunnel & Storage
    'TunnelManager': ('.tunnel', 'TunnelManager'),
    'generate_nginx_config': ('.tunnel', 'generate_nginx_config'),
    'BaseSessionStore': ('.storage', 'BaseSessionStore'),
    'BaseAuthStore': ('.storage', 'BaseAuthStore'),
    'MemorySessionStore': ('.storage', 'MemorySessionStore'),
    'MemoryAuthStore': ('.storage', 'MemoryAuthStore'),
    'SQLiteSessionStore': ('.storage', 'SQLiteSessionStore'),
    'SQLiteAuthStore': ('.storage', 'SQLiteAuthStore'),
    'PostgresSessionStore': ('.storage', 'PostgresSessionStore'),
    'PostgresAuthStore': ('.storage', 'PostgresAuthStore'),
    'Database': ('.storage', 'Database'),
    'parse_storage_backend': ('.storage', 'parse_storage_backend'),
    'parse_storage_path': ('.storage', 'parse_storage_path'),
    'create_session_store': ('.storage', 'create_session_store'),
    'create_auth_store': ('.storage', 'create_auth_store'),
    
    # Components & Mount
    'Component': ('.components.base', 'Component'),
    'RawHtml': ('.components.base', 'RawHtml'),
    'Html': ('.components.base', 'Html'),
    'Markdown': ('.components.advanced', 'Markdown'),
    'CodeEditor': ('.components.advanced', 'CodeEditor'),
    'Chat': ('.components.advanced', 'Chat'),
    'mount': ('.mount', 'mount'),
    'mount_static': ('.dx', 'mount_static'),
    'CURATED_THEMES': ('.styling.theme', 'CURATED_THEMES'),
    'list_themes': ('.styling.theme', 'list_themes'),
    
    # HTTP Responses
    'Response': ('.responses', 'Response'),
    'HTMLResponse': ('.responses', 'HTMLResponse'),
    'JSONResponse': ('.responses', 'JSONResponse'),
    'PlainTextResponse': ('.responses', 'PlainTextResponse'),
    'RedirectResponse': ('.responses', 'RedirectResponse'),
    'StreamingResponse': ('.responses', 'StreamingResponse'),
    
    # DX Declarative & Procedural Helpers (Streamlit-Grade Developer Experience)
    'dx': ('.dx', None),
    'title': ('.dx', 'title'),
    'header': ('.dx', 'header'),
    'subheader': ('.dx', 'subheader'),
    'caption': ('.dx', 'caption'),
    'text': ('.dx', 'text'),
    'markdown': ('.dx', 'markdown'),
    'code': ('.dx', 'code'),
    'write': ('.dx', 'write'),
    'sidebar': ('.dx', 'sidebar'),
    'columns': ('.dx', 'columns'),
    'expander': ('.dx', 'expander'),
    'tabs': ('.dx', 'tabs'),
    'container': ('.dx', 'container'),
    'scrollable': ('.dx', 'scrollable'),
    'scroll_container': ('.dx', 'scroll_container'),
    'metric': ('.dx', 'metric'),
    'session_state': ('.dx', 'session_state'),
    'dataframe': ('.dx', 'dataframe'),
    'table': ('.dx', 'table'),
    'read_csv': ('.dx', 'read_csv'),
    'json': ('.dx', 'json'),
    'line_chart': ('.dx', 'line_chart'),
    'bar_chart': ('.dx', 'bar_chart'),
    'area_chart': ('.dx', 'area_chart'),
    'scatter_chart': ('.dx', 'scatter_chart'),
    'plotly_chart': ('.dx', 'plotly_chart'),
    'pyplot': ('.dx', 'pyplot'),
    'button': ('.dx', 'button'),
    'link_button': ('.dx', 'link_button'),
    'download_button': ('.dx', 'download_button'),
    'input': ('.dx', 'input'),
    'text_input': ('.dx', 'text_input'),
    'password_input': ('.dx', 'password_input'),
    'textarea': ('.dx', 'textarea'),
    'text_area': ('.dx', 'text_area'),
    'number_input': ('.dx', 'number_input'),
    'slider': ('.dx', 'slider'),
    'selectbox': ('.dx', 'selectbox'),
    'multiselect': ('.dx', 'multiselect'),
    'checkbox': ('.dx', 'checkbox'),
    'radio': ('.dx', 'radio'),
    'switch': ('.dx', 'switch'),
    'toggle': ('.dx', 'toggle'),
    'file_uploader': ('.dx', 'file_uploader'),
    'chat_message': ('.dx', 'chat_message'),
    'chat_input': ('.dx', 'chat_input'),
    'chat': ('.dx', 'chat'),
    'hero': ('.dx', 'hero'),
    'marquee': ('.dx', 'marquee'),
    'theme_picker': ('.dx', 'theme_picker'),
    'command_palette': ('.dx', 'command_palette'),
    'bento_grid': ('.dx', 'bento_grid'),
    'bento_card': ('.dx', 'bento_card'),
    'thinking': ('.dx', 'thinking'),
    'prompt_chips': ('.dx', 'prompt_chips'),
    'empty_state': ('.dx', 'empty_state'),
    'ThinkingBlock': ('.components.advanced', 'ThinkingBlock'),
    'PromptChips': ('.components.advanced', 'PromptChips'),
    'card': ('.dx', 'card'),
    'row': ('.dx', 'row'),
    'column': ('.dx', 'column'),
    'col': ('.dx', 'col'),
    'box': ('.dx', 'box'),
    'flex': ('.dx', 'flex'),
    'grid': ('.dx', 'grid'),
    'spacer': ('.dx', 'spacer'),
    'pinned': ('.dx', 'pinned'),
    'overlay': ('.dx', 'overlay'),
    'badge': ('.dx', 'badge'),
    'sparkline': ('.dx', 'sparkline'),
    'stat_card': ('.dx', 'stat_card'),
    'date_input': ('.dx', 'date_input'),
    'time_input': ('.dx', 'time_input'),
    'search_input': ('.dx', 'search_input'),
    'pricing_card': ('.dx', 'pricing_card'),
    'divider': ('.dx', 'divider'),
    'code_editor': ('.dx', 'code_editor'),
    'success': ('.dx', 'success'),
    'info': ('.dx', 'info'),
    'warning': ('.dx', 'warning'),
    'error': ('.dx', 'error'),
    'toast': ('.dx', 'toast'),
    'spinner': ('.dx', 'spinner'),
    'loader': ('.dx', 'loader'),
    'skeleton': ('.dx', 'skeleton'),
    'fragment': ('.dx', 'fragment'),
    'suspense': ('.dx', 'suspense'),
    'live_channel': ('.dx', 'live_channel'),
    'channel': ('.dx', 'channel'),
    'broadcast': ('.dx', 'broadcast'),
    'wizard': ('.dx', 'wizard'),
    'model_viewer': ('.dx', 'model_viewer'),
    'client_toggle': ('.dx', 'client_toggle'),
    'client_state': ('.dx', 'client_state'),
    'ClientState': ('.client_runtime', 'ClientState'),
    'client_computed': ('.client_runtime', 'client_computed'),
    'client_list': ('.dx', 'client_list'),
    'client_when': ('.client_runtime', 'client_when'),
    'combobox': ('.dx', 'combobox'),
    'accordion': ('.dx', 'accordion'),
    'sortable_list': ('.dx', 'sortable_list'),
    'client_ref': ('.dx', 'client_ref'),
    'ClientRef': ('.dx', 'ClientRef'),
    'client_dataset': ('.dx', 'client_dataset'),
    'client_each': ('.dx', 'client_each'),
    'repeater': ('.dx', 'repeater'),
    'infinite_scroll': ('.dx', 'infinite_scroll'),
    'get_value': ('.dx', 'get_value'),
    'value': ('.dx', 'value'),
    'progress': ('.dx', 'progress'),
    'set_page_config': ('.dx', 'set_page_config'),
    'theme_toggle': ('.dx', 'theme_toggle'),
    'page': ('.dx', 'page'),
    'page_link': ('.dx', 'page_link'),
    'outlet': ('.dx', 'outlet'),
    'outlet_link': ('.dx', 'outlet_link'),
    'revalidate_path': ('.dx', 'revalidate_path'),
    'revalidate_tag': ('.dx', 'revalidate_tag'),
    'enable_draft_mode': ('.dx', 'enable_draft_mode'),
    'disable_draft_mode': ('.dx', 'disable_draft_mode'),
    'is_draft_mode': ('.dx', 'is_draft_mode'),
    'not_found': ('.dx', 'not_found'),
    'error_page': ('.dx', 'error_page'),
    'get_locale': ('.dx', 'get_locale'),
    't': ('.dx', 't'),
    'og_image_url': ('.dx', 'og_image_url'),
    'font': ('.dx', 'font'),
    'get_form_errors': ('.dx', 'get_form_errors'),
    'request_cache': ('.dx', 'request_cache'),
    'abort_not_found': ('.dx', 'abort_not_found'),
    'redirect': ('.dx', 'redirect'),
    'cookies': ('.dx', 'cookies'),
    'headers': ('.dx', 'headers'),
    'pathname': ('.dx', 'pathname'),
    'route_middleware': ('.dx', 'route_middleware'),
    'sitemap': ('.dx', 'sitemap'),
    'robots': ('.dx', 'robots'),
    'NotFoundSignal': ('.state', 'NotFoundSignal'),

    # Next-Level Platform Features (v2.2.0)
    'Model': ('.db', 'Model'),
    'TableRepository': ('.db', 'TableRepository'),
    'migrate_models': ('.db', 'migrate_models'),
    'migrate': ('.dx', 'migrate'),
    'admin': ('.dx', 'admin'),
    'StreamChat': ('.ai', 'StreamChat'),
    'stream_chat': ('.dx', 'stream_chat'),
    'ai_stream': ('.dx', 'ai_stream'),
    'ai_token': ('.ai', 'ai_token'),
    'ai_tool_call': ('.ai', 'ai_tool_call'),
    'ai_component': ('.ai', 'ai_component'),
    'ai_citation': ('.ai', 'ai_citation'),
    'OAuthProvider': ('.auth', 'OAuthProvider'),
    'GitHubOAuth': ('.auth', 'GitHubOAuth'),
    'GoogleOAuth': ('.auth', 'GoogleOAuth'),
    'OIDCProvider': ('.auth', 'OIDCProvider'),
    'enable_oauth': ('.dx', 'enable_oauth'),
    'issue_magic_link': ('.dx', 'issue_magic_link'),
    'IslandComponent': ('.islands', 'IslandComponent'),
    'CanvasBoard': ('.islands', 'CanvasBoard'),
    'island': ('.islands', 'island'),
    'canvas': ('.dx', 'canvas'),
    'offline_banner': ('.dx', 'offline_banner'),
    'register_inline_island': ('.islands', 'register_inline_island'),
    'build_islands': ('.islands', 'build_islands'),
    'CronJob': ('.cron', 'CronJob'),
    'CronScheduler': ('.cron', 'CronScheduler'),
    'cron': ('.dx', 'cron'),
    'RedisSessionStore': ('.redis_backend', 'RedisSessionStore'),
    'RedisAuthStore': ('.redis_backend', 'RedisAuthStore'),
    'RedisSharedCache': ('.redis_backend', 'RedisSharedCache'),

    'link': ('.dx', 'link'),
    'switch_page': ('.dx', 'switch_page'),
    'rerun': ('.dx', 'rerun'),
    'form': ('.dx', 'form'),
    'form_submit_button': ('.dx', 'form_submit_button'),
    'dialog': ('.dx', 'dialog'),
    'status': ('.dx', 'status'),
    'empty': ('.dx', 'empty'),
    'cache_data': ('.dx', 'cache_data'),
    'cache_resource': ('.dx', 'cache_resource'),
    'navigation': ('.dx', 'navigation'),
    'login': ('.dx', 'login'),
    'logout': ('.dx', 'logout'),
    'is_authenticated': ('.dx', 'is_authenticated'),
    'create_user': ('.dx', 'create_user'),
    'run': ('.dx', 'run'),
    'stop': ('.dx', 'stop'),
    'reset': ('.dx', 'reset'),
    'get_app': ('.dx', 'get_app'),
    'get_fastapi': ('.dx', 'get_fastapi'),
    'get_default_app': ('.dx', 'get_default_app'),
    
    # Modern Dashboards & Extensibility
    'DashboardLayout': ('.shadcn', 'DashboardLayout'),
    'Sidebar': ('.shadcn', 'Sidebar'),
    'Header': ('.shadcn', 'Header'),
    'NavGroup': ('.shadcn', 'NavGroup'),
    'NavItem': ('.shadcn', 'NavItem'),
    'create_shadcn_component': ('.shadcn', 'create_shadcn_component'),
    'from_jsx': ('.shadcn', 'from_jsx'),
    'from_html': ('.shadcn', 'from_html'),
    
    # Shell & Native
    'init_tauri': ('.shell', 'init_tauri'),
    'init_capacitor': ('.shell', 'init_capacitor'),
    'open_desktop_window': ('.shell', 'open_desktop_window'),
    'get_preview_html': ('.shell', 'get_preview_html'),
    'JNIBridge': ('.shell', 'JNIBridge'),
    'dispatch_in_process': ('.shell', 'dispatch_in_process'),
    'NativeRenderer': ('.compiler.native', 'NativeRenderer'),
    'NativeWidgetNode': ('.compiler.native', 'NativeWidgetNode'),
    'compile_native': ('.compiler.native', 'compile_native'),
    
    # Submodules
    'html': ('.html', None),
    'shadcn': ('.shadcn', None),
    'templates': ('.templates', None),
    'components': ('.components', None),
    
    # Exceptions
    'PyDataUIError': ('.exceptions', 'PyDataUIError'),
    'StateError': ('.exceptions', 'StateError'),
    'ComponentError': ('.exceptions', 'ComponentError'),
    'SessionError': ('.exceptions', 'SessionError'),
    'EventError': ('.exceptions', 'EventError'),
    'ConfigError': ('.exceptions', 'ConfigError'),
    'RenderError': ('.exceptions', 'RenderError'),
    'APIError': ('.exceptions', 'APIError'),
    'ConcurrencyError': ('.exceptions', 'ConcurrencyError'),
    'AuthenticationThrottledError': ('.exceptions', 'AuthenticationThrottledError'),
}

__all__ = sorted(list(_LAZY_IMPORTS.keys()) + ['__version__'])


def __getattr__(name: str) -> Any:
    """PEP 562 lazy module attribute loader for fast cold starts."""
    if name in _LAZY_IMPORTS:
        submod, attr_name = _LAZY_IMPORTS[name]
        mod = importlib.import_module(submod, package=__package__)
        val = getattr(mod, attr_name) if attr_name is not None else mod
        globals()[name] = val
        return val

    # Fallback: check if name is any submodule in pydataui package
    try:
        mod = importlib.import_module(f".{name}", package=__package__)
        globals()[name] = mod
        return mod
    except ModuleNotFoundError:
        pass

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    """Ensure dir(pydataui) includes all lazily loadable attributes."""
    return sorted(set(list(globals().keys()) + list(_LAZY_IMPORTS.keys())))


if TYPE_CHECKING:
    # Full static type hints for type checkers (Mypy, Pyright, VS Code) without runtime overhead
    from .app import App
    from .state import State, StateVar, StateVarRef, EventHandler
    from .config import AppConfig
    from .exceptions import (
        PyDataUIError, StateError, ComponentError, SessionError, EventError,
        ConfigError, RenderError, APIError, ConcurrencyError, AuthenticationThrottledError
    )
    from .auth import (
        AuthManager, User, Role, APIKey,
        require_auth, require_role, require_api_key,
        LoginState, current_user
    )
    from .tunnel import TunnelManager
    from .storage import (
        BaseSessionStore, BaseAuthStore,
        MemorySessionStore, MemoryAuthStore,
        SQLiteSessionStore, SQLiteAuthStore,
        PostgresSessionStore, PostgresAuthStore,
        Database, parse_storage_backend, parse_storage_path,
        create_session_store, create_auth_store
    )
    from .components.base import Component, RawHtml, Html
    from .components.advanced import Markdown, CodeEditor, Chat, ThinkingBlock, PromptChips
    from .components.layout import Row, Col, Grid, Spacer, Container, Box, BentoGrid, BentoCard, HStack, VStack, Card, Divider, Flex
    from .components.typography import Heading, Text, Paragraph, Link, Code, Blockquote, Label
    from .components.forms import Button, Input, TextArea, Select, Checkbox, Combobox, Radio, RadioGroup, Switch, Slider, Form, FileUpload
    from .components.data_display import DataTable, Table, Badge, Tag, Stat, KeyValue, Avatar, Tooltip, List, ListItem, SortableList, DescriptionList
    from .components.feedback import Alert, Progress, Spinner, Loader, Skeleton, Toast, Empty
    from .components.navigation import Accordion, AccordionItem, Navbar, NavLink, Breadcrumb, Tabs, Tab, ThemePicker, Pagination, Menu
    from .components.overlay import Modal, Drawer, Popover, Dropdown
    from .mount import mount
    from .shell import init_tauri, init_capacitor, open_desktop_window, get_preview_html
    from .responses import (
        Response, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, StreamingResponse
    )
    from .dx import (
        title, header, subheader, caption, text, markdown, code, write,
        sidebar, columns, expander, tabs, container, metric, session_state,
        dataframe, table, read_csv, json, line_chart, bar_chart, area_chart, scatter_chart,
        plotly_chart, pyplot, button, input, text_input, textarea, text_area,
        number_input, slider, selectbox, multiselect, checkbox, radio, switch,
        toggle, file_uploader, chat_message, chat_input, chat, hero, marquee, card, row,
        column, col, box, flex, grid, spacer, pinned, overlay, badge, sparkline,
        stat_card, date_input, time_input, search_input, pricing_card,
        divider, code_editor, success, info, warning, error, toast,
        spinner, loader, skeleton, progress, fragment, suspense, outlet, outlet_link,
        client_ref, ClientRef, client_state, ClientState, client_computed, client_list, client_when, client_dataset, client_each, repeater, infinite_scroll,
        combobox, accordion, sortable_list,
        revalidate_path, revalidate_tag, enable_draft_mode, disable_draft_mode, is_draft_mode,
        not_found, error_page, get_locale, t, og_image_url, font, get_form_errors,
        request_cache, abort_not_found, redirect, cookies, headers, pathname,
        route_middleware, sitemap, robots,
        migrate, admin, ai_stream, stream_chat, cron, enable_oauth, issue_magic_link,
        canvas, offline_banner,
        wizard, model_viewer, client_toggle,
        set_page_config, theme_toggle, theme_picker, command_palette, bento_grid, bento_card, thinking, prompt_chips, empty_state, page, page_link, switch_page, rerun,
        form, form_submit_button, dialog, status, empty, cache_data, cache_resource, navigation,
        login, logout, is_authenticated, create_user, run, stop,
        get_app, get_fastapi, get_default_app
    )
    from .db import Model, TableRepository, migrate_models
    from .ai import StreamChat, ai_token, ai_tool_call, ai_component, ai_citation
    from .auth import OAuthProvider, GitHubOAuth, GoogleOAuth, OIDCProvider
    from .islands import CanvasBoard, IslandComponent, island, build_islands, register_inline_island
    from .cron import CronJob, CronScheduler
    from .redis_backend import RedisSessionStore, RedisAuthStore, RedisSharedCache
    from .styling.theme import CURATED_THEMES, list_themes
    from . import html, templates, components
