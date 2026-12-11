# Agent Skills

이 디렉토리는 Claude, Antigravity, OpenCode, Pi 등 호환되는 AI 에이전트들이 공통으로 사용하는 **Agent Skills**를 저장하는 곳입니다.

## 🌟 What are Agent Skills?

Agent Skill은 AI 에이전트가 특정 상황에서 어떻게 행동해야 하는지, 혹은 어떤 도메인 지식을 활용해야 하는지를 정의한 모듈화된 지침서입니다. 에이전트는 사용자의 요청을 분석하고, 필요한 경우 관련된 스킬을 동적으로 로드하여 작업을 수행합니다.

## 📂 Directory Structure

각 PC의 시스템 스킬과 이 저장소의 스킬을 명확히 구분(Namespace)하기 위해, 모든 스킬 이름 앞에는 반드시 **`gear-`** 접두사를 붙여야 합니다.

각 스킬은 고유한 이름의 디렉토리(`gear-kebab-case`) 안에 `SKILL.md` 파일 형태로 작성되어야 합니다.

```text
skills/
├── gear-my-new-skill/
│   ├── SKILL.md
│   └── scripts/ (옵션: 실행 스크립트)
└── gear-another-skill/
    └── SKILL.md
```

## 📝 How to Create a Skill (Universal Template)

여러 하네스(Claude Code, Codex, Pi, Antigravity, OpenCode)에서 호환되도록 [Agent Skills 사양](https://agentskills.io/specification)을 기준으로 다음 규격을 따르세요.

1. **YAML Frontmatter (필수):** 파일 최상단에 `---`로 둘러싸인 메타데이터를 작성합니다.
2. **Name Matching & Namespace:** `name` 속성의 값은 반드시 **`gear-kebab-case`** 형태의 소문자여야 하며, **디렉토리 이름과 정확히 일치**해야 합니다. (전역 스킬과의 이름 충돌을 방지하기 위함입니다)
3. **Description (필수):** 무엇을 하는지를 250자 이내로 작성하고, 에이전트가 스스로 호출할 수 있는 스킬이면 언제 사용하는지(예: "사용자가 ~를 요청할 때 사용합니다.")도 함께 적습니다. 하네스는 `name`과 `description`만 보고 스킬 자동 사용 여부를 판단하므로, 사용 시점 문구는 `trigger` 같은 별도 필드가 아니라 여기에 적습니다.
4. **Optional Standard Fields:** `compatibility`(지원 환경 서술)와 `allowed-tools`를 필요할 때 사용합니다.
5. **Harness-specific Fields (선택):** 실제로 필요한 경우에만 사용하고, 기본값은 적지 않습니다.
   - `argument-hint`: 스킬 호출 시 표시할 입력 힌트 (Claude Code)
   - `disable-model-invocation: true`: 에이전트가 스스로 호출하지 못하게 하고 사용자 호출만 허용 (Claude Code, Pi, OpenCode). 기본값 `false`는 적지 않습니다.
6. **Unsupported Fields:** `trigger`처럼 어느 하네스도 읽지 않는 필드는 사용하지 않습니다.
7. **Updated At (필수):** 파일 본문 마지막에 `---` 구분선과 함께 `**Updated At:** YYYY. M. D.` 형식으로 작성 날짜를 기록합니다.
8. **가변 코드 블록 펜스 규칙:** 가변 내용(diff·커밋 메시지·마크다운 등)을 감싸는 코드 블록은 **들여쓰기 없이 줄 맨 앞에서** 기본 백틱 4개(` ```` `)로 열고 닫고, 내용에 백틱이 4개 이상 연속으로 나오면 그보다 1개 더 긴 펜스를 쓰도록 명시합니다.

### 📄 Example `SKILL.md`

```markdown
---
name: gear-frontend-reviewer
description: React 또는 Vue.js 프론트엔드 코드를 리뷰합니다. 사용자가 프론트엔드 코드 리뷰를 요청할 때 사용합니다.
argument-hint: "[파일 경로 또는 PR 번호]" # Claude Code 전용 (선택)
allowed-tools: Read Grep
compatibility: claude, codex, antigravity, opencode, pi
---

# Frontend Code Reviewer

이 스킬은 프론트엔드 코드 리뷰를 수행합니다.

## Instructions

1. 컴포넌트는 항상 함수형으로 작성되었는지 확인하세요.
2. 접근성(a11y) 위반 사항이 없는지 검토하세요.

## Guidelines

- 상태 관리가 불필요하게 복잡하지 않은지 확인하고, 더 나은 대안을 제시하세요.

---

**Updated At:** YYYY. M. D.
```

## 🏗 Recommended Execution Patterns (Advanced)

복잡한 작업을 수행하는 스킬(예: `gear-review`)의 경우, 예측 가능하고 안정적인 동작을 위해 **3-Step Structured Protocol**을 따르는 것을 권장합니다.

1. **Step 1 — Initialization (초기화):** 사용자가 입력한 인자(파일 경로, 플래그 등)를 파싱하고, 프로젝트 상태(`git diff` 등) 및 컨텍스트 파일(`AGENTS.md`) 유무를 확인합니다.
2. **Step 2 — Execution (수행):** 수집된 컨텍스트를 바탕으로 핵심 작업을 수행합니다. 가능한 경우 세부 태스크별로 서브 에이전트들을 병렬로 실행하여 효율을 높입니다.
3. **Step 3 — Output (출력 및 저장):** 최종 결과를 출력하고, 필요한 경우 로컬 파일(예: `.gear/review.md`)에 저장하여 영속성을 확보합니다.

## 🔗 Compatibility & Integration

각 에이전트별로 분산된 환경 설정을 줄이기 위해, 범용 에이전트들은 통합 디렉토리인 `~/.agents/skills`를 활용하는 것을 권장합니다.
이 저장소의 스킬들은 다음 경로에 심볼릭 링크로 연결하여 사용할 수 있습니다:

- **Universal (Antigravity CLI 1.5.16+, OpenCode, Pi):** `~/.agents/skills/` (관리 포인트 일원화)
- **Claude Code (전용 규격):** `~/.claude/skills/`

추후 `scripts/install.sh` 스크립트를 통해 위 경로들에 대한 심볼릭 링크 생성을 자동화할 수 있습니다.

## 📋 Skills List

| Skill           | Description                                                  |
| :-------------- | :----------------------------------------------------------- |
| `gear-cmux`     | cmux 패널 세션 저장 및 복원 실패 시 재개 명령어 안내         |
| `gear-commit`   | 원자적 커밋(Atomic Commits) 전략 기반의 커밋 보조            |
| `gear-plan`     | 구현 계획 수립 및 `.gear/plans/` 기반 멀티 에이전트 핸드오프 |
| `gear-plan-dev` | 저장된 계획을 로드하여 개발을 이어가는 컨텍스트 복구 스킬    |
| `gear-question` | 병렬 탐색을 통한 코드 및 아키텍처 질의응답                   |
| `gear-review`   | 3-Step 프로토콜 기반 코드 리뷰 (`--save`·`--clear`로 저장)   |
| `gear-summary`  | 세션 요약 및 컨텍스트 복구용 프롬프트 생성 (Web 호환)        |
| `gear-tasks`    | 태스크 리스트를 고정 표 형식으로 출력하고 다음 할 일 제시    |
