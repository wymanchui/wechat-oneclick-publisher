# 新手使用方法

## 1. 安装依赖
在支持 Python 3.10+ 的本机/执行环境进入技能目录执行：

```bash
python -m pip install -r requirements.txt
```

## 2. 准备 Markdown 文章和图片
- 文章开头建议写 `# 文章标题`，后面使用 Markdown 正文。
- 图片使用 `![说明](images/示例.png)`，其中 `images` 文件夹位于 md 文件同级。也支持公开 HTTPS 图片链接。
- 封面使用 `--cover cover.jpg` 指定，或在文件 YAML 头部写 `cover: cover.jpg`。
- 所有图片来自你本人或具有使用授权。

## 3. 本地预览
```bash
python scripts/wechat_publish.py templates/example-article.md --mode preview --output wechat-output
```
用浏览器打开 `wechat-output/preview.html`。仅生成本地文件，不连接公众号。

## 4. 在用户自己电脑上安全配置
创建不在 Skill 安装包中的私有配置文件（例如你自己的主目录 `wechat.env`）：

```text
WECHAT_APP_ID=你的公众号APPID
WECHAT_APP_SECRET=你的公众号APPSECRET
```

不要把这个文件放进可分享文件夹、压缩包、云同步或聊天记录。不需要把密钥告知 Skill 卖家。

公众号后台需具有接口调用权限，并设置调用机器的公网出口 IP 白名单。缺少权限或网络环境受限时，上传功能不可用。

## 5. 用户明确同意后上传草稿
```bash
python scripts/wechat_publish.py 文章.md --mode draft --confirm-upload --cover 封面.jpg --env-file /path/to/private/wechat.env --output wechat-output
```
脚本输出 `draft_media_id` 代表成功创建草稿。进入微信公众平台 → 草稿箱查看，**不会直接发表给粉丝**。

## 不支持
Notion 直接抓取、Word 自动导入、GIF 动效保留、定时群发、多个账号批量发布，不包含在基础版中。
