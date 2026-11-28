# ALS — Adaptive Learning System

[中文版](README.zh-CN.md)

I’m **Carol**, an independent researcher and technology practitioner working on adaptive learning research and product development since 2015. I believe that students who are willing to learn can find a learning path that suits them. What they often lack is not diligence, but someone who understands their current difficulties and helps them move past the points where they get stuck. With this belief, I launched and have continued to develop the three-year **AINE (A Structural Exploration of AI-Native Educational Architectures)** AI-native project since 2025.

ALS is an **LLM-based adaptive learning system** being continuously developed within AINE. Its central feature is preserving students’ ownership of their thinking: the system provides a personalized support framework that helps students continue reasoning and exploring when they get stuck.

## About AINE and ALS

ALS is part of **AINE — A Structural Exploration of AI-Native Educational Architectures**. AINE is a research and engineering initiative spanning 2025–2027. ALS builds on the Context subproject’s exploration of educational interaction, organizing teaching methods into reusable Skills and gradually combining them into an evolving learning system. Educational research and design documents are available in the [AINE OSF project archive](https://osf.io/eqv9f/overview?view_only=4d11a0a6f7264935aea08654defcce46), where readers can explore the research in more detail.

I continue to develop this project across its research questions, educational experiment design, product design, and code implementation. My [personal website](https://aine.chaohuihsu.workers.dev/) brings together my background, research outcomes, and AINE project records.

By sharing this work, I hope to provide educators, researchers, and developers with a starting point they can try, discuss, and build on, and encourage more people to create AI educational tools that address real educational problems. Please use GitHub Discussions to share development ideas, teaching scenarios, and experiences with the system. Bug reports are welcome through Issues.

## The student question experience

This repository contains the runnable ALS application. The student workspace opens with Mrs. Peabody, who helps students read a mathematics problem closely before they decide whether to ask for tutoring.

- **Start in the assignment workspace.** Enter your own problem or use **Import sample assignments** to select one or more of the five available examples. Work through the selected examples in order.
- **Review the problem with Mrs. Peabody.** Discuss the problem, its conditions, and what your answer needs to show. Revise your draft or answer and check items yourself. **Task review progress** reflects your checkmarks.
- **Ask for tutoring when you need it.** **Ask a teacher** opens Socratic with a learning brief built from the current problem, your draft and answer so far, and the available checklist and conversation details from the Peabody review. Socratic uses that context to ask focused questions about your reasoning.
- **Work independently when ready.** Select **Ready to practice independently** to continue the same problem on your own. **Return to tutoring** brings you back to the Socratic conversation.
- **Submit from either workspace.** Enter your final answer and any required steps in **My answer**. In both the Peabody workspace and Independent practice, **Submit Assignment** opens a confirmation below the answer. Select **Keep editing** or **Confirm submission**. Confirming opens the next selected example. After the last example or a problem you entered yourself, ALS shows completion and returns to blank fields. Draft Work is for scratch work.

### Learning flow

After students enter their own problem or import sample assignments, Peabody prompts them to check what the problem asks and what their answer needs to show. Students can submit the assignment directly from the Peabody page or select **Ask a teacher**. If they ask for help, Peabody passes the brief from the current task review to Socratic. After tutoring, students can continue working on the same problem in **Independent practice** and return to tutoring if needed. In either submission path, students can review **My answer**, then choose **Keep editing** or **Confirm submission**. Once they confirm, ALS opens the next selected example or shows a completion message.

![Peabody and Socratic learning flow](https://github.com/user-attachments/assets/068d3ca1-f338-42f2-8f4c-72007624e9ee)

### Student workspace (selected screenshots)

Assignment workspace

![Assignment workspace with Mrs. Peabody, draft work, and the task-review checklist](https://github.com/user-attachments/assets/20e5cdac-77a9-46f4-b61c-ae99d0ae7637)

Conversation with Socratic

![Socratic conversation with the learning brief from Mrs. Peabody](https://github.com/user-attachments/assets/44ac9e9a-3650-4c24-8a53-14b9fa833d7c)

## Run ALS locally

### Prerequisites

- Windows, PowerShell, **Python 3.12**, and a browser.
- Your own API key and access to a model that supports the OpenAI-compatible **Responses API** features used by ALS, including structured JSON output. Model usage is billed by your provider.

This repository includes the Mrs. Peabody Skill and Socratic Inquiry Skill 2.0. At startup, the application checks local settings, the Socratic Skill version, and its required files.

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

### 1. Install dependencies

On GitHub, select **Code → Download ZIP** and extract the archive, or clone the repository. Open PowerShell in the folder that contains `requirements.lock.txt`:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
```

If the `py` launcher is unavailable, use `python -m venv .venv` after confirming that `python --version` reports 3.12.

### 2. Start ALS with your model service

#### DeepSeek on Windows

After installing dependencies, double-click [`scripts/start_deepseek.cmd`](scripts/start_deepseek.cmd) in the extracted or cloned repository and enter your own **DeepSeek API key** when prompted. The launcher uses `https://api.deepseek.com` and the `deepseek-flash` model by default. To select a different DeepSeek model available to your account, run the following from the repository folder in PowerShell. See the [DeepSeek Responses API model list](https://api-docs.deepseek.com/api/create-response/).

```powershell
.\scripts\start_deepseek.cmd -Model deepseek-v4-pro
```

#### OpenAI or another compatible service

Set the following values in the same PowerShell window, replacing the examples with the API key and model ID supplied by your provider:

```powershell
$env:ALS_API_KEY = '<your API key>'
$env:ALS_MODEL = '<your model ID>'
```

For OpenAI, use the default endpoint:

```powershell
$env:ALS_BASE_URL = ''
```

For another provider compatible with the Responses API, specify its endpoint. For example, the DeepSeek endpoint is:

```powershell
$env:ALS_BASE_URL = 'https://api.deepseek.com'
```

Keep your API key in your personal local environment. Each person running ALS configures their own provider credentials.

Check the configuration and start the application from the same PowerShell window:

```powershell
.\.venv\Scripts\python.exe scripts/check_config.py
.\.venv\Scripts\python.exe -m app.main
```

### 3. Open the workspace

Once the service starts, open [http://127.0.0.1:8767/](http://127.0.0.1:8767/) and keep the launcher or PowerShell window open. Import sample assignments or enter a problem to start.

Opening or refreshing the main page starts a fresh assignment and tutoring session.

The configuration check verifies local settings and required files. A successful conversation confirms that ALS can use your API key and selected model. If a request fails, check your API key, model permissions, account balance, and network connection. Use **Retry** when available.

Socratic session records are stored on your computer in `var/data/sessions/`. This version tracks assignment completions in the current workspace session. To change the port or data location, copy `config/settings.example.toml` to `config/settings.local.toml` and update the relevant settings.

## Development and versions

The design documents and release logs describe the student interface, the task-review experience, and the Socratic teaching method. See [Student Interface 1.0](https://osf.io/eqv9f/files/swhva), the [Mrs. Peabody Design Doc](https://osf.io/eqv9f/files/2qhxa), and [Socratic Inquiry Skill 2.0](https://osf.io/eqv9f/files/27pz8).

To explore the complete ALS design concept and examples of the envisioned product, visit the [ALS Demo repository](https://github.com/carolhsu113/Adaptive_Learning_System_Demo).

For the full AINE research background, visit the [AINE project website](https://aine.chaohuihsu.workers.dev/).

## License

This project is licensed under the [MIT License](LICENSE). You may use, modify, and distribute the software, including for commercial purposes, provided that you retain the copyright and license notices.

Copyright (c) 2026 Hsu,Chao-Hui.
