"""
AstrBot agent-wechat 平台事件
"""
from typing import TYPE_CHECKING
from astrbot.api.event import MessageChain
from astrbot.api.platform import AstrBotMessage, PlatformMetadata
from astrbot.core.platform.astr_message_event import MessageSesion

if TYPE_CHECKING:
    from agent_wechat_client import AgentWeChatClient


class AgentWeChatEvent(MessageSesion):
    """agent-wechat 消息事件"""
    
    def __init__(
        self,
        message_str: str,
        message_obj: AstrBotMessage,
        platform_meta: PlatformMetadata,
        session_id: str,
        client: "AgentWeChatClient",
        chat_id: str,
    ):
        super().__init__(message_str, message_obj, platform_meta, session_id)
        self.client = client
        self.chat_id = chat_id
    
    async def send(self, message: MessageChain):
        """发送回复消息"""
        from astrbot.api.message_components import Plain, Image
        
        text_parts = []
        image_paths = []
        
        # 解析消息链
        for component in message.chain:
            if isinstance(component, Plain):
                text_parts.append(component.text)
            elif isinstance(component, Image):
                # 图片需要特殊处理
                img_path = component.file
                if img_path:
                    if img_path.startswith("file:///"):
                        img_path = img_path[8:]
                    image_paths.append(img_path)
        
        text = "\n".join(text_parts)
        
        # 发送文本
        if text:
            result = await self.client.send_message(chat_id=self.chat_id, text=text)
            if not result.get("success"):
                raise Exception(result.get("error", "发送失败"))
        
        # 发送图片
        for img_path in image_paths:
            import base64
            import os
            
            with open(img_path, "rb") as f:
                img_data = base64.b64encode(f.read()).decode()
            
            # 获取 mime type
            ext = os.path.splitext(img_path)[1].lower().replace(".", "")
            mime_map = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", 
                       "gif": "image/gif", "webp": "image/webp"}
            mime = mime_map.get(ext, "image/png")
            
            result = await self.client.send_message(
                chat_id=self.chat_id,
                image={"data": img_data, "mimeType": mime}
            )
            if not result.get("success"):
                raise Exception(result.get("error", "发送图片失败"))
        
        # 调用父类方法
        await super().send(message)
