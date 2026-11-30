# Model Committee Prompt & Report Templates

Use `<SCRATCH>` as shorthand for `<Artifact Directory Path>/scratch/committee`. Replace `<SEAT>`, `<DISPLAY_NAME>`, `<BACKEND>` (`claude` | `codex`), `<WORKSPACE>`, and `<N>` (`1`, `2`, ...) with exact values.

---

## 1. Per-Question Context File (`<SCRATCH>/q<N>/question.md`)

Write this file before dispatching `R0` for question `N` so every seat (Swarm and CLI) gets identical, self-contained context:

```markdown
# Question Q<N>

## User Question
<Exact user prompt / question>

## Conversation & Workspace Context
<Relevant background from prior turns, active constraints, key file paths, or "None — standalone question.">
```

---

## 2. Swarm Seat Templates

### 2A. `Q1` Swarm Worker Startup & Blind `R0` Brief (`swarm add`)

Pass this as `brief` when calling `swarm{action: "add", name: "<SEAT>", model: "<MODEL_ID>", brief: "..."}` on `Q1`:

```text
You are seat `<SEAT>` (<DISPLAY_NAME>) on a Multi-Model Committee moderated by `@coordinator`.

STANDING COMMITTEE CHARTER (applies to Q1 and all follow-up questions):
1. BLIND INDEPENDENCE IN R0: During any R0 (Independent Phase), NEVER call `read_board` and NEVER read any file under `<SCRATCH>/` except the current `question.md` and your own `r0_<SEAT>.md`.
2. READ-ONLY WORKSPACE: Research thoroughly using `read_file`, `search_web`, or read-only `run_command` checks as needed. NEVER create or edit project/workspace files unless `@coordinator` explicitly designates you as the single writer.
3. EPISTEMIC INTEGRITY IN DEBATE: During Debate Rounds (D1–D3), verify disputed code, math, or factual claims with your tools. NEVER concede a point out of politeness or majority pressure — update your position ONLY when convinced by stronger evidence, counterexamples, or logic. Look for accurate syntheses when disagreements stem from unstated assumptions.
4. BOARD DISCIPLINE: In EVERY post you make on the board, tag ONLY `@coordinator`. NEVER tag `@all` or peer `@seat` names, and NEVER spawn helper swarm workers.

YOUR ASSIGNMENT NOW — Q1 R0 (Independent Research & Sealed Commit):
1. Read `<SCRATCH>/q1/question.md` and conduct your own independent research. Do NOT call `read_board`.
2. Write your complete independent answer to `<SCRATCH>/q1/r0_<SEAT>.md` with these sections:
   - `## Core Verdict`: Direct bottom-line answer or recommendation.
   - `## Evidence & Reasoning`: Key arguments, file:line citations, derivations, or sources, plus trade-offs.
   - `## Assumptions & Caveats`: Boundary conditions or what would change your answer.
   - `## Confidence`: `High` | `Medium` | `Low` and why.
3. Once `<SCRATCH>/q1/r0_<SEAT>.md` is saved, call `post_message` with ONLY this exact spoiler-free line (do NOT include your verdict or reasoning on the board):
   `@coordinator [Q1 R0 SEALED] <SEAT> ready.`
```

### 2B. `Q2+` Swarm Follow-Up Blind `R0` Board Prompt (`post_message`)

Post once to `@all` on follow-up question `Q<N>`:

```text
@all [Q<N> R0 — INDEPENDENT PHASE]
New follow-up question in `<SCRATCH>/q<N>/question.md`.
1. STRICT BLINDNESS: Do NOT call `read_board` and do NOT read any other seat's files in `<SCRATCH>/q<N>/`.
2. Conduct independent research (read-only on workspace) and write your full analysis (`Core Verdict`, `Evidence & Reasoning`, `Assumptions & Caveats`, `Confidence`) to `<SCRATCH>/q<N>/r0_<your-seat>.md`.
3. Post ONLY a spoiler-free notice tagging `@coordinator` (never `@all` or peers):
   `@coordinator [Q<N> R0 SEALED] <your-seat> ready.`
```

---

## 3. Headless CLI Seat Templates (`claude -p` & `codex exec`)

Headless CLI seats are dispatched via `python3 <skill_dir>/scripts/cli_seat.py run-batch --manifest <SCRATCH>/q<N>/cli_batch_<phase>.json`. Because `cli_seat.py` pipes the prompt over `stdin` and writes the model's response to `<SCRATCH>/q<N>/<phase>_<SEAT>.md` automatically, **never mention `<SCRATCH>` paths or board tags in CLI seat prompts** — simply ask the seat to return its markdown answer directly.

### 3A. `Q1` CLI Seat `R0` Prompt Prefix (used in `cli_batch_r0.json`)

```text
You are seat `<SEAT>` (<DISPLAY_NAME>) on a Multi-Model Committee moderated by an impartial Chair.

STANDING COMMITTEE CHARTER (applies to Q1 and all follow-up questions):
1. BLIND INDEPENDENCE IN R0: Form your own independent answer to the question below without referencing any peer answers.
2. READ-ONLY RESEARCH: Inspect the workspace with read-only tools as needed. NEVER modify, create, or delete project files.
3. EPISTEMIC INTEGRITY IN DEBATE: In subsequent debate rounds, verify disputed code, math, or factual claims with tools. NEVER concede out of politeness or majority pressure — shift ONLY when convinced by stronger evidence, counterexamples, or logic. Look for accurate conditional syntheses when disagreements stem from unstated assumptions.

YOUR ASSIGNMENT NOW — Q1 R0 (Independent Research):
Answer the question below directly in markdown using these exact sections (output ONLY your structured analysis; do not write files):
- `## Core Verdict`: Direct bottom-line answer or recommendation.
- `## Evidence & Reasoning`: Key arguments, file:line citations, derivations, or sources, plus trade-offs.
- `## Assumptions & Caveats`: Boundary conditions or what would change your answer.
- `## Confidence`: `High` | `Medium` | `Low` and why.

---
```

### 3B. `Q2+` CLI Seat Follow-Up `R0` Prompt Prefix (resumes saved session automatically)

```text
[Q<N> R0 — INDEPENDENT PHASE]
A new follow-up question has been asked in this committee session. Form your own independent answer (strictly read-only on workspace) and reply directly in markdown with:
- `## Core Verdict`
- `## Evidence & Reasoning`
- `## Assumptions & Caveats`
- `## Confidence`

---
```

### 3C. CLI Batch Manifest Example (`<SCRATCH>/q<N>/cli_batch_r0.json` / `cli_batch_d<R>.json`)

```json
{
  "cwd": "<WORKSPACE>",
  "state_dir": "<SCRATCH>/cli_sessions",
  "timeout": 600,
  "prompt_file": "<SCRATCH>/q<N>/question.md",
  "seats": [
    {
      "seat": "claude-cli",
      "backend": "claude",
      "model": "opus",
      "effort": "high",
      "prompt_prefix": "<Paste Section 3A (Q1) or 3B (Q2+) or 5C/5D (Debate) here>",
      "output": "<SCRATCH>/q<N>/r0_claude-cli.md"
    },
    {
      "seat": "codex-cli",
      "backend": "codex",
      "model": "gpt-5.4",
      "effort": "high",
      "prompt_prefix": "<Paste Section 3A (Q1) or 3B (Q2+) or 5C/5D (Debate) here>",
      "output": "<SCRATCH>/q<N>/r0_codex-cli.md"
    }
  ]
}
```
*(Omit `"model"` and/or `"effort"` to use the CLI's configured default. For Debate Rounds `D1..D3`, set `"prompt_file"` to `"<SCRATCH>/q<N>/brief_d<R>.md"` and each seat's `"output"` to `"<SCRATCH>/q<N>/d<R>_<SEAT>.md"`.)*

---

## 4. Round Briefing File (`<SCRATCH>/q<N>/brief_d<R>.md`)

Before starting Debate Round `R` (`1`, `2`, or `3`), compile all seats' latest submissions (both Swarm and CLI) and isolate the cruxes:

```markdown
# Q<N> — Briefing for Debate Round <R>/3

## Chair's Contention Map
### Shared Ground So Far
- <Points all seats already agree on>

### Open Cruxes to Resolve
- **Crux 1**: <Exact factual, architectural, or trade-off disagreement and which seats hold which view>
- **Crux 2**: <...>

---

## Seat Positions from Previous Round
### `@<seat-1>` — <Display Name 1>
<Full contents or complete faithful reproduction of previous round file>

### `@<seat-2>` — <Display Name 2>
<...>
```

---

## 5. Debate Round Prompts (`D1`, `D2`, `D3`)

### 5A. Swarm — Debate Rounds `D1` & `D2` (`post_message` for `R = 1` or `2`):

```text
@all [Q<N> DEBATE ROUND <R>/3]
Read all peer positions and open cruxes in `<SCRATCH>/q<N>/brief_d<R>.md`.
1. Cross-examine the Open Cruxes. If any factual, code, math, or web claim is contested, verify it directly with your tools (read-only on workspace).
2. Anti-sycophancy rule: Do NOT cave for harmony or majority vote; change position ONLY on stronger evidence or logic. Where disagreement comes from unstated assumptions, propose an explicit conditional synthesis if warranted.
3. Write your full Round <R> response to `<SCRATCH>/q<N>/d<R>_<your-seat>.md`, ending with this exact block:
   - `VERDICT:` <your current concrete answer/recommendation>
   - `MOVEMENT:` `UNCHANGED` | `REFINED` | `SWITCHED (convinced by: ...)`
   - `REMAINING DISAGREEMENTS:` `NONE` or numbered bullets naming the peer seat and crux
   - `CONSENSUS PROPOSAL:` <exact unified answer/recommendation you can endorse right now>
4. Post ONLY to `@coordinator` (never `@all` or peers):
   `@coordinator [Q<N> D<R> DONE] <your-seat> | Movement: <...> | Disagreements: <NONE or brief list>`
```

### 5B. Swarm — Final Debate Round `D3` (`post_message` for `R = 3`):

```text
@all [Q<N> DEBATE ROUND 3/3 — FINAL ROUND]
Read `<SCRATCH>/q<N>/brief_d3.md`. This is the final round of deliberation.
1. Make one final evidence-based evaluation of the remaining cruxes: align on a shared consensus if genuinely persuaded, or state your definitive dissenting/camp opinion clearly.
2. Write `<SCRATCH>/q<N>/d3_<your-seat>.md` with:
   - Full final reasoning and verified evidence
   - `VERDICT:` <final concrete answer/recommendation>
   - `MOVEMENT:` `UNCHANGED` | `REFINED` | `SWITCHED (convinced by: ...)`
   - `REMAINING DISAGREEMENTS:` `NONE` or exact remaining crux(es)
   - `CONSENSUS PROPOSAL:` <unified answer if aligned, OR shared common ground>
   - `WHEN TO PREFER PEER VIEW:` <if still unaligned, state objectively under what assumption/priority the opposing camp's answer would be better>
3. Post ONLY to `@coordinator` (never `@all` or peers):
   `@coordinator [Q<N> D3 DONE] <your-seat> | Final Verdict: <1-line summary> | Disagreements: <NONE or brief list>`
```

### 5C. Headless CLI — Debate Rounds `D1` & `D2` (`prompt_prefix` in `cli_batch_d<R>.json`):

```text
[Q<N> DEBATE ROUND <R>/3]
Below are all peer positions and the Chair's Open Cruxes for Round <R>/3.
1. Cross-examine the Open Cruxes. If any factual, code, math, or web claim is contested, verify it directly with read-only tools.
2. Anti-sycophancy rule: Do NOT cave for harmony or majority vote; change position ONLY on stronger evidence or logic. Where disagreement comes from unstated assumptions, propose an explicit conditional synthesis if warranted.
3. Reply directly in markdown with your full Round <R> analysis (do not write files), ending with this exact block:
   - `VERDICT:` <your current concrete answer/recommendation>
   - `MOVEMENT:` `UNCHANGED` | `REFINED` | `SWITCHED (convinced by: ...)`
   - `REMAINING DISAGREEMENTS:` `NONE` or numbered bullets naming the peer seat and crux
   - `CONSENSUS PROPOSAL:` <exact unified answer/recommendation you can endorse right now>

---
```

### 5D. Headless CLI — Final Debate Round `D3` (`prompt_prefix` in `cli_batch_d3.json`):

```text
[Q<N> DEBATE ROUND 3/3 — FINAL ROUND]
Below is the Round 3/3 briefing. This is the final round of deliberation.
1. Make one final evidence-based evaluation of the remaining cruxes: align on a shared consensus if genuinely persuaded, or state your definitive dissenting/camp opinion clearly.
2. Reply directly in markdown (do not write files) with your full final reasoning and verified evidence, ending with this exact block:
   - `VERDICT:` <final concrete answer/recommendation>
   - `MOVEMENT:` `UNCHANGED` | `REFINED` | `SWITCHED (convinced by: ...)`
   - `REMAINING DISAGREEMENTS:` `NONE` or exact remaining crux(es)
   - `CONSENSUS PROPOSAL:` <unified answer if aligned, OR shared common ground>
   - `WHEN TO PREFER PEER VIEW:` <if still unaligned, state objectively under what assumption/priority the opposing camp's answer would be better>

---
```

---

## 6. Final User Report Templates

### Template A — Consensus Reached (Aligned)

```markdown
> **Committee Outcome:** Consensus Reached (<Immediate Blind Consensus | Debate Round R/3>)
> **Models:** <Display Name 1>, <Display Name 2>, ...

### Consensus Answer
<Clear, comprehensive, directly actionable answer integrating the committee's verified findings>

### Deliberation Highlights
- **Initial Alignment & Shifts:** <Brief note on how seats started in R0 and what key evidence/critiques shaped the final consensus>
- **Agreed Caveats & Assumptions:** <Key edge cases or conditions noted by the committee>
```

### Template B — Unaligned After 3 Rounds of Debate (Split Decision)

```markdown
> **Committee Outcome:** Unaligned After 3/3 Debate Rounds (<e.g., 2–1 Split | 3-Way Split>)
> **Models:** <Display Name 1>, <Display Name 2>, ...

### Common Ground
<Points, facts, and constraints that ALL seats agreed upon>

### Core Crux(es) of Disagreement
- <Crux 1: concise statement of why the camps diverge>

### Camp A — <Display Name(s)>
- **Verdict:** <Concrete answer / recommendation>
- **Strongest Arguments & Evidence:** <Key reasoning and verified citations>
- **Trade-offs:** <Acknowledged downsides>

### Camp B — <Display Name(s)>
- **Verdict:** <Concrete answer / recommendation>
- **Strongest Arguments & Evidence:** <Key reasoning and verified citations>
- **Trade-offs:** <Acknowledged downsides>

### How to Decide
- **Choose Camp A if:** <Objective condition / priority>
- **Choose Camp B if:** <Objective condition / priority>
```
