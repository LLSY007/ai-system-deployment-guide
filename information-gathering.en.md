# Stage 1 · Information Gathering for AI Beginners

[简体中文](01_给AI初学者的信息收集指南/信息收集指南.md) · **English** | [Back to the playbook](README.en.md)

> **Goal.** When you’re building an AI system for an unfamiliar task, you and your agent need a shared understanding of the work. Learn enough to direct the agent and review its output. Along the way, produce the three documents you’ll use to set up the system in Stage 2.

[1. Learn the domain](#module-1--learn-the-domain) · [2. Map the expert workflow](#module-2--map-the-expert-workflow) · [3. Define quality](#module-3--define-quality-and-develop-professional-judgment)

## Module 1 · Learn the domain

### 1. What to collect

**The vocabulary people use every day**

- **Core terms.** Which concepts do you need to understand before you can follow a conversation in this field?
- **Commonly confused terms.** Which terms sound interchangeable to beginners but mean different things to practitioners?
- **Workplace jargon and abbreviations.** Which expressions do people use on the job that rarely appear in textbooks?

**The tools experts use to think**

- **Methods, theories, models, and ways of thinking.** How do practitioners break down a problem?
- **Quantitative measures.** Which metrics do they use to judge performance?

**The underlying logic and trade-offs**

- **First principles.** What is the essential activity or exchange? Describe it in one sentence.
- **Competing goals.** What do people have to give up to improve something else? Look for situations where three desirable outcomes can’t all be achieved at once.

### 2. Where to look

1. Ask an AI assistant to explain the field in plain language.
2. Read the tables of contents and glossaries of respected handbooks and textbooks.
3. Explore subject categories in research databases and read the introductions to review papers.
4. Check professional association guidelines and official standards for definitions, metrics, and limits on when they apply.
5. Use Wikipedia to trace connections between concepts.
6. Explore curated GitHub lists such as `awesome-<topic>`, learning paths on [roadmap.sh](https://roadmap.sh/), expert blogs, Zhihu, and Substack.

> **Reuse the list.** Give these same research directions to your agent and ask it to find the sources for you.

### 3. What to produce

Save **`[task]_domain-primer.md`**. Organize it under the headings above and cite the sources for each topic. This gives the agent structured background for the task. Follow some of the citations yourself and read the original material.

### 4. Practical tip

**Use the time you save to go deeper.** Set a time budget for the whole task before you start. If the agent finishes its research early, spend some of the remaining time reading the sources and working through the ideas before moving on.

---

## Module 2 · Map the expert workflow

### 1. What to break down

**Start with the sequence.** Sketch the main steps of an expert’s standard operating procedure (SOP) before adding detail. Four steps labeled A, B, C, and D are enough to start.

**Describe each step using input, process, and output (IPO).**

| Element | Question to answer |
| --- | --- |
| Input | What materials or information must be available before work can begin? |
| Process | What does the practitioner actually do with those inputs? |
| Output | What intermediate result goes to the next step? |

**Mark decisions and checkpoints.**

- **Decision.** Where does the next step depend on a condition? Write down the condition and the path to take in each case.
- **Checkpoint.** Where does the work take the most time or effort? Use a longer arrow to make that bottleneck visible on the map.

These are often the points where you’ll need to get involved personally.

**List the tools.** Record the software, databases, checklists, and templates practitioners use at each step.

### 2. Where to look

1. Search for `[task] SOP`, `[task] playbook`, `[task] workflow`, or `[task] checklist`. The public outlines of paid courses and specialist newsletters can also reveal how practitioners structure the work.
2. Look for ready-made templates in Notion and open-source workflows on GitHub.
3. Give your agent the domain primer from Module 1 and ask it to draft an SOP. Then give it the real examples you found in steps 1 and 2. Have it compare the draft with those examples, add missing steps, and remove unsupported ones.

### 3. What to produce

Save **`[task]_expert-sop.md`**. Include a workflow diagram, notes for each step, and a clear division of responsibilities.

```mermaid
flowchart LR
    A[Step A] ---->|Most time spent here| B{Decision B}
    B -->|Condition 1| C1[Step C1]
    B -->|Condition 2| C2[Step C2]
    C1 --> D[Step D]
    C2 --> D
```

The longer arrow from A to B marks the most time-consuming part of the work. At B, the workflow branches to C1 or C2. Both paths lead to D.

Attach a note to **every step** with its name, inputs, actions, outputs, tools, and who does the work. Choose one of three labels: **AI alone**, **AI and a person**, or **a person alone**.

### 4. Practical tips

- **Find the hidden work.** Look for tedious cleanup, manual checks, and unwritten steps that textbook descriptions leave out.
- **Start with a rough map.** Add detail as you learn. You’ll keep refining the workflow once it’s in use.
- **Look for opportunities to save effort.** Flag the slowest and most frustrating steps. They’re promising places to test whether AI assistance pays off.

---

## Module 3 · Define quality and develop professional judgment

### 1. What to collect

**Explicit requirements**

- **At each step.** What must an intermediate output satisfy before it can move on?
- **At delivery.** What rules govern format, length, data sources, mandatory disclosure of AI use, and compliance?

**Tacit standards, sometimes called “taste”**

Study outstanding examples. Identify the choices that make them work and put the experience behind those choices into words. What would a practitioner notice that a beginner might miss?

**Current and outdated practices**

Look for the strongest approaches from the past year or two. Identify older techniques that practitioners have stopped using.

**Deal-breakers**

List basic mistakes that would make an otherwise polished result unacceptable.

### 2. Where to look

1. Search for `[task] scoring criteria`, `[task] rubric`, `[task] competition scorecard`, `[task] benchmark`, or `[task] review criteria`.
2. Read engineering blogs, breakdowns of award-winning work, and creators’ accounts of their process. Pay attention to what they changed and why.
3. Search practitioner discussions on Zhihu, X, and Reddit for common beginner mistakes and deal-breakers. What do experienced reviewers repeatedly complain about?

### 3. What to produce

Save **`[task]_quality-criteria.md`** with three sections:

1. **Scoring rubric.** For each criterion, describe what earns 1, 3, or 5 points. Link it to the relevant step in the SOP.
2. **Examples with commentary.** Analyze two or three strong examples. Include an average example and a failed one, and explain where each falls short.
3. **Automatic rejection criteria.** List the violations that disqualify an output regardless of its total score.

### 4. Practical tips

- **Calibrate your own judgment.** Compare examples yourself. Turn your impressions into concrete rules before passing them to the agent.
- **Write standards as actions.** Replace vague adjectives with one or two things the person or agent must do or avoid.
