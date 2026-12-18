# 货客接口服务（独立目录 / 首版）

本服务提供三套 OAuth 回调、服务端加密保存令牌、线索接收 API、Zoho CRM Leads Upsert。不会把平台密钥或 token 放进浏览器。

## 已实现的服务端流程
- 抖音：OAuth 授权入口、code 换 token、refresh token 刷新。
- 快手网站应用：OAuth 授权入口、code 换 token、refresh token 刷新。
- Zoho CRM：OAuth offline 授权、授权码换 token、refresh token 刷新。
- 线索入口：`POST /api/leads`，通过 Bearer API key 鉴权，按 source + source_id 去重。
- Zoho：`POST /api/leads/{id}/sync-zoho`，调用 CRM v8 Leads/upsert，按 Email/Phone 去重。
- 社交评论线索同步：默认创建 Zoho Leads；可选配置 `ZOHO_SOCIAL_EXTERNAL_ID_FIELD`，使用 Zoho 中已创建并标记为 Unique + External ID 的单行字段执行 Upsert，以平台+评论 ID 防止服务端异常重试时重复建档。该字段不能由货客擅自假设存在；Zoho 官方说明 External ID 需要在 CRM 中创建，且仅 Enterprise/Ultimate 版本提供。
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


## 官方评论读取接口（本次开发）

### 抖音：读取已授权账号自己作品的评论
- 接口：`GET /api/douyin/comments?source=my_video&video_id=作品ID&cursor=0&count=20`
- 货客服务使用抖音 OAuth 用户 token 调用官方 `GET https://open.douyin.com/item/comment/list/`。
- 必须申请并获批 `item.comment`，且账号完成授权；每页最多 20 条。
- 返回评论 ID、原文、时间、评论用户平台 ID、昵称、点赞数和回复数。

### 抖音：读取关键词搜索视频的评论
- 接口：`GET /api/douyin/comments?source=keyword_video&video_id=sec_item_id&cursor=0&count=20`
- 调用官方 `GET https://open.douyin.com/video/search/comment/list/`，使用应用 client_token。
- 关键词视频需先在抖音开放平台创建并审核通过；关键词视频搜索能力需申请 `video.search`，评论读取需申请 `video.search.comment`。
- 官方搜索范围限制为最近 1 天发布的公开视频；申请关键词必须与自身业务相关，不能用通用品类词或竞品品牌词。
- `video_id` 必须传关键词视频搜索接口返回的加密 `sec_item_id`，不是普通分享链接或任意作品 ID。

所有请求需带：`Authorization: Bearer <INBOUND_API_KEY>`。接口只读取当前账号/应用权限允许的评论，不绕过平台授权。

### 快手
快手普通网站应用目前没有核实到全站短视频评论正文读取 API，因此不伪造该能力。另已接入官方 Webhook 允许的直播评论事件：`POST /webhooks/kuaishou/live-comments`，按 `kwaisign`（Webhook 指南引用的附录 1 参数签名算法）验签，只收高/中意向黄金白银评论并去重。平台需要在应用后台配置回调地址、开通对应直播评论事件并配置关键词；该入口仅覆盖平台实际推送的直播评论，不等于全站短视频搜索。


### 货客金条/银条关键词获客（新增）
- 接口：`GET /api/douyin/keyword-comments?keyword=金条&within_seconds=3600&count=10&video_pages=3&comment_pages=3`
- 先调用官方关键词视频搜索 `GET /video/search/`，再对返回的 `sec_item_id` 调用关键词视频评论列表，筛选最近 1 小时内的评论。
- **严格只保留两类客户**：高意向（明确想买/求购/采购/下单）和中意向（明确询价/议价）。没有明确购买信号的评论全部排除，不入库、不显示。
- 需要账号授权 scope `video.search`，并由平台审核通过关键词；评论列表使用应用 client_token。接口带 `Authorization: Bearer <INBOUND_API_KEY>`。
- 返回作品标题、评论原文、时间、评论用户平台 ID、意向分、规格/数量和官方接口实际提供的作品分享链接。若官方评论接口未返回昵称或分享链接，货客不会伪造。
- 单次触发扫描支持分页：`video_pages` 和 `comment_pages` 均可设为 1–5，默认各扫描最多 3 页；每页视频最多 20 条，每条视频每页评论最多 50 条。分页受平台游标和权限约束，不代表全站无遗漏；尚未实现后台定时轮询和快手全站短视频评论读取。
- 快手官方短视频全站评论正文接口尚未核实开放，因此不标记为已实现。


### 客户筛选规则（严格模式）
- 保留：明确购买/求购/采购金条、黄金、银条、白银等（高意向）；明确询价或议价（中意向）。
- 排除：黄金/白银回收、出售、卖出、转让；行情讨论、涨跌预测、科普；木材等其他商品；没有明确购买/询价/议价信号的内容。
- 抖音关键词视频搜索的用户授权 token 需要 `video.search`；关键词评论列表使用应用 `client_token`，并要求应用本身获批 `video.search.comment`。评论 scope 不能错误地当成用户 OAuth scope 检查。


### 快手直播评论 Webhook（新增）
- 回调地址：`POST /webhooks/kuaishou/live-comments`。
- 校验请求头 `kwaisign`：按快手 Webhook 接入指南明确引用的附录 1 规则，对 JSON 顶层参数按 ASCII 键排序、排除 `sign/access_token` 与空值，拼接 `key=value` 后追加应用密钥并计算 MD5；采用常量时间比较。注意这与附录 2 支付回调的原始 body + app_secret 算法不同。优先使用 `KUAISHOU_APP_SECRET`，旧变量 `KUAISHOU_WEBHOOK_SECRET` 仅作同值兼容别名；可配置 `KUAISHOU_APP_ID` 做应用身份校验。
- 只保留明确购买或明确询价/议价的黄金白银评论，其他内容不入库。
- 使用平台评论 ID（或消息 ID + 数组序号）去重；成功返回 `result=1`，避免平台重复重试。
- 需要在快手应用后台配置 Webhook 回调并由平台开通 liveComment 事件及关键词；该官方能力针对直播互动，不是任意短视频全站评论接口。



## 抖音/快手公开视频评论获客适配器（2026-12-18）

新增第三方公开内容数据服务适配器，避免把普通 OAuth 或快手广告接口误当成全站评论搜索：

- 入口：`GET /api/public-search/buyer-comments?platform=douyin&keyword=金条` 或 `platform=kuaishou`。
- 需要货客自己的 `Authorization: Bearer <INBOUND_API_KEY>`，以及服务端环境变量 `ANYDATA_API_KEY`。
- 先按关键词搜索公开视频，再读取每条作品的一级评论；只保留最近 `within_seconds`（默认 3600 秒）内、被意向分类器识别为黄金/白银高意向或中意向的评论。
- 返回评论原文、评论时间、评论者公开昵称/ID（供应商提供时）、作品链接、意向类型、规格数量和本次实际费用；符合条件的评论同时写入货客 SocialLead 客户库并按评论 ID 去重。
- 为防止意外费用，每次扫描最多 2 页视频搜索、10 条作品、每条最多 3 页评论。按当前供应商公示价，单次扫描理论上最多约 $0.10（两页搜索、10 条作品、每条 3 页评论）；搜索页约 $0.02，评论页约 $0.002。AnyData 注册页当前显示新账号赠送 $0.55，但服务处于 private beta，新账号需要 beta code；注册页还提供申请 beta access 的入口。文档其他页面显示 $0.10 试用额度，存在页面标注不一致，以账户实际余额为准。
- 供应商页面把接口标注为预览；抖音评论接口目前只能按热度排序，快手评论第一页含精选评论、后续页才主要按最新排序。因此“最近一小时”只是对实际返回评论时间做过滤，不能保证覆盖全部一小时内评论，更不是全站无遗漏。
- 第三方服务账户和 API Key 尚未由项目持有人创建/配置；未设置 Key 时接口会返回 503，不会伪装成已接通。

供应商接口文档：
- 抖音搜索与评论：`https://getanydata.com/zh/apis/douyin/videos/search/`、`https://getanydata.com/zh/apis/douyin/videos/comments/list/`
- 快手搜索与评论：`https://getanydata.com/zh/apis/kuaishou/videos/search/`、`https://getanydata.com/zh/apis/kuaishou/videos/comments/list/`
