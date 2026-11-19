# ALS — Adaptive Learning System

[中文版](README.zh-CN.md)

I’m **Carol**, an independent researcher and technology practitioner working on adaptive learning research and product development since 2015. I believe that students who are willing to learn can find a learning path that suits them. What they often lack is not diligence, but someone who understands their current difficulties and helps them move past the points where they get stuck. With this belief, I launched and have continued to develop the three-year **AINE (A Structural Exploration of AI-Native Educational Architectures)** AI-native project since 2025.

ALS is an **LLM-based adaptive learning system** being continuously developed within AINE. Its central feature is preserving students’ ownership of their thinking: the system provides a personalized support framework that helps students continue reasoning and exploring when they get stuck.

## About AINE and ALS

ALS is part of **AINE — A Structural Exploration of AI-Native Educational Architectures**. AINE is a research and engineering initiative spanning 2025–2027. ALS builds on the Context subproject’s exploration of educational interaction, organizing teaching methods into reusable Skills and gradually combining them into an evolving learning system. Educational research and design documents are available in the [AINE OSF project archive](https://osf.io/eqv9f/overview?view_only=4d11a0a6f7264935aea08654defcce46), where readers can explore the research in more detail.

I continue to develop this project across its research questions, educational experiment design, product design, and code implementation. My [personal website](https://aine.chaohuihsu.workers.dev/) brings together my background, research outcomes, and AINE project records.

By sharing this work, I hope to provide educators, researchers, and developers with a starting point they can try, discuss, and build on, and encourage more people to create AI educational tools that address real educational problems. Please use GitHub Discussions to share development ideas, teaching scenarios, and experiences with the system. Bug reports are welcome through Issues.

## The student question experience

This repository is the runnable main project for the ongoing development of ALS. The student workspace starts with Mrs. Peabody, who helps students read a mathematics problem closely before deciding whether they need further help. Students can enter their own problem or load one of five examples, then edit the problem, draft work, and answer as they think.

Mrs. Peabody uses the current assignment to generate a checklist and ask focused questions about the problem, its conditions, and what the answer must show. The student checks each item, and **Task review progress** reflects those checkmarks.

- **Enter the assignment situation:** enter your own problem or load an example.
- **Review the problem:** discuss the current checklist with Mrs. Peabody, revise your work, and mark the items you have checked.
- **Choose how to continue:** **Submit Assignment** ends the review and opens the next unseen example. After all five examples have been displayed, the workspace returns to blank fields for your own problem. **Ask a teacher** opens the existing Socratic experience using John’s prepared learning brief.
- **Discuss the reasoning:** respond to Socratic’s focused questions in your own words.
- **Continue thinking:** follow Socratic’s questions to organize your ideas further.
- **Move toward independent practice:** **Ready to practice independently** expresses the intended next stage of the learning flow. After working through the current question, students can leave AI support to try solving the problem independently or review their thinking further.
- **Keep a record of thinking:** Socratic conversations are saved locally so students can return to their reasoning process.

### Learning flow

The diagram presents the broader learning flow, from expressing a difficulty and discussing the reasoning to independent answers and saved learning records. The current student interface supports task review with Mrs. Peabody and dialogue with Socratic.

![Student learning flow](docs/assets/student-learning-flow.en-US.png)

### Student workspace (selected screenshots)

Assignment situation (earlier interface)

![ALS student workspace: mathematics problem, draft solution, Mrs. Peabody, and task-review checklist](docs/assets/Screenshot-StudentHome-v0.1-2026-10-01.png)

Conversation with Socratic

![Conversation with Socratic](docs/assets/Screenshot-SocraticChat-v1.0-2026-10-02.png)



## Run ALS locally

### Prerequisites

- Windows, PowerShell, **Python 3.12**, and a browser.
- Download or clone this repository.
- Your own API key and model ID from a provider supporting the **Responses API**. Model usage is billed by the selected provider.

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

Download or clone the source code, then open PowerShell in the ALS repository folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
```

### 2. Choose your model service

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

### 3. Start the application

```powershell
.\.venv\Scripts\python.exe scripts/check_config.py
.\.venv\Scripts\python.exe -m app.main
```

After the configuration check passes and the service starts, open a **private browsing window (Incognito/InPrivate)** and visit **http://127.0.0.1:8767/**. Keep the PowerShell window open while using ALS. Load an example to begin, or enter a problem and select **Review problem**. Reply to Mrs. Peabody and use the checklist to review your work.

**For this version, please use a private browsing window.** ALS does not yet have user accounts, and your browser remembers the last conversation. A regular window may reopen that conversation, so your new replies could continue an earlier session. Private browsing keeps this experience separate from your regular browser’s saved session. To start a fresh experience, close all existing private windows before opening a new one; another private tab or window may share the same session.

The configuration check verifies local settings and required files. The first conversation request connects to your selected model provider. If a request fails, follow the on-screen guidance to check your API key, model permissions, account balance, and network connection. When **Retry** is available, you can try again.

Socratic session records are saved in `var/data/sessions/`. Peabody submissions are unavailable for later viewing in this trial. Keep the session directory as personal local data. To change the port or data location, copy `config/settings.example.toml` to `config/settings.local.toml` and update the relevant settings.

## Development and versions

The design documents and release logs describe the student interface, the task-review experience, and the Socratic teaching method. See [Student Interface 1.0](https://osf.io/eqv9f/files/swhva), the [Mrs. Peabody Design Doc](https://osf.io/eqv9f/files/2qhxa), and [Socratic Inquiry Skill 2.0](https://osf.io/eqv9f/files/27pz8).

To explore the complete ALS design concept and examples of the envisioned product, visit the [ALS Demo repository](https://github.com/carolhsu113/Adaptive_Learning_System_Demo).

For the full AINE research background, visit the [AINE project website](https://aine.chaohuihsu.workers.dev/).

## License

This project is licensed under the [MIT License](LICENSE). You may use, modify, and distribute the software, including for commercial purposes, provided that you retain the copyright and license notices.

Copyright (c) 2026 Hsu,Chao-Hui.
