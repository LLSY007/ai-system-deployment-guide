# A Beginner’s Guide to Deploying AI Systems for Real Work

[简体中文](README.md) · **English** | [Start with Stage 1 →](information-gathering.en.md)

> **Personal FDE Playbook** — Go from chatting with AI to deploying a system that handles real tasks.

## Local tools

[Prompt lint](mods/prompt-lint/) checks a JSON instruction for persona, incentive and override patterns. Run its [test](mods/prompt-lint/tests/check.py) with Python 3.10+ and jsonschema 4.18–4.x. A match requires human review. Use the [assembly](assemblies/task-intake.json) to combine it with the gateway.

## Start with a real task

[Module map (Chinese)](MODULES.md) · [Research](layer1-input-gateway/docs/SYSTEM_CONSTITUTION_v3.2-rc2.md) · [Human guide](layer1-input-gateway/docs/HUMAN_GUIDE.md) · [Offline gateway ZIP](applications/gateway.zip)

Before Stage 1, use the gateway to agree on scope, constraints and acceptance criteria. Hand the approved task to the [self-contained information gathering prompt (Chinese)](applications/information-gathering.md). Each module separates evidence, guidance and the files needed to run it.

## 👋 Why I built this repository

Many people install powerful AI agents and still use them as search boxes or for one-off conversations. How do you make an agent part of your daily work? How do you build a workflow you can rely on from scratch?

This playbook helps beginners approach their own work like a **forward deployed engineer (FDE)**. Pick a task you actually need to do. You’ll learn how to combine individual AI capabilities into a repeatable workflow you can supervise and automate. No coding experience required.

## ✨ What makes this guide useful?

- **Written for both you and your agent.** Each Markdown file teaches you a method and gives your agent a set of instructions it can follow.
- **Practical without code.** Start with the job at hand. You can work through the guide without studying the algorithms behind the models.
- **Three stages, from research to deployment and improvement.** Follow a repeatable process so you can tell what works and what to change when a prompt falls short.

## 🗺️ Roadmap

1. **[Stage 1 · Information gathering](information-gathering.en.md) — Complete ✅**

   Learn enough about an unfamiliar field to direct an agent and judge its work. Build a foundation in the domain, break down an expert’s standard operating procedure (SOP), then define quality criteria and develop your professional judgment.

2. **Stage 2 · System setup — In progress 🚧**

   Turn your notes into a working AI workflow. Identify constraints and choose a system design, organize context and rules into layers, connect the steps and place review checkpoints, then run a smoke test to check that the basic workflow works end to end.

3. **Stage 3 · Improving the system in use — Planned 📅**

   Collect examples of failures during real work. Use them to improve reliability and make it easier for people and agents to work together.

## 📂 Repository guide

| Stage | Chinese original | English edition |
| --- | --- | --- |
| 1 · Information gathering | [信息收集指南](01_给AI初学者的信息收集指南/信息收集指南.md) | [Information Gathering for AI Beginners](information-gathering.en.md) |
| 2 · System setup | `02_系统工程设置指南/` | In progress |
| 3 · Improving the system in use | `03_运行优化指南/` | Planned |

### Further reading and hands-on practice

* [Deep Learning Handbook (Chinese)](大模型从训练到落地-深度学习手册.md) follows a language model from training through evaluation and deployment, with a section on interview preparation.
* [Layer-1 Input Gateway](layer1-input-gateway/) (v1.2.0-rc2) is a Stage 2 prototype. It tracks requirement revisions, flags conflicts for human review and checks deliverables. From `layer1-input-gateway/`, run `python3 -m examples.quickstart_offline` to try the SDK without an API key.

## 🚀 Two ways to use this repository

**As a learning path.** Read the stages in order. Apply the research methods and practical tips in each module to a task of your own.

**As instructions for an agent.** Download the relevant Markdown file, add it to your agent’s workspace, and give it this prompt:

> Read the attached guide. I’ll give you a specific task next. Follow the guide’s framework and steps in order. Walk me through gathering the information one step at a time, then produce the Markdown files specified in the guide.

## 🤝 About the author and how to contribute

This repository is my public portfolio and a record of what I’m learning as I put **forward deployed engineering** into practice.

There are many ways to deploy an AI system. If you’re figuring out how to hand real work over to an AI agent, I’d love to hear what worked, what broke, and what you learned. Experiences from field deployments and personal workflows are equally welcome. [Open an issue](https://github.com/LLSY007/ai-system-deployment-guide/issues), submit a pull request, or join the discussion to help make this guide more useful.
