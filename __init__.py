"""
AstrBot agent-wechat 个人微信插件

通过agent-wechat接入个人微信，让AstrBot成为你的微信AI助手

使用方式：
1. 确保已安装并运行 agent-wechat 容器 (wx up)
2. 将插件放入 AstrBot 的 data/plugins 目录
3. 在 WebUI 中配置 server_url 和 token
4. 重启 AstrBot

配置项：
- server_url: agent-wechat 服务地址 (默认 http://localhost:6174)
- token: 认证令牌 (从 ~/.config/agent-wechat/token 获取)
- dm_policy: 私聊策略 (open/allowlist/disabled)
- group_policy: 群聊策略 (open/disabled)
"""

from .agent_wechat_adapter import AgentWeChatAdapter
from .agent_wechat_client import AgentWeChatClient
from .agent_wechat_event import AgentWeChatEvent

__all__ = [
    "AgentWeChatAdapter",
    "AgentWeChatClient", 
    "AgentWeChatEvent",
]

# 注册适配器（在模块导入时自动完成）
def register():
    """显式注册（备用）"""
    pass
