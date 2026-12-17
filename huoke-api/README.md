# 货客接口服务（独立目录 / 首版）

本服务提供三套 OAuth 回调、服务端加密保存令牌、线索接收 API、Zoho CRM Leads Upsert。不会把平台密钥或 token 放进浏览器。

## 已实现的服务端流程
- 抖音：OAuth 授权入口、code 换 token、refresh token 刷新。
- 快手网站应用：OAuth 授权入口、code 换 token、refresh token 刷新。
- Zoho CRM：OAuth offline 授权、授权码换 token、refresh token 刷新。
- 线索入口：`POST /api/leads`，通过 Bearer API key 鉴权，按 source + source_id 去重。
- Zoho：`POST /api/leads/{id}/sync-zoho`，调用 CRM v8 Leads/upsert，按 Email/Phone 去重。
- `GET /api/status` 返回授权状态，不返回任何密钥或 token。

## 启动
1. 复制 `.env.example` 为 `.env`，填入平台开发者应用配置。
2. 生成加密密钥：`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
3. 设置 APP_BASE_URL 为部署后的 HTTPS 域名；三个平台的回调地址分别登记为：
   - `https://你的域名/oauth/douyin/callback`
   - `https://你的域名/oauth/kuaishou/callback`
   - `https://你的域名/oauth/zoho/callback`
4. `docker build -t huoke-api . && docker run --env-file .env -p 8000:8000 huoke-api`

## 授权入口
- `/oauth/douyin/start`
- `/oauth/kuaishou/start`
- `/oauth/zoho/start`

## 接收线索示例
```http
POST /api/leads
Authorization: Bearer <INBOUND_API_KEY>
Content-Type: application/json
```
```json
{"source":"douyin","source_id":"平台线索唯一ID","name":"客户称呼","phone":"","email":"","company":"个人客户","product":"投资金条","region":"杭州","content":"客户主动公开表达的购买需求","consent":"not_provided"}
```

写入后调用 `POST /api/leads/{id}/sync-zoho`。联系方式仅在客户明确同意提供/转交时写入。

## 重要边界
OAuth 成功只代表账号授权，不等于获得线索数据权限。抖音/快手具体线索读取接口需按应用类型、申请的 scope 和平台审核结果另行启用；本服务先提供安全 OAuth、统一线索接收与 Zoho 同步链路。不得抓取私信或未授权个人资料。

## 部署前必须补齐
- 配置真实域名、HTTPS、持久化数据库（生产建议 PostgreSQL）和强随机密钥。
- 三个平台创建应用并登记上面的精确回调 URL。
- 申请并审核通过所需的线索/营销接口权限。
- 通过平台实际授权后，验证 scope 和真实线索 API。当前没有平台 App ID/Secret，也没有可供验证的实际账号授权，因此不能宣称已连通生产账号。
