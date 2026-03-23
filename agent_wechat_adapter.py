"""
AstrBot agent-wechat 平台适配器
参考: https://docs.astrbot.app/dev/plugin-platform-adapter.html
参考: https://github.com/thisnick/agent-wechat/blob/main/packages/openclaw-extension/src/monitor.ts
"""
import asyncio
import logging
from typing import Optional

from astrbot.api.platform import (
    Platform,
    AstrBotMessage,
    MessageMember,
    PlatformMetadata,
    MessageType,
    register_platform_adapter,
)
from astrbot.api.event import MessageChain
from astrbot.api.message_components import Plain, Image, At
from astrbot.core.platform.astr_message_event import MessageSesion
from astrbot.core.utils.io import download_image_by_url

from agent_wechat_client import AgentWeChatClient

logger = logging.getLogger("agent-wechat")


# 注册适配器
@register_platform_adapter(
    "agent_wechat", 
    "agent-wechat 个人微信适配器", 
    default_config_tmpl={
        "server_url": "http://localhost:6174",
        "token": "",
        "dm_policy": "open",  # open, allowlist, disabled
        "allow_from": [],      # wxid 白名单
        "group_policy": "open",  # open, disabled
        "poll_interval_ms": 1000,
        "auth_poll_interval_ms": 30000,
    }
)
class AgentWeChatAdapter(Platform):
    """AstrBot agent-wechat 平台适配器"""
    
    def __init__(self, platform_config: dict, platform_settings: dict, event_queue: asyncio.Queue) -> None:
        super().__init__(event_queue)
        self.config = platform_config
        self.settings = platform_settings
        
        # 创建客户端
        server_url = self.config.get("server_url", "http://localhost:6174")
        token = self.config.get("token", "")
        self.client = AgentWeChatClient(server_url, token)
        
        # 配置
        self.poll_interval_ms = self.config.get("poll_interval_ms", 1000)
        self.auth_poll_interval_ms = self.config.get("auth_poll_interval_ms", 30000)
        self.dm_policy = self.config.get("dm_policy", "open")
        self.allow_from = self.config.get("allow_from", [])
        self.group_policy = self.config.get("group_policy", "open")
        
        # 状态
        self._running = False
        self._last_seen_msg = {}  # chat_id -> last_msg_local_id
        self._last_auth_check = 0
        
        logger.info(f"[agent-wechat] 初始化完成，server_url={server_url}")
    
    def meta(self) -> PlatformMetadata:
        return PlatformMetadata("agent_wechat", "agent-wechat 个人微信适配器")
    
    async def run(self):
        """主轮询循环"""
        self._running = True
        logger.info("[agent-wechat] 启动消息轮询...")
        
        while self._running:
            try:
                await self._poll_loop()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"[agent-wechat] 轮询错误: {e}")
                await asyncio.sleep(5)
        
        logger.info("[agent-wechat] 消息轮询已停止")
    
    async def _poll_loop(self):
        """单次轮询"""
        # 检查认证状态
        await self._check_auth()
        
        # 获取未读聊天
        try:
            chats = await self.client.list_chats(limit=50)
        except Exception as e:
            logger.error(f"[agent-wechat] 获取聊天列表失败: {e}")
            await asyncio.sleep(self.poll_interval_ms / 1000)
            return
        
        # 筛选未读聊天（排除公众号）
        unread_chats = [
            c for c in chats 
            if c.get("unreadCount", 0) > 0 and not c.get("username", "").startswith("gh_")
        ]
        
        if unread_chats:
            logger.info(f"[agent-wechat] 发现 {len(unread_chats)} 个未读聊天")
        
        for chat in unread_chats:
            await self._process_unread_chat(chat)
        
        # 检查已跟踪聊天的新消息（catch-up）
        for chat in chats:
            chat_id = chat.get("username") or chat.get("id")
            if not chat_id or chat_id.startswith("gh_"):
                continue
            
            prev_seen = self._last_seen_msg.get(chat_id)
            if prev_seen is None:
                continue
            if chat in unread_chats:
                continue
            
            last_msg_id = chat.get("lastMsgLocalId")
            if last_msg_id and last_msg_id > prev_seen:
                logger.info(f"[agent-wechat] Catch-up: {chat_id} 新消息")
                await self._process_unread_chat(chat, skip_open=True)
        
        await asyncio.sleep(self.poll_interval_ms / 1000)
    
    async def _check_auth(self):
        """检查微信登录状态"""
        import time
        now = int(time.time() * 1000)
        
        if now - self._last_auth_check < self.auth_poll_interval_ms:
            return
        
        self._last_auth_check = now
        
        try:
            auth = await self.client.auth_status()
            status = auth.get("status")
            
            if status == "logged_in":
                logger.debug("[agent-wechat] 微信已登录")
            else:
                logger.warning(f"[agent-wechat] 微信未登录，状态: {status}")
                
        except Exception as e:
            logger.error(f"[agent-wechat] 认证检查失败: {e}")
    
    async def _process_unread_chat(self, chat: dict, skip_open: bool = False):
        """处理单个未读聊天"""
        chat_id = chat.get("username") or chat.get("id")
        if not chat_id:
            return
        
        is_group = "@chatroom" in chat_id
        chat_name = chat.get("name", "")
        
        # 权限检查
        if not skip_open:
            try:
                await self.client.open_chat(chat_id, clear_unreads=True)
                logger.debug(f"[agent-wechat] 打开聊天: {chat_id}")
            except Exception as e:
                logger.error(f"[agent-wechat] 打开聊天失败 {chat_id}: {e}")
                return
        
        # 获取消息
        unread_count = chat.get("unreadCount", 0)
        fetch_limit = max(unread_count, 20)
        
        try:
            messages = await self.client.list_messages(chat_id, limit=fetch_limit)
        except Exception as e:
            logger.error(f"[agent-wechat] 获取消息失败 {chat_id}: {e}")
            return
        
        if not messages:
            return
        
        # 筛选新消息
        first_poll = chat_id not in self._last_seen_msg
        prev_last_seen = self._last_seen_msg.get(chat_id, 0)
        
        if first_poll:
            # 首次轮询，只处理未读消息
            messages.sort(key=lambda m: m.get("localId", 0))
            if unread_count > 0 and unread_count < len(messages):
                messages = messages[-unread_count:]
                # 设置 lastSeenId
                if messages:
                    self._last_seen_msg[chat_id] = messages[-1].get("localId", 0)
        else:
            # 增量轮询
            messages = [m for m in messages if m.get("localId", 0) > prev_last_seen]
            if not messages:
                return
            messages.sort(key=lambda m: m.get("localId", 0))
        
        if not messages:
            return
        
        logger.info(f"[agent-wechat] 处理 {len(messages)} 条消息 from {chat_id}")
        
        # 更新 lastSeenId
        self._last_seen_msg[chat_id] = messages[-1].get("localId", 0)
        
        # 转换并发送消息
        for msg in messages:
            await self._process_message(msg, chat_id, chat_name, is_group)
    
    async def _process_message(self, msg: dict, chat_id: str, chat_name: str, is_group: bool):
        """处理单条消息"""
        # 跳过自己发送的消息
        if msg.get("isSelf"):
            logger.debug(f"[agent-wechat] 跳过自己发送的消息")
            return
        
        sender_id = msg.get("sender", "")
        sender_name = msg.get("senderName", sender_id)
        content = msg.get("content", "")
        msg_type = msg.get("type", 1)
        local_id = msg.get("localId", 0)
        
        # 群组消息处理
        if is_group:
            # 检查是否被@
            if msg.get("isMentioned"):
                content = content  # 被@的消息，保留完整内容
            else:
                # 非@消息，可能需要过滤
                logger.debug(f"[agent-wechat] 群组消息未@，跳过: {content[:50]}")
                return
        
        # 跳过空消息
        if not content and msg_type not in [3, 34, 43, 49]:  # 非媒体消息
            return
        
        # 构建 AstrBotMessage
        abm = AstrBotMessage()
        abm.type = MessageType.GROUP_MESSAGE if is_group else MessageType.FRIEND_MESSAGE
        abm.group_id = chat_id if is_group else None
        abm.message_str = content
        abm.sender = MessageMember(
            user_id=sender_id,
            nickname=sender_name
        )
        
        # 构建消息链
        message_chain = []
        if content:
            message_chain.append(Plain(text=content))
        
        # 处理媒体消息
        if msg_type in [3, 34, 43, 49]:  # image, voice, video, appmsg
            media_result = await self._download_media(chat_id, local_id, msg_type)
            if media_result:
                if media_result.get("format") in ["jpg", "jpeg", "png", "gif", "webp"]:
                    message_chain.append(Image(file=media_result.get("local_path", "")))
        
        abm.message = message_chain
        abm.raw_message = msg
        abm.self_id = "wechat_bot"
        abm.session_id = chat_id  # 使用聊天ID作为session
        abm.message_id = f"wechat:{chat_id}:{local_id}"
        
        # 提交事件
        from agent_wechat_event import AgentWeChatEvent
        event = AgentWeChatEvent(
            message_str=content,
            message_obj=abm,
            platform_meta=self.meta(),
            session_id=chat_id,
            client=self.client,
            chat_id=chat_id,
        )
        
        self.commit_event(event)
    
    async def _download_media(self, chat_id: str, local_id: int, msg_type: int) -> Optional[dict]:
        """下载媒体消息"""
        try:
            result = await self.client.get_media(chat_id, local_id)
            if not result.get("data"):
                return None
            
            # 保存到临时文件
            import base64
            import tempfile
            import os
            
            data = result.get("data", "")
            fmt = result.get("format", "png")
            filename = result.get("filename", f"media_{local_id}.{fmt}")
            
            # 解码并保存
            file_data = base64.b64decode(data)
            temp_dir = tempfile.gettempdir()
            file_path = os.path.join(temp_dir, f"wechat_{local_id}_{filename}")
            
            with open(file_path, "wb") as f:
                f.write(file_data)
            
            logger.debug(f"[agent-wechat] 媒体保存到: {file_path}")
            
            return {
                "format": fmt,
                "filename": filename,
                "local_path": file_path
            }
        except Exception as e:
            logger.error(f"[agent-wechat] 媒体下载失败: {e}")
            return None
    
    async def send_by_session(self, session: MessageSesion, message_chain: MessageChain):
        """通过 session 发送消息"""
        await super().send_by_session(session, message_chain)
    
    async def handle_msg(self, message: AstrBotMessage):
        """处理消息 - 由 commit_event 调用"""
        pass  # 事件已在 convert_message 中提交
    
    def stop(self):
        """停止轮询"""
        self._running = False
