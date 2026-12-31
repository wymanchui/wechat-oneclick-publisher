# 公众号文章一键发布神器（wechat-oneclick-publisher）

把 Markdown 图文文章自动排版为公众号样式 HTML，处理并压缩插图与封面，先本地预览，经明确授权后上传**微信公众号草稿箱**。

> 本 Skill 只保存草稿，不群发、不定时发布、不绕过微信公众平台权限。

## 目录结构

```
wechat-oneclick-publisher/
├── SKILL.md                      # 技能主指令（触发条件、流程、安全边界）
├── README.md                     # 本文件
├── requirements.txt              # Python 依赖
├── references/
│   ├── api-spec.md               # 微信公众号接口约定与常见故障
│   └── usage.md                  # 新手使用步骤
├── scripts/
│   └── wechat_publish.py         # 排版、图片处理、预览、草稿创建
└── templates/
    └── example-article.md        # 排版示例文章
```

## 安装到 WorkBuddy

把整个 `wechat-oneclick-publisher` 目录复制到 skills 目录：

```bash
# Windows（Git Bash）
cp -r wechat-oneclick-publisher ~/.workbuddy/skills/
```

安装依赖（Python 3.10+）：

```bash
python -m pip install -r requirements.txt
```

## 使用

### 1. 本地预览（默认，不联网写入）

```bash
python scripts/wechat_publish.py templates/example-article.md --mode preview --output wechat-output
```

打开 `wechat-output/preview.html` 查看效果。`result.json` 记录标题、图片数量与告警。

### 2. 上传草稿箱（需明确授权 + 公众号 API 权限）

在自己电脑的私有目录创建 `wechat.env`（**不要提交到仓库**）：

```text
WECHAT_APP_ID=你的公众号APPID
WECHAT_APP_SECRET=你的公众号APPSECRET
```

然后执行：

```bash
python scripts/wechat_publish.py 文章.md --mode draft --confirm-upload \
  --cover 封面.jpg --env-file /path/to/private/wechat.env --output wechat-output
```

返回 `draft_media_id` 才算创建成功；需到公众号后台草稿箱人工检查并发表。

## 安全边界

- 凭证只走本机环境变量或私有 `--env-file`；不写入 SKILL、脚本、日志或聊天回复。
- 必须显式传 `--confirm-upload` 才触发对外写入；默认只做本地预览。
- 远程图片仅允许公开 HTTPS，脚本会拦截本地/内网/私网地址。
- GIF 会转为静态首帧；输入图片上限 12MB，自动压缩至公众号限制内。
- 上传前需确认公众号已开通接口权限，并把运行机器的公网出口 IP 加入白名单。

## 不支持

直接群发、定时群发、Word/Notion 直连、GIF 动效保留、多账号批量发布。
