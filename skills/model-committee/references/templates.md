# Model Committee Prompt & Report Templates

Use `<SCRATCH>` as shorthand for `<Artifact Directory Path>/scratch/committee`. Replace `<SEAT>`, `<DISPLAY_NAME>`, and `<N>` (`1`, `2`, ...) with exact values.

---

## 1. Per-Question Context File (`<SCRATCH>/q<N>/question.md`)

Write this file before dispatching `R0` for question `N` so every model gets identical, self-contained context:

```markdown
# Question Q<N>

## User Question
<Exact user prompt / question>

## Conversation & Workspace Context
<Relevant background from prior turns, active constraints, key file paths, or "None — standalone question.">
```

---

## 2. `Q1` Worker Startup & Blind `R0` Brief (`swarm add`)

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

---

## 3. `Q2+` Follow-Up Blind `R0` Board Prompt (`post_message`)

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

## 4. Round Briefing File (`<SCRATCH>/q<N>/brief_d<R>.md`)

Before starting Debate Round `R` (`1`, `2`, or `3`), compile all seats' latest submissions and isolate the cruxes:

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

### Debate Rounds `D1` & `D2` (`post_message` for `R = 1` or `2`):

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

### Final Debate Round `D3` (`post_message` for `R = 3`):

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

---

## 6. Final User Report Templates

### Template A — Consensus Reached (Aligned)

```markdown
> **Committee Outcome:** Consensus Reached (<Immediate Blind Consensus | Debate Round R/3>)
> **Models:** <Model Display Name 1>, <Model Display Name 2>, ...

### Consensus Answer
<Clear, comprehensive, directly actionable answer integrating the committee's verified findings>

### Deliberation Highlights
- **Initial Alignment & Shifts:** <Brief note on how models started in R0 and what key evidence/critiques shaped the final consensus>
- **Agreed Caveats & Assumptions:** <Key edge cases or conditions noted by the committee>
```

### Template B — Unaligned After 3 Rounds of Debate (Split Decision)

```markdown
> **Committee Outcome:** Unaligned After 3/3 Debate Rounds (<e.g., 2–1 Split | 3-Way Split>)
> **Models:** <Model Display Name 1>, <Model Display Name 2>, ...

### Common Ground
<Points, facts, and constraints that ALL models agreed upon>

### Core Crux(es) of Disagreement
- <Crux 1: concise statement of why the camps diverge>

### Camp A — <Model Display Name(s)>
- **Verdict:** <Concrete answer / recommendation>
- **Strongest Arguments & Evidence:** <Key reasoning and verified citations>
- **Trade-offs:** <Acknowledged downsides>

### Camp B — <Model Display Name(s)>
- **Verdict:** <Concrete answer / recommendation>
- **Strongest Arguments & Evidence:** <Key reasoning and verified citations>
- **Trade-offs:** <Acknowledged downsides>

### How to Decide
- **Choose Camp A if:** <Objective condition / priority>
- **Choose Camp B if:** <Objective condition / priority>
```
