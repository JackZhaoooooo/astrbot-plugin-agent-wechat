"""
agent-wechat REST API 客户端
参考: https://github.com/thisnick/agent-wechat/blob/main/packages/shared/src/client.ts
"""
import httpx
import json
from typing import Optional, Callable, Any
from dataclasses import dataclass
from enum import Enum


class AuthStatus(Enum):
    LOGGED_IN = "logged_in"
    LOGGED_OUT = "logged_out"
    APP_NOT_RUNNING = "app_not_running"
    UNKNOWN = "unknown"


@dataclass
class Chat:
    username: str
    name: str
    unreadCount: int = 0
    lastMsgLocalId: Optional[int] = None


@dataclass
class Message:
    localId: int
    content: str
    sender: str
    senderName: str
    type: int
    isSelf: bool
    timestamp: str
    isMentioned: Optional[bool] = None
    reply: Optional[dict] = None


@dataclass
class MediaResult:
    type: str
    data: Optional[str] = None  # base64
    format: Optional[str] = None
    filename: Optional[str] = None


@dataclass
class SendResult:
    success: bool
    error: Optional[str] = None


class AgentWeChatClient:
    def __init__(self, base_url: str, token: str):
        self.base = base_url.rstrip("/")
        self.token = token
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        }
    
    # ---- Status ----
    async def auth_status(self) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self.base}/api/status/auth", headers=self.headers)
            resp.raise_for_status()
            return resp.json()
    
    async def login(self) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{self.base}/api/status/login", headers=self.headers)
            resp.raise_for_status()
            return resp.json()
    
    async def logout(self) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{self.base}/api/status/logout", headers=self.headers)
            resp.raise_for_status()
            return resp.json()
    
    # ---- Chats ----
    async def list_chats(self, limit: int = 50) -> list[dict]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.base}/api/chats", 
                headers=self.headers,
                params={"limit": limit}
            )
            resp.raise_for_status()
            return resp.json()
    
    async def open_chat(self, chat_id: str, clear_unreads: bool = True) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base}/api/chats/{chat_id}/open",
                headers=self.headers,
                params={"clearUnreads": clear_unreads}
            )
            resp.raise_for_status()
            return resp.json()
    
    async def find_chats(self, name: str) -> list[dict]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.base}/api/chats/find",
                headers=self.headers,
                params={"name": name}
            )
            resp.raise_for_status()
            return resp.json()
    
    # ---- Messages ----
    async def list_messages(self, chat_id: str, limit: int = 50) -> list[dict]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.base}/api/messages/{chat_id}",
                headers=self.headers,
                params={"limit": limit}
            )
            resp.raise_for_status()
            return resp.json()
    
    async def get_media(self, chat_id: str, local_id: int) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.base}/api/messages/{chat_id}/media/{local_id}",
                headers=self.headers
            )
            resp.raise_for_status()
            return resp.json()
    
    async def send_message(self, chat_id: str, text: str = None, 
                          image: dict = None, file: dict = None) -> dict:
        payload = {"chatId": chat_id}
        if text:
            payload["text"] = text
        if image:
            payload["image"] = image
        if file:
            payload["file"] = file
        
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base}/api/messages/send",
                headers=self.headers,
                json=payload
            )
            resp.raise_for_status()
            return resp.json()


# 辅助函数：创建 WeChatClient 实例
def create_client(base_url: str, token: str) -> AgentWeChatClient:
    return AgentWeChatClient(base_url, token)
