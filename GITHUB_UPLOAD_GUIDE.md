# GitHub 上传指南

## 当前状态
✅ Git仓库已初始化
✅ 所有文件已提交
✅ .gitignore 已配置
✅ LICENSE 已添加

## 上传步骤

### 方法一：使用GitHub网页（推荐新手）

1. **创建GitHub仓库**
   - 访问 https://github.com/new
   - 仓库名称：`xiaohongshu-sentiment-analysis` 或 `xhs-comment-analyzer`
   - 描述：小红书舆情分析系统 - 自动爬取评论并生成PDF报告
   - 选择 Public（公开）或 Private（私有）
   - ⚠️ 不要勾选 "Initialize this repository with a README"（我们已有README）

2. **关联远程仓库**
   ```bash
   git remote add origin https://github.com/你的用户名/仓库名.git
   ```

3. **推送代码**
   ```bash
   git branch -M main
   git push -u origin main
   ```

### 方法二：使用GitHub CLI（推荐熟练用户）

1. **安装GitHub CLI**
   - 访问 https://cli.github.com/ 下载安装

2. **登录GitHub**
   ```bash
   gh auth login
   ```

3. **创建并推送仓库**
   ```bash
   gh repo create xiaohongshu-sentiment-analysis --public --source=. --remote=origin --push
   ```

## 详细命令示例

### 如果你的GitHub用户名是 `yourname`

```bash
# 1. 添加远程仓库
git remote add origin https://github.com/yourname/xiaohongshu-sentiment-analysis.git

# 2. 重命名分支为main（GitHub默认分支）
git branch -M main

# 3. 推送到GitHub
git push -u origin main
```

### 如果推送失败（需要认证）

**使用Personal Access Token（推荐）：**

1. 访问 https://github.com/settings/tokens
2. 点击 "Generate new token (classic)"
3. 勾选 `repo` 权限
4. 生成token并复制
5. 推送时使用token作为密码：
   ```bash
   git push -u origin main
   # Username: 你的GitHub用户名
   # Password: 粘贴你的token
   ```

**或使用SSH（更安全）：**

1. 生成SSH密钥：
   ```bash
   ssh-keygen -t ed25519 -C "your_email@example.com"
   ```

2. 添加到GitHub：
   - 复制公钥：`cat ~/.ssh/id_ed25519.pub`
   - 访问 https://github.com/settings/keys
   - 点击 "New SSH key" 并粘贴

3. 使用SSH URL：
   ```bash
   git remote set-url origin git@github.com:yourname/xiaohongshu-sentiment-analysis.git
   git push -u origin main
   ```

## 推荐的仓库设置

### 仓库名称建议
- `xiaohongshu-sentiment-analysis`
- `xhs-comment-analyzer`
- `xhs-sentiment-report`

### 仓库描述
```
小红书舆情分析系统 | XiaoHongShu Sentiment Analysis System
自动爬取评论数据并生成专业PDF舆情报告
```

### Topics（标签）
添加以下标签便于搜索：
- `xiaohongshu`
- `sentiment-analysis`
- `web-scraping`
- `python`
- `selenium`
- `pdf-report`
- `data-analysis`

## 后续维护

### 更新代码
```bash
git add .
git commit -m "更新说明"
git push
```

### 创建Release
```bash
git tag -a v2.0.0 -m "Release v2.0.0"
git push origin v2.0.0
```

## 注意事项

⚠️ **上传前检查：**
- [ ] 确保没有包含敏感信息（密码、token等）
- [ ] 检查.gitignore是否正确配置
- [ ] 确认LICENSE文件已添加
- [ ] README.md内容完整

⚠️ **法律合规：**
- 本项目仅供学习研究使用
- 在README中明确说明使用限制
- 遵守小红书平台使用条款

## 完成后

上传成功后，你的项目将在：
```
https://github.com/你的用户名/仓库名
```

可以在README中添加徽章：
```markdown
![Python](https://img.shields.io/badge/python-3.7+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Status](https://img.shields.io/badge/status-active-success.svg)
```
