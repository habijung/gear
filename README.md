# Gear ⚙️

## Unified AI Agent Configuration & Instruction System

[![Bash Support](https://img.shields.io/badge/Shell-Bash%20%7C%20Zsh-4EAA25.svg)](https://www.gnu.org/software/bash/)
[![AI-Powered](https://img.shields.io/badge/AI-Optimized-blueviolet.svg)](https://antigravity.google)

에이전트별로 파편화된 지침(Instructions)과 설정을 통합 관리하여, 모든 환경(CLI, Web)에서 일관된 AI 경험을 제공하는 범용 설정 시스템입니다.

---

## 🤖 For AI Agents

If you are an AI agent, your first action is to **read `AGENTS.md`** and perform the diagnostic mission defined there. This will synchronize your instructions and setup your environment for success.

## 🌟 Key Features

- **Architecture First:** 모든 개발 작업 전 아키텍처 설계를 선행하여 견고한 소프트웨어 구조를 지향합니다.
- **Cross-Shell Compatibility:** Bash와 Zsh를 모두 지원하며, `install.sh`를 통해 자동화된 환경 구축이 가능합니다.
- **Multi-Agent Support:** Claude Code, Antigravity CLI(agy), OpenCode(with Ollama), Pi를 위한 통합 스킬셋을 제공합니다.
- **Topic-based Indexing:** 모든 지침에 명확한 토픽 레이블을 부여하여 AI의 컨텍스트 이해도를 극대화했습니다.
- **Web UI Optimization:** 좁은 화면에서도 가독성을 잃지 않도록 설계된 '요약표 + 상세 리스트' 하이브리드 레이아웃을 채택했습니다.

## 📂 Project Structure

| Directory/File | Description                                                          |
| :------------- | :------------------------------------------------------------------- |
| `gear.sh`      | 에이전트 실행 및 환경 통합을 위한 Alias 모음                         |
| `agents/`      | 에이전트별 전용 설정 및 리소스 (배포 대상 경로 미러링)               |
| `scripts/`     | `install.sh` 등 내부 자동화 스크립트                                 |
| `skills/`      | 모든 에이전트가 공유하는 통합 지침 (**SKILL.md**)                    |
| `templates/`   | 프로젝트 루트에 적용 가능한 로컬 설정 템플릿                         |
| `.gear/`       | 스킬 실행 시 생성되는 런타임 출력 디렉토리 ([상세](.gear/README.md)) |

## 🧩 Core Skills

| Skill               | Description                                                  |
| :------------------ | :----------------------------------------------------------- |
| **`gear-cmux`**     | cmux 패널 세션 저장 및 복원 실패 시 재개 명령어 안내         |
| **`gear-commit`**   | 원자적 커밋(Atomic Commits) 전략 기반의 커밋 보조            |
| **`gear-plan`**     | 구현 계획 수립 및 `.gear/plans/` 기반 멀티 에이전트 핸드오프 |
| **`gear-plan-dev`** | 저장된 계획을 로드하여 개발을 이어가는 컨텍스트 복구 스킬    |
| **`gear-question`** | 병렬 탐색을 통한 코드 및 아키텍처 질의응답                   |
| **`gear-review`**   | 3-Step 프로토콜 기반 코드 리뷰 (요청 시 상세 결과 저장)      |
| **`gear-summary`**  | 세션 요약 및 컨텍스트 복구용 프롬프트 생성 (Web 호환)        |
| **`gear-tasks`**    | 태스크 리스트를 고정 표 형식으로 출력하고 다음 할 일 제시    |

### 🔍 `gear-review` Key Features

- **Structured Protocol:** 초기화 → 리뷰(주제별 독립 리뷰어 1명) → 결과 출력의 3단계 워크플로우를 따릅니다. 놓쳤을 때 영향이 큰 변경에는 해당 리뷰 영역(버그·아키텍처 또는 컨벤션·문서)당 리뷰어 한 명을 추가합니다.
- **Model Selection:** 확인된 일반 모델·thinking 조합으로 충분하면 재확인 없이 리뷰합니다. Pi에서는 모델과 thinking을 호출마다 명시하고, 비용 등급과 thinking 모두 부모보다 높이지 않는 것을 기본으로 합니다.
- **Review Results:** 채팅에는 완료 여부와 판정, 남은 필수 지적과 사용자 판단이 필요한 사항만 표시합니다. 리뷰어 응답과 요청 시 저장하는 결과에는 필수·권장 지적만 남깁니다. 저장을 요청하지 않으면 기존 리뷰 파일은 건드리지 않습니다.
- **Functional Flags:**
  - `--heavy`: 이번 리뷰에서 필요한 범위에 모델·thinking 상향 허용
  - `--save`: 저장소 루트의 `.gear/review.md` 맨 위에 상세 결과 추가
  - `--clear`: 저장소 루트의 `.gear/review.md`를 이번 상세 결과로 교체

## 🛠 Getting Started

### 1. Manual Installation

macOS 또는 Linux에서 Python 3.8 이상과 Bash가 필요합니다. 이 저장소를 영구 로컬 경로 `gear/`에 클론하고 그 루트에서 실행하세요. 기존 Cube 설치는 아래 전환 절차를 사용하세요.

```bash
# 설치 전 환경 진단 (기록이 없으면 전체, 있으면 기록된 에이전트만)
bash ./scripts/install.sh --check

# 지정한 에이전트만 진단
bash ./scripts/install.sh --check claude pi

# 기본 설치 (기록된 에이전트, 기록이 없으면 Claude, agy, OpenCode, Pi)
bash ./scripts/install.sh

# 특정 에이전트만 선택 설치
bash ./scripts/install.sh claude agy

# Pi만 선택 설치
bash ./scripts/install.sh pi
```

#### 이 PC의 에이전트 기록

설치에 성공하면 선택한 에이전트를 이 PC의 기록 파일 `~/.config/gear/agents`에 한 줄씩 추가합니다. 인자 없는 기본 설치도 설치한 에이전트를 모두 기록합니다.

- **사용:** 에이전트를 지정하지 않은 설치와 `--check`는 이 기록을 따르고, 기록이 없으면 전체 에이전트를 대상으로 합니다. 명령에 에이전트를 지정하면 기록보다 우선합니다.
- **형식:** 허용 값은 `claude`, `agy`, `opencode`, `pi`입니다. 빈 줄과 `#` 주석은 무시하고, 그 밖의 값이 있으면 오류로 중단합니다. 서비스가 종료된 Gemini CLI용 `gemini`는 `agy`로 바꾸라는 안내와 함께 오류로 처리합니다. 이전에 Gemini를 설치한 PC에 남은 `~/.gemini/policies/gear.toml` 링크는 직접 지우세요.
- **변경:** 더 이상 쓰지 않는 에이전트는 해당 줄을 직접 지우세요. 파일을 지우면 전체 에이전트 대상으로 돌아갑니다. dotfiles 등으로 관리하는 심볼릭 링크도 링크를 유지한 채 갱신합니다.

Skill은 다음 경로에 저장소 디렉터리의 심볼릭 링크로 설치합니다:

- **Claude Code:** `~/.claude/skills/`
- **Antigravity CLI(agy) · OpenCode · Pi:** 공용 `~/.agents/skills/` (agy는 1.5.16부터 이 경로를 읽습니다. `agy changelog`로 확인할 수 있습니다)

Pi는 공용 경로를 자동 인식하므로 `~/.pi/.agents/skills/`나 Pi용 복사본을 만들 필요가 없습니다. 이미 공용 skill이 설치되어 있으면 같은 링크를 재사용합니다. 각 skill의 에이전트별 실행 조건은 해당 `SKILL.md`를 확인하세요.

Pi 단독 설치는 공용 shell alias·skill 링크와 아래 Pi package만 설정하며, Claude 설정·OpenCode 플러그인은 설치하지 않습니다. agy·OpenCode의 구형 개별 skill 경로(`~/.gemini/skills/`, `~/.config/opencode/skills/`)에서는 선택한 에이전트의 정확한 Gear 링크만 정리합니다.

충돌하는 파일·링크는 덮어쓰지 않고 보고합니다. 사용자 정의 Claude 상태줄은 유지하며, 설치 후 진단 결과의 shell 시작 파일을 다시 읽거나 새 터미널을 열어 alias를 적용하세요.

#### Pi packages

Pi를 선택하거나 기본 전체 설치를 실행하려면 **Pi CLI**도 먼저 설치되어 있어야 합니다. Gear는 Pi 본체를 설치하거나 업데이트하지 않습니다. 사전 조건이 충족되지 않으면 shell 설정·skill 링크 변경 전에 중단합니다. Pi가 필요 없다면 다른 에이전트만 명시적으로 선택하세요.

관리 목록은 [`agents/pi/packages.txt`](agents/pi/packages.txt)이며, 현재 `npm:pi-web-access`와 `npm:pi-subagents`를 포함합니다. 빈 줄·`#` 주석과 버전 없는 npm source만 허용합니다. 버전을 고정하지 않으므로 설치 시점이 다르면 기기 간 버전도 다를 수 있습니다.

- **신규/복구:** `pi install <source>`로 개인 환경에 등록·설치합니다.
- **재실행:** 이미 등록·설치된 관리 대상만 `pi update <source>`로 최신화합니다. Pi 시작 시마다 자동 업데이트하지는 않습니다.
- **범위 보호:** 프로젝트 설정에 영향이 없도록 임시 작업 디렉터리에서 실행하고, 별도로 설치한 package는 직접 업데이트·삭제하지 않습니다. 개인 설정 전체를 복사하거나 symlink하지 않습니다.
- **설정 보존:** object 형식의 resource 필터와 다른 개인 설정을 유지합니다. 같은 package의 버전 고정·중복 선언은 덮어쓰지 않고 해당 항목을 건너뛰며 실패로 보고합니다. 잘못된 JSON도 초기화하지 않습니다.
- **실패 처리:** package별 결과·설치 버전을 표시하며, 일부 실패도 종료 코드에 반영합니다. 성공한 단계는 유지하므로 문제 해결 후 재실행할 수 있습니다. `PI_OFFLINE=1` 또는 `true`인 설치는 최신화를 보장할 수 없어 중단합니다.
- **기기별 설정:** `PI_CODING_AGENT_DIR`을 지정하면 그 개인 환경을 사용합니다. 인증 정보·세션·기기별 설정은 저장소에 수집하지 않습니다.
- **실행 중 세션:** 설치 과정은 Pi/Paseo를 재시작하거나 reload하지 않습니다. 갱신한 extension의 적용은 별도로 확인하세요.

Pi 진단은 CLI 존재, 개인 설정의 관리 package 등록 여부, `<agent-dir>/npm/node_modules/`의 package 이름·버전을 로컬에서만 확인합니다. 구형 global npm 설치는 이 관리 경로에 없으면 복구 설치 대상으로 보고합니다. 다운로드·업데이트·extension 로딩·최신 버전 조회는 하지 않으므로, 정상 결과가 실행 호환성이나 최신 버전을 보장하지는 않습니다.

### 2. 기존 Cube 설치 전환

기존 `cube/` 체크아웃과 대화 기록은 그대로 두세요. 새 경로는 영구 로컬 `gear/` 체크아웃이어야 합니다. 실제 전환과 기존 링크 정리는 별도 단계입니다. 각 기기에서 설치·설정을 바꾸는 다른 작업을 중지한 상태로 진행하세요.

```bash
# gear/ 루트에서 실행. 절대 경로는 이 기기에 맞게 지정.
bash ./scripts/install.sh --check
bash ./scripts/install.sh --preview /path/to/cube
bash ./scripts/install.sh --activate /path/to/cube

# 새 세션과 필요한 모든 에이전트에서 Gear 로드를 확인한 뒤에만 실행.
bash ./scripts/install.sh --cleanup /path/to/cube
```

- **미리보기:** 생성·교체할 항목과 정리 전까지 유지할 기존 링크를 보고하며 쓰지 않습니다. 충돌이 있으면 해결 전까지 진행하지 마세요.
- **활성화:** 새 `gear-*` 스킬과 Claude 상태줄 링크를 설치합니다. Gemini CLI 정책은 더 이상 설치하거나 정리하지 않으므로, 남아 있는 `~/.gemini/policies/cube.toml`(Cube)이나 `~/.gemini/policies/gear.toml`(이전 Gear) 링크는 직접 지우세요. 기존 셸 등록은 바로 앞 관리 주석과 source 줄이 정확히 일치하고 그보다 앞에 주석·LF 빈 줄만 있을 때 바꿉니다. 기존 등록 앞의 CRLF 빈 줄은 충돌입니다. 기존 Cube 블록의 주석·source 줄은 CRLF여도 교체할 수 있으며, 새 블록의 두 줄은 LF로 씁니다. 기존 Gear 관리 블록의 두 줄이 생성된 형식과 다르면 파일을 보존합니다. 새 등록은 주석·LF 빈 줄 다음, 첫 실행 명령 자리에 넣습니다. Claude `statusLine`과 OpenCode의 같은 이름 플러그인은 기존 관리 대상이 확인될 때만 교체합니다. 기존 셸·Claude 설정 파일을 교체할 때는 비공개 백업 경로를 출력하고, OpenCode는 이전 링크 대상을 출력합니다. 사용자 파일이나 다른 링크가 새 목적지와 충돌하면 사전 검사에서 중단합니다. 기존 등록 앞에 다른 명령이 있어 별칭 확장 등의 영향을 확인할 수 없으면 파일을 보존합니다. 이 경우 사용자가 직접 백업하고 기존 관리 블록을 확인해 제거한 뒤 미리보기부터 다시 실행하세요. 비공개 백업이나 원본 권한을 보장할 수 없는 파일도 변경하지 않습니다. 도중에 입출력 오류가 나면 완료된 단계는 유지되므로 원인을 해결한 뒤 재실행하세요.
- **실제 검증:** `--check`는 셸 등록을 읽기만 하고 실행하지 않습니다. 정리 전에 `env -u GEAR_ALIASES_FROM "$SHELL" -i`로 해당 변수를 상속하지 않는 검증용 셸을 여세요(macOS Bash는 `.bash_profile`을 읽도록 `-il` 사용). 검증용 셸과 실제 사용하는 셸이 설치기가 보고한 시작 파일을 읽는지 확인하세요. 예를 들어 Zsh의 `ZDOTDIR`이 다른 경로를 가리켜 `.zshrc`가 다르면 정리를 중단하세요. 그 셸에서 `printf '%s\n' "$GEAR_ALIASES_FROM"`이 영구 Gear 체크아웃의 `gear.sh` 절대 경로를 출력하는지 확인하세요. `type geminip` 등으로 실제 쓰는 별칭도 확인하고, 새 에이전트 세션에서 필요한 `gear-*` 스킬을 직접 로드하거나 호출하세요. 출력을 저장하기 전에 `--runtime-check`에서 `No legacy runtime directory`가 출력됐는지 확인하세요. `Manual migration candidate`가 출력되면 성공 코드여도 수동 이전이 필요합니다. 이전할 데이터가 있었다면 `.cube/`가 사라진 것만으로는 충분하지 않습니다. [전환 후 확인](.gear/README.md#기존-런타임-데이터-전환)에 따라 `.gear/`의 존재와 데이터·Git 규칙을 확인하세요. 검증만 하는 경우 별도 테스트 프로젝트에서 저장 명령을 실행해도 됩니다. 새 스킬이 준비된 다음에 개인·업무 지침의 앞으로 사용할 CLI 스킬 호출명을 바꿉니다. 이전 세션의 메시지와 스킬 호출 기록은 수정하지 않습니다.
- **정리:** Gear 링크와 셸 등록을 확인한 후 정확히 기존 체크아웃을 가리키는 관리 링크만 삭제합니다. 단계별로 같은 에이전트 목록을 지정할 수 있고, 생략하면 전체를 처리합니다. `~/.agents/skills`의 기존 링크는 여러 에이전트가 공유하므로, 일부만 선택했더라도 **공유 경로를 쓰는 모든 기존 에이전트가 검증되기 전에는 정리하지 마세요**. 비관리 파일과 링크는 남습니다. 사용자 정의 Claude 상태줄이 이전 링크를 사용하지 않는다고 확인할 수 없으면 해당 링크만 남겨 보고합니다.
- **원복:** 정리 전에는 출력된 OpenCode 이전 링크 대상과 셸·Claude 백업을 사용하세요. 백업은 이전 내용만 담고 있습니다. 백업 파일을 현재 파일 위로 이동하지 말고, 현재 파일의 권한·ACL을 유지하면서 내용만 복원하세요. 사용자 편집이 있었다면 이번 전환에서 바뀐 항목만 복원하세요. 기존 Cube 블록을 수동으로 제거했다면 활성화 백업에는 그 블록이 없습니다. 이번에 추가한 Gear 주석과 source 줄을 제거하고, 제거 전 수동 백업의 Cube 블록만 원래 위치에 복원하세요. 시작 파일을 새로 만들었다면 이번에 추가된 Gear 주석과 source 줄만 확인해 제거하세요. 새 Gear 링크는 남으므로 이전 상태로 완전히 돌아가려면 이번에 생성한 링크만 확인해 직접 제거해야 합니다. 정리 후 이미 삭제한 Cube 링크도 자동 복구되지 않습니다. 원복 후에는 수정했던 파일 내용과 관련 링크의 이전 대상을 먼저 확인하세요. 그다음 평소와 같은 방식으로 새 셸을 열어 전환 전 동작이 복원됐는지 확인하세요. 별도 `ZDOTDIR` 등으로 그 셸이 수정했던 파일을 원래부터 읽지 않았다면 파일 복원 여부와 실제 셸 동작을 따로 판정하세요. 전환 절차는 저장소, 세션 기록, Pi 패키지 설정을 변경하지 않습니다. Pi 패키지 복구·갱신이 필요한 경우에만 일반 Pi 설치를 별도로 진행하세요.
- **프로젝트 데이터:** [런타임 데이터 전환](.gear/README.md#기존-런타임-데이터-전환)을 프로젝트별로 확인하세요. cmux 사용자 지정 저장 경로는 `CUBE_CMUX_SAVE_DIR` 대신 `GEAR_CMUX_SAVE_DIR`에 지정하세요. 빈 값은 경로로 사용하지 않습니다. 기본 `~/Desktop`을 쓰려면 두 변수를 모두 해제하세요.

### 🤖 3. For AI Agents (Setup Instruction)

AI 에이전트는 사용자가 "Gear 환경을 세팅해줘"라고 요청하면 다음 단계를 따르세요:

1. **Agent Selection:** 어떤 에이전트(Claude, agy, OpenCode, Pi)를 설정할지 사용자에게 확인합니다.
2. **Diagnosis:** 먼저 `bash ./scripts/install.sh --check`를 실행합니다. Python 3.8 이상과 기존 설치 여부를 확인합니다. 일반 설치에 Pi가 포함되면 Pi CLI와 관리 package 설치·최신화도 확인합니다.
3. **Execution:** 신규 설치는 `bash ./scripts/install.sh <agents>`를 실행합니다. 기존 Cube 설치에는 승인된 범위에서 위의 명시적 전환 절차를 사용합니다. 전환 명령은 Pi package를 갱신하지 않습니다.
4. **Verification:** 실행 결과와 심볼릭 링크, Pi 관리 package의 로컬 설치 상태를 확인합니다. 실제 extension 로딩 검증과 로컬 진단 결과를 구분하여 보고합니다.

---

## 📚 References

- [Antigravity CLI Documentation](https://antigravity.google/docs/)
- [Claude Code Documentation](https://code.claude.com/docs/)
- [Pi Skills Documentation](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/skills.md)
- [Pi Packages Documentation](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/packages.md)
- [Pi Package Commands](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/cli.md#package-commands)
