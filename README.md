# AstrBot agent-wechat 插件

通过 [agent-wechat](https://github.com/thisnick/agent-wechat) 将个人微信接入 AstrBot。

## 功能特性

- ✅ 接收微信消息（私聊/群聊）
- ✅ 发送文本消息
- ✅ 发送图片消息
- ✅ 自动处理未读消息
- ✅ 支持@回复（群聊）
- ✅ 权限控制（白名单）

## 安装

### 方式一：放入插件目录

```bash
# 1. 复制插件到 AstrBot 插件目录
cp -r astrbot_plugin_agent_wechat /path/to/astrbot/data/plugins/

# 2. 安装依赖
pip install httpx websockets

# 3. 重启 AstrBot
```

### 方式二：从 WebUI 安装

在 AstrBot WebUI -> 插件管理 -> 从市场安装或手动上传

## 配置

### 1. 启动 agent-wechat

```bash
# 安装 CLI
npm install -g @agent-wechat/cli

# 启动容器
wx up

# 扫码登录
wx auth login
```

### 2. 获取 Token

```bash
cat ~/.config/agent-wechat/token
```

### 3. 在 AstrBot WebUI 中配置

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| server_url | agent-wechat 地址 | http://localhost:6174 |
| token | 认证令牌 | - |
| dm_policy | 私聊策略 | open |
| group_policy | 群聊策略 | open |
| poll_interval_ms | 轮询间隔 | 1000 |

## 使用

配置完成后，微信消息会自动转发到 AstrBot 处理。

### 私聊

直接发送消息给微信账号即可。

### 群聊

- **open 模式**: 群内所有消息都会处理
- **allowlist 模式**: 只处理白名单用户的消息
- 配置 `requireMention: true` 可要求@机器人

## 架构

```
微信 Desktop (Docker)
    ↓
agent-wechat (REST API)
    ↓
AstrBot agent-wechat 插件
    ↓
AstrBot Core (LLM 处理)
    ↓
回复 → agent-wechat API → 微信
```

## 参考

- [agent-wechat](https://github.com/thisnick/agent-wechat)
- [AstrBot 平台适配器开发文档](https://docs.astrbot.app/dev/plugin-platform-adapter.html)
