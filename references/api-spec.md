# 微信公众号 API 接口约定

仅在取得用户明确授权与本地凭证后，按以下顺序调用：

1. `GET https://api.weixin.qq.com/cgi-bin/token?grant_type=client_credential&appid=...&secret=...`，获得 access_token。真实凭证只能作为本机环境变量或私有配置，不能打印或回复用户。
2. 图文正文图片：`POST /cgi-bin/media/uploadimg?access_token=...`，multipart/form-data 字段 `media`，一般需要 JPG/PNG，小于 1MB，响应 `url`。外部图片直接粘在正文可能被微信过滤，应换成微信返回的 URL。
3. 封面永久素材：`POST /cgi-bin/material/add_material?access_token=...&type=image`，multipart/form-data `media`，返回 `media_id`，传给图文 `thumb_media_id`。实际接口对封面图片格式、尺寸、配额可能更严格；以账号真实报错及最新微信官方文档为准。
4. 新增草稿：`POST /cgi-bin/draft/add?access_token=...`，请求 JSON `articles:[{article_type:'news', title, content, thumb_media_id, author, digest, content_source_url, need_open_comment:0, only_fans_can_comment:0}]`，返回 `media_id`。该 `media_id` 是草稿 ID，不是永久素材 ID。
5. 本版**不调用** `freepublish/submit`，绝不直接发表或群发。草稿只是存储，用户要进入微信公众号后台检查并点击发表。

常见故障：公众号 API 权限未开放；开发者密钥不正确；出口 IP 未加入公众号 IP 白名单；标题/正文/图片过大；微信云端接口临时失败。

参考：
- https://developers.weixin.qq.com/doc/offiaccount/Draft_Box/Add_draft.html
- https://developers.weixin.qq.com/doc/offiaccount/Asset_Management/Adding_Permanent_Assets.html
- https://open.workbuddy.cn/docs/skill

注意微信官方页面可能调整，调用时以最新文档与真实接口返回为准。
