# ALS — 自适应学习系统

[English](README.md) 

我是 **Carol**，一名独立研究者与技术实践者，自 2015 年起从事自适应学习研究与产品研发。我相信，只要学生愿意学，就会有机会找到适合自己的学习路径；他们缺少的往往不是不够勤奋，而是一个能理解当下困难、陪他们跨过卡点的辅助者。基于这一信念，我在 2025 年发起并持续推进三年期的 **AINE（A Structural Exploration of AI-Native Educational Architectures）** AI 原生项目。

ALS 自适应学习系统是 AINE 中正在持续构建的 **基于 LLM 的自适应学习系统**。它的核心特色是让学生保持思考的主体性：基于大模型的自适应系统提供个性化的支持框架，帮助学生在卡住时继续推理和探索。

## 关于 AINE 与 ALS

ALS 是 **AINE「AI 原生教育结构体系的探索与实践研究」** 的一部分。AINE 是一项覆盖 2025–2027 年的研究与工程计划。ALS 延续 Context 子项目对教育交互的探索，将教学方法整理为可复用的 Skill，并逐步组合成持续演进的学习系统。项目的教育研究与设计文件收录于 [AINE OSF 项目档案](https://osf.io/eqv9f/overview?view_only=4d11a0a6f7264935aea08654defcce46)，读者可通过该链接更进一步了解研究的内容。

这个项目从研究问题、教育实验设计、产品形态到代码实现，都由我持续推进。我的[个人网站](https://aine.chaohuihsu.workers.dev/)汇集了个人背景、研究成果和 AINE 项目记录。

我希望通过分享这些工作，为教育工作者、研究者和开发者提供可以体验、讨论和继续构建的起点，也鼓励更多人创造能够解决真实教育问题的 AI 教育工具。欢迎在 GitHub Discussions 交流开发想法、教学场景和使用体验；若发现 Bug，也欢迎通过 Issues 提交。

## 学生提问体验

这个仓库包含可在本机运行的 ALS 应用。学生先在作业工作区与 Mrs. Peabody 一起审题，再决定是否需要进一步辅导。

- **进入作业工作区。** 可以自填题目，也可以通过 **Import sample assignments（导入范例作业）** 从五道范例中选择一道或多道，按顺序完成。
- **与 Mrs. Peabody 核对题意。** 围绕题意、条件和作答要求讨论，修改自己的草稿或答案，并勾选已检查的项目。**Task review progress（审题检查进度）** 随勾选更新。
- **需要时向老师求助。** 点击 **Ask a teacher（向老师求助）** 后，Socratic 接收本次审题形成的学习简报，包括当前题目、学生已填写的草稿和答案，以及已有的清单和对话信息。Socratic 根据这份简报追问学生的解题思路。
- **准备好后独立作答。** 点击 **Ready to practice independently（进入独立作答）**，继续独立完成同一道题。需要继续讨论时，可点击 **Return to tutoring（返回辅导）**。
- **在任一作业页面提交。** 把最终答案和题目要求的步骤写入 **My answer（我的答案）**。在 Peabody 页面或独立作答页面点击 **Submit Assignment（提交作业）**，都会在答案下方展开确认区，可以继续编辑或确认提交。确认后载入下一道已选范例。完成最后一道范例或自填题目后，页面显示完成提示并返回空白工作区。**Draft Work（解题草稿）** 用于演算。

### 学习流程图

学生自填题目或导入范例后，Peabody 主动提醒学生核对题意和作答要求。学生可以在 Peabody 页面直接提交作业，也可以点击 **Ask a teacher（向老师求助）**，Peabody会将本次作业的审题简报交给 Socratic。辅导后，学生可进入独立作答继续完成同一道题，需要时也可返回辅导。两条提交路径都可以先核对 **My answer（我的答案）**，再选择继续编辑或确认提交。确认后，ALS 会载入下一道已选范例，或显示完成提示。

![Peabody 与 Socratic 学习流程图](https://github.com/user-attachments/assets/3f363bd6-a2f9-437c-a23a-0133541e0836)

### 学生工作台

作业工作区（部分截图）

![作业工作区中的 Mrs. Peabody、解题草稿与审题清单](https://github.com/user-attachments/assets/20e5cdac-77a9-46f4-b61c-ae99d0ae7637)

与 Socratic 对话（部分截图）

![Socratic 对话与 Mrs. Peabody 传递的学习简报](https://github.com/user-attachments/assets/44ac9e9a-3650-4c24-8a53-14b9fa833d7c)

## 在本机运行 ALS

### 准备条件

- Windows、PowerShell、**Python 3.12** 和浏览器。
- 个人 API Key，以及有权使用的模型。模型需要支持 ALS 使用的 OpenAI 兼容 **Responses API** 功能，包括结构化 JSON 输出。模型调用费用由所选服务商收取。

当前仓库包含 Mrs. Peabody Skill 和 Socratic Inquiry Skill 2.0。应用启动时会检查本地设置、Socratic Skill 版本和所需文件。

```text
ALS/
├── app/
├── config/
├── skills/
│   ├── peabody/
│   │   └── SKILL.md
│   └── socratic-inquiry/
│       ├── SKILL.md
│       └── references/
│           ├── teaching-flow.md
│           └── visibility.md
└── requirements.lock.txt
```

### 1. 安装依赖

在 GitHub 选择 **Code → Download ZIP** 并解压，或克隆仓库。在包含 `requirements.lock.txt` 的文件夹中打开 PowerShell：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
```

如果没有 `py` 启动器，先用 `python --version` 确认版本为 3.12，再运行 `python -m venv .venv`。

### 2. 用自己的模型服务启动 ALS

#### 在 Windows 上使用 DeepSeek

安装依赖后，在解压或克隆的仓库中双击 [`scripts/start_deepseek.cmd`](scripts/start_deepseek.cmd)，按提示输入自己的 **DeepSeek API Key**。启动脚本默认使用 `https://api.deepseek.com` 和 `deepseek-flash` 模型。如需改用账户可调用的其他 DeepSeek 模型，在仓库目录的 PowerShell 中运行以下命令。可用模型见 [DeepSeek Responses API 文档](https://api-docs.deepseek.com/api/create-response/)。

```powershell
.\scripts\start_deepseek.cmd -Model deepseek-v4-pro
```

#### 使用 OpenAI 或其他兼容服务

在同一个 PowerShell 窗口中设置以下内容，将示例替换为服务商提供的密钥和模型 ID：

```powershell
$env:ALS_API_KEY = '<你的 API Key>'
$env:ALS_MODEL = '<你的模型 ID>'
```

使用 OpenAI 时，采用默认接口地址：

```powershell
$env:ALS_BASE_URL = ''
```

使用兼容 Responses API 的其他服务商时，填写对应接口地址。例如，DeepSeek 的地址为：

```powershell
$env:ALS_BASE_URL = 'https://api.deepseek.com'
```

请将 API Key 保存在个人本机环境中。每位运行 ALS 的使用者配置自己的服务商凭据。

在同一个 PowerShell 窗口检查配置并启动应用：

```powershell
.\.venv\Scripts\python.exe scripts/check_config.py
.\.venv\Scripts\python.exe -m app.main
```

### 3. 打开作业工作区

服务启动后，在浏览器访问 [http://127.0.0.1:8767/](http://127.0.0.1:8767/)，使用期间保持启动窗口开启。导入范例或自填题目即可开始审题。

打开或刷新首页会开始新的作业与辅导会话。

配置检查核对本地设置和必需文件。成功收到对话回复，才表示 ALS 能用你的密钥调用所选模型。请求失败时，请检查密钥、模型权限、账户余额和网络连接，并在页面提供 **Retry（重试）** 时再次尝试。

Socratic 会话记录保存在本机的 `var/data/sessions/`。当前版本在本次工作区会话中显示作业完成进度。需要调整端口或数据位置时，将 `config/settings.example.toml` 复制为 `config/settings.local.toml`，再修改相应设置。

## 开发与版本

设计文档与发布记录分别介绍学生端、审题体验和苏格拉底式教学方法。详见 [学生端 1.0](https://osf.io/eqv9f/files/swhva)、[Mrs. Peabody Design Doc](https://osf.io/eqv9f/files/2qhxa) 和 [Socratic Inquiry Skill 2.0](https://osf.io/eqv9f/files/27pz8)。

想了解 ALS 的完整设计构想与概念成品样例，可以浏览 [ALS Demo 仓库](https://github.com/carolhsu113/Adaptive_Learning_System_Demo)。

想了解 AINE 的完整研究背景，可以浏览 [AINE 项目网站](https://aine.chaohuihsu.workers.dev/)。

## 开源许可

本项目采用 [MIT 许可](LICENSE)。您可以使用、修改和分发本软件，包括用于商业用途，但须保留版权声明和许可声明。完整条款见 LICENSE 文件。

版权所有 (c) 2026 Hsu,Chao-Hui。
