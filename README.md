# 基金从业资格考试 · 三色记忆卡片

> 一个完全由 AI 构建的基金从业资格考试学习系统：三色记忆卡片 + 间隔重复 + 每日计划 + 刷题 + 公式填空 + 模拟题。
>
> 它不是一个"刷题 App"的复刻，而是围绕**人类记忆机制**设计的一套 30 天学习流程。

🔗 **在线演示**：<https://simonzhong61776.github.io/fundcards/>
📦 **仓库地址**：<https://github.com/SimonZhong61776/fundcards>

> 演示版数据保存在浏览器本地；跨设备同步需按 `deploy/部署说明.md` 部署同步服务。

---

## 这个项目是怎么来的

这个项目的**全部内容**——题库整理、卡片设计、页面实现、题目校对、错题本逻辑、云同步、模拟考试、部署上线——都是在与 AI 编程助手（DeepSeek Harness）的对话中，由 AI 一步步构建和迭代出来的。

- 起初只是一份 Obsidian 里的《错题知识点汇总》
- AI 把 500+ 个知识点做成了三色翻转卡片
- 接着加上了遗忘曲线复习、每日计划、错题本、数字卡、公式填空、模拟考试
- 最后 AI 完成了题库交叉校对、手机适配、云端部署

**你可以直接用 AI 继续改它**（见下方「让 AI 帮你部署」）。

---

## 设计理念：按人类记忆规律定制

这个系统的每一个功能都对应一条记忆科学原理：

| 功能 | 对应的记忆机制 |
|---|---|
| 三色卡片（红/黄/绿） | 主动回忆 + 元认知标记，先回忆再翻面 |
| 1 / 3 / 7 / 15 / 30 天复习 | **间隔重复**（Spaced Repetition），对抗遗忘曲线 |
| 30 天学习计划 | 分批输入 + **巩固日**（每 7 天只复习） |
| 刷题 / 模拟考试 | **测试效应**（Testing Effect），检索本身就是强化 |
| 科目一/二交错出题 | **交错练习**（Interleaving），避免块状学习的假熟练 |
| 错题本 1/3/7 天重测 | 错误纠正 + 间隔再测，直到真正掌握 |
| 公式填空 | 变式练习，避免只记住选项位置 |
| 数字卡 | 高频数字专项，利用短时多次暴露 |

### 推荐的 60 天使用节奏

- **第 1~30 天**：每天约 1 小时，学完 528 张卡片 + 完成到期复习（系统自动排）
- **第 31~60 天**：每天刷题 30~35 道 + 每 5 天一套模拟卷（外部试卷或内置模拟题）
- 最后 5 天：全真模拟 + 错题总复习 + 公式/数字冲刺

> 系统内置了第一阶段（30 天）的完整计划；第二阶段刷题由使用者自行安排。

---

## 功能一览

- **学习**：三色翻转卡片、主动回忆、已知/模糊/不会标记
- **每日**：30 天启动式计划、第 7/14/21/28 天巩固日、补学、昨日回顾、30 天日历
- **刷题**：897 道单选/多选，含错题本、已会池、跨设备同步
- **公式填空**：82 道手写输入题，支持同义写法判定、错题本、已会
- **数字卡**：294 条数字类知识点速记
- **模拟题**：6 套共 593 题，支持模拟考试（120 分钟倒计时、暂停、进度存档继续）、练习、每套独立错题本
- **云同步**：可选的轻量同步服务，多设备共享进度（含删除墓碑，删除会同步）
- **移动端适配**：单文件 HTML，手机/平板/桌面通用

![类别页](docs/screenshots/category.png)
![学习页](docs/screenshots/study.png)
![公式填空](docs/screenshots/formula.png)
![模拟考试](docs/screenshots/exam.png)
![考试结果](docs/screenshots/result.png)

---

## 快速开始

### 方式一：直接打开（零依赖）

下载或克隆仓库后，双击 `index.html`，或放到任意静态服务器上即可。

### 方式二：本地起一个服务

```bash
python -m http.server 8080
# 打开 http://localhost:8080/index.html
```

> 直接以文件方式打开时，云同步会自动关闭，数据保存在浏览器 localStorage。

### 方式三：从源码构建

需要 Python 3.11+：

```bash
python tools/build_html.py
# 输出：基金从业三色卡片.html / dist/index.html
```

构建流程：

```
web/template.html  +  data/merged/*.json
        │
        ├─ build_quiz.py      卡片 → 刷题题库
        ├─ build_mock.py      知识点汇总 → 模拟题
        ├─ build_formula.py   公式 → 填空
        ├─ build_yati.py      押题卷 docx → 模拟题
        ├─ merge_mock_quiz.py 合并去重
        └─ build_html.py      注入数据 → 单文件 HTML
```

---

## 让 AI 帮你部署到云服务器

这个项目**本身就可以交给 AI 部署**。把下面这段话（连同仓库地址）发给任意 AI 编程助手即可：

> 请帮我把 GitHub 仓库 `https://github.com/SimonZhong61776/fundcards` 部署到我的云服务器：
> 1. 用 nginx 把 `index.html` 挂到 `http://你的域名/card/`
> 2. 如需多设备同步，同时部署 `deploy/sync_api.py`（Python 标准库，无第三方依赖），接口路径 `/card/api/progress`
> 3. 配置 systemd 守护同步服务，并说明如何查看日志
> 4. 如果我有域名，帮我用 Caddy 或 Let's Encrypt 配 HTTPS
> 5. 部署完成后验证页面可访问、同步接口可用

AI 会读取仓库里的文件，自动完成服务器配置。你也可以直接把这篇 README 发给它。

### 手动部署（简版）

```bash
# 1. 上传 index.html 到服务器
scp index.html root@your-server:/var/www/card/index.html

# 2. nginx 配置
location /card/ {
    alias /var/www/card/;
    index index.html;
    try_files $uri $uri/ /card/index.html;
}

# 3. 可选：同步服务
python3 deploy/sync_api.py  # 默认监听 127.0.0.1:8899，数据存同目录 progress.json
```

---

## 仓库结构

```
index.html              构建好的单文件应用（可直接使用）
web/template.html       页面源码模板
data/merged/            题库数据（卡片 / 刷题 / 模拟题 / 公式 / 数字）
tools/                  构建与校验脚本
deploy/                 部署说明与同步服务示例
docs/screenshots/       README 截图
spec/                   产品与前端规格说明
```

---

## 数据说明

- `data/merged/cards.json`：528 张学习卡片
- `data/merged/quiz.json`：897 道刷题
- `data/merged/mock.json`：456 道知识点模拟题
- `data/merged/yati.json`：6 套模拟卷 593 题
- `data/merged/formula.json`：82 道公式填空
- `data/merged/number_notes.json`：294 条数字知识点

题库由学习笔记整理并经 AI 交叉校对，但仍可能存在疏漏，欢迎提 Issue 指正。

---

## 许可证与声明

- 代码以 **MIT License** 开源
- 题库内容来自个人学习笔记整理，仅供学习交流，**不构成官方教材或考试命题**
- 本项目与基金业协会、任何考试机构无关联
- 使用本项目产生的学习结果由使用者自行负责
