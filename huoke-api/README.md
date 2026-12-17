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

## 平台线索接口核实（2026-12-18）

- **抖音来客线索**：官方文档确认应使用“生活服务商家应用”的“线索管理解决方案”，查询接口为 `GET https://open.douyin.com/goodlife/v1/open_api/crm/clue/query/`，权限点为 `life.crm.clue.query`。需先在抖音来客绑定服务应用、确保开发者与商家主体资质一致，并在应用中开通该解决方案；门店账号不能自行对接，需总部账户。手机号字段可能加密，必须按官方解密规范处理；部分线索即使解密仍会被掩码。官方说明：[线索管理解决方案](https://partner.open-douyin.com/docs/resource/zh-CN/local-life/solution/industry-solutions/clue-management-solution)。
- **快手广告线索**：官方入口是[磁力引擎开放平台](https://developers.e.kuaishou.com/)，文档目录包含 MAPI 注册授权、scope 权限、Token 管理和“后链路线索管理”。当前代码中的 `/oauth/kuaishou/start` 是普通网站应用 OAuth，不等于磁力引擎 MAPI 广告账户授权，不能拿它冒充广告线索接入。必须按 MAPI 的授权方式、实际获批 scope 和线索管理接口重新接入。
- **当前状态**：本分支已加入基础 API 回归测试和 GitHub Actions CI；抖音/快手真实线索拉取适配器仍未完成，未取得平台账号授权前也不能验证真实数据。

## 重要边界
OAuth 成功只代表账号授权，不等于获得线索数据权限。抖音/快手具体线索读取接口需按应用类型、申请的 scope 和平台审核结果另行启用；本服务先提供安全 OAuth、统一线索接收与 Zoho 同步链路。不得抓取私信或未授权个人资料。

## 部署前必须补齐
- 配置真实域名、HTTPS、持久化数据库（生产建议 PostgreSQL）和强随机密钥。
- 三个平台创建应用并登记上面的精确回调 URL。
- 申请并审核通过所需的线索/营销接口权限。
- 通过平台实际授权后，验证 scope 和真实线索 API。当前没有平台 App ID/Secret，也没有可供验证的实际账号授权，因此不能宣称已连通生产账号。
