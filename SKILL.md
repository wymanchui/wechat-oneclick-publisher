---
name: wechat-oneclick-publisher
display_name: 公众号文章一键发布神器
display_name_en: WeChat Official Account Draft Publisher
description: 将 Markdown 图文文章自动排版、处理图片和封面，预览后上传微信公众号草稿箱。用户提到公众号排版、公众号文章一键发布、Markdown 转微信草稿时使用。
description_zh: Markdown 公众号排版、图片自动上传、封面素材上传、草稿箱一键保存。支持本地预览，避免误发。
description_en: Convert Markdown to WeChat-ready HTML, upload images and cover, and create an official-account draft with a local preview.
examples_zh:
  - "帮我把这篇 Markdown 排好版并预览公众号效果"
  - "把 article.md 连同封面 cover.jpg 上传到微信公众号草稿箱"
  - "检查这篇文章能不能发布到公众号，先不要上传"
examples_en:
  - "Preview this Markdown as a WeChat article"
  - "Save this Markdown and cover image to my WeChat Official Account drafts"
  - "Check whether this article is ready for WeChat publishing without uploading it yet"
version: 1.0.1
author: "Independent Publisher"
---

# 公众号文章一键发布

## 能力边界

本技能仅支持：Markdown 转公众号样式 HTML、插图本地化/压缩、预览、用户明确授权后上传 **微信公众号草稿箱**。**不能直接向粉丝群发，不提供定时群发、绕过公众平台权限或账号授权，也不能保证公众号 API 权限已开通。** 若用户说“立即发布”，先解释此版本仅保存草稿，待用户在公众号后台确认发表。

**任何时候都不要求用户在对话中粘贴 AppSecret、access_token 或 `.env` 原文；不把凭证写入 Skill 文件、ZIP、日志或聊天回复。** 通过终端让用户自行在本机设置环境变量/私有 `.env` 配置文件，仅给脚本传配置文件路径。切勿将用户账号凭证上传给第三方。

## 触发条件

用户要求：公众号文章排版、Markdown 转微信图文、公众号草稿箱、公众号自动插图、公众号文章发布。若只是咨询文章写作，可以先完成文章，再进行排版与预览。

## 执行流程

1. 阅读本文与 `@references/api-spec.md`、`@references/usage.md`。
2. 检查 Markdown 文件与本地图片是否可读取。上传草稿前需要封面图片，用户自行指定或在 Markdown 头部用 `cover:` 指定；无封面则先询问或生成本地预览，不假定上传成功。
3. 先运行纯本地**预览**，用户可以查看 `preview.html`；留意 GIF 会转换为静态首帧、部分复杂 HTML/样式会简化，需如实提醒。依赖安装：`python -m pip install -r requirements.txt`（仅在获用户许可且环境支持时）。
4. 运行：

   ```bash
   python scripts/wechat_publish.py /path/to/article.md --mode preview --cover /path/to/cover.jpg --output /path/to/output
   ```

5. 显示预览位置、标题、摘要和图片数量。确认用户明确希望“上传到草稿箱”，并告知将发生对外 API 写入操作。无需每次提交 AppSecret，用户在私有文件设置凭证。
6. 仅在用户明确确认并具备公众号接口权限时执行（**一定包含** `--mode draft --confirm-upload`）：

   ```bash
   python scripts/wechat_publish.py /path/to/article.md --mode draft --confirm-upload --cover /path/to/cover.jpg --env-file /path/to/private/wechat.env --output /path/to/output
   ```

7. 返回真实 API `draft_media_id`、草稿箱检查提醒；未取得成功响应不得宣称上传成功。上游接口出错，应报告错误码，不要静默重试创建草稿，以免重复上传。

## 注意事项

- 公众号开发者凭证为 **AppID/AppSecret**，不是 WorkBuddy 密码。需要公众号后台开通对应 API 权限并配置请求出口 IP 白名单；运行环境网络环境不同可能导致不通。
- 对外 API 写入必需用户明确授权；默认只预览。
- 图片：Markdown 本地相对路径或公网 HTTPS 链接，≤12MB 输入图片，可自动压缩至微信图文常见限制。普通 JPG/PNG 可上传；GIF **在本版只取静态首帧**，不能承诺保留动图。
- Word / Notion 直连、批量多个公众号、定时群发均非本版功能，勿在商品页宣传。
- 用户获得的是技能指令、脚本和使用说明；公众号服务本身及外部账号权限由用户自行承担。
- 若缺少代码执行工具或运行环境无法联网，则只能提供文章排版与手动操作说明；不能谎称一键发布已成功。
