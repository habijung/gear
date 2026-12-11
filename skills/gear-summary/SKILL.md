---
name: gear-summary
description: 현재 대화 세션의 진행 상황을 요약하고, 새 세션에서 컨텍스트를 복구할 수 있는 프롬프트를 생성합니다. 사용자가 세션 요약이나 컨텍스트 복구 프롬프트를 요청할 때 사용합니다.
argument-hint: "[--copy] [--web]"
allowed-tools: Read, Write, Bash
compatibility: opencode, claude, antigravity
---

# Session Summary Generator

사용자가 `/gear-summary`를 입력하면 이 스킬이 트리거됩니다.

## Instructions

언어를 `markdown`으로 지정한 단 하나의 코드 블록을 출력하세요. 가변 내용(마크다운·내부 코드 블록 등)을 감싸는 이 바깥 코드 블록은 **들여쓰기 없이 줄 맨 앞에서** 기본 백틱 4개(` ```` `)로 열고 닫고, 내용에 백틱이 4개 이상 연속으로 나오면 그보다 1개 더 긴 펜스를 쓰세요. 이 블록은 두 가지 역할을 동시에 수행해야 합니다:

1. 사용자가 읽기 위한 세션 요약
2. 새 채팅 세션에서 컨텍스트를 복구하기 위한 프롬프트

대화 주제와 관계없이 아래의 표준 헤더(`##`) 형식을 사용하여 요약본을 작성하세요. 각 섹션 하단에는 필요에 따라 문단, 하위 헤더(`###`), 코드 블록, 표 등을 자유롭게 사용하여 상세한 기술적 정보를 포함할 수 있습니다.

### Standard Headings

요약본 작성 시 다음 5가지 기본 헤더를 반드시 사용하세요:

- `## 1. Core Goal`: 이 세션에서 달성하려는 핵심 목표에 대한 상세 설명.
- `## 2. Architecture & Key Context` (Optional): 기술적 설계, 데이터 파이프라인, 아키텍처 다이어그램 등 주요 컨텍스트 명시.
- `## 3. Current Status`: `gear-tasks`의 Output Format(진행 막대와 `# | 태스크 | 상태 | 결과·비고` 표)을 사용하고, 세션에서 쓴 태스크 번호를 유지. 세션 목표 줄과 "다음:" 줄은 각각 `## 1. Core Goal`, `## 5. Next Steps`가 맡으므로 생략. `gear-tasks`를 읽을 수 없으면 같은 4열 표와 `✅ 완료`·`🔄 진행 중`·`⏳ 대기`·`⏸ 보류`·`⏭ 이관`·`❌ 취소` 상태만 사용.
- `## 4. Key Decisions & Constraints`: 세션 중 내려진 주요 결정 사항 및 반드시 준수해야 할 제약/규칙 기록.
- `## 5. Next Steps`: 다음에 수행할 작업 목록을 우선순위 순으로 작성.

### Dynamic Flexibility

세션의 특성에 따라 깊이 있는 기술적 세부 사항을 보존해야 할 경우, 위 표준 헤더 외에 추가적인 `##` 헤더(예: `## API Schema`, `## Database Design`)를 자유롭게 생성하여 포함할 수 있습니다.

### Constraints

블록 마지막에 반드시 다음 문장을 포함하세요:

> Context loaded. Please acknowledge this summary and let me know when you are ready to proceed with the Next Steps.

## Web Usage Guide

Gemini(Web), Claude.ai 등 슬래시 커맨드를 지원하지 않는 환경에서도 동일한 기능을 사용할 수 있습니다.

**설정 방법:**

1. 사용 중인 AI 서비스의 Custom Instructions(또는 System Prompt) 설정을 엽니다.
2. 아래 내용을 추가합니다. `<prefix>` 부분은 원하는 단어로 변경하세요. (예: `my-summary`, `dev-summary`)

   `````text
   When I input `<prefix>-summary`, output a SINGLE Markdown code block serving as BOTH a mid-session summary AND a context recovery prompt. Summarize clearly using Markdown headings (##):

   - ## 1. Core Goal: Detailed description of the main objective.
   - ## 2. Architecture & Key Context (Optional): Explicitly capture technical designs, data pipelines, etc.
   - ## 3. Current Status: Use ✅ for completed and ⏳ for pending tasks.
   - ## 4. Key Decisions & Constraints: Document important decisions and rules.
   - ## 5. Next Steps: Prioritized list of the next actions.

   You may generate additional ## headings (e.g., ## API Schema) if the context
   requires preserving deep technical details. Use paragraphs, sub-headings (###),
   code blocks, and tables as needed.

   End the block with:
   "Context loaded. Please acknowledge this summary and let me know when you are ready to proceed with the Next Steps."

   Wrap everything in one fenced code block starting at column 0 with `markdown` on the opening fence:
   - Use 3 backticks (```) for inner code blocks.
   - Use at least 4 backticks (````) for the outer fence, and more than any backtick fence inside it.
   - Close the outer fence with matching backticks on its own line.
   `````

3. Custom Instructions에 추가한 뒤, 대화 중 `<prefix>-summary`를 입력하면 작동합니다.

## `--copy` 클립보드 복사

`--copy` 플래그가 지정되면 화면 출력을 생략하고, 요약 내용을 파일 저장 + 시스템 클립보드에 복사합니다. 토큰 절감을 위해 동일 내용의 중복 출력을 방지합니다.

### 실행 절차

1. **`.gear/` 초기화:** `.gear/` 디렉토리가 없으면 생성하십시오. `.gear/.gitignore`가 없으면 아래 내용으로 만들고, 이미 있으면 기존 규칙을 보존하면서 `summary.md`만 필요할 때 추가하십시오:

   ```gitignore
   # Gear - Generated file tracking policy
   # Tracked: plans/ (persistent, git-committed)
   # Ignored: temporary outputs
   review.md
   summary.md
   ```

2. **파일 저장:** 요약 내용을 `{project_root}/.gear/summary.md`에 Write합니다. 화면에 마크다운 코드 블록을 출력하지 마십시오.
3. **클립보드 복사:** 다음 Bash 명령으로 크로스 플랫폼 클립보드에 복사합니다:

   ```bash
   if command -v pbcopy &>/dev/null; then
     pbcopy < .gear/summary.md
   elif command -v xclip &>/dev/null; then
     xclip -selection clipboard < .gear/summary.md
   elif command -v xsel &>/dev/null; then
     xsel --clipboard --input < .gear/summary.md
   elif command -v wl-copy &>/dev/null; then
     wl-copy < .gear/summary.md
   elif command -v clip.exe &>/dev/null; then
     clip.exe < .gear/summary.md
   else
     echo "⚠️ No clipboard tool found" >&2; exit 1
   fi
   ```

4. **결과 안내:** 복사 성공 시 "`.gear/summary.md`에 저장 및 클립보드에 복사되었습니다.", 실패 시 에러 메시지를 출력합니다.

> `--copy` 없이 실행하면 기존과 동일하게 화면에 마크다운 코드 블록만 출력합니다 (파일 저장 및 클립보드 복사 없음).

## Guidelines

- **`--copy` 미사용 시:** 출력은 반드시 **언어를 `markdown`으로 지정한 단 하나의 코드 블록**이어야 합니다. 바깥 코드 블록은 **들여쓰기 없이 줄 맨 앞에서** 기본 백틱 4개(` ```` `)로 열고 닫고(내용에 백틱이 4개 이상 연속으로 나오면 그보다 1개 더 긴 펜스 사용), 블록 외부에 추가 텍스트를 출력하지 마세요.
- **`--copy` 사용 시:** 화면에 마크다운 코드 블록을 출력하지 마세요. 파일 저장 및 클립보드 복사 후 결과 안내 메시지만 출력하세요.
- 표준 헤더의 순서를 지키되, 필요에 따라 유연하게 내용을 확장하세요.
- 간결함보다는 **컨텍스트의 완전한 복구**를 최우선으로 하여 충분한 정보를 포함하세요.

---

**Updated At:** 2026. 12. 11.
