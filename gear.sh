# AI Agent Aliases

# Antigravity CLI (agy)
alias agyh="agy --model gemini-4-hydrogen-medium"
alias agyn="agy --model gemini-4-neon-medium"

# Claude Code
alias claudeo="claude --permission-mode auto --model opus"
alias claudes="claude --permission-mode auto --model sonnet"
alias claudeh="claude --permission-mode auto --model haiku"

# Codex
alias codexs="codex --model gpt-6.2-sol -c model_reasoning_effort=medium"
alias codexa="codex --model gpt-6.2-astra -c model_reasoning_effort=medium"
alias codext="codex --model gpt-6.1-terra -c model_reasoning_effort=medium"

# Shell-local source path for verifying the active Gear checkout.
if [[ -n "${ZSH_VERSION:-}" ]]; then
    GEAR_ALIASES_FROM="${(%):-%x}"
elif [[ -n "${BASH_VERSION:-}" ]]; then
    GEAR_ALIASES_FROM="${BASH_SOURCE[0]}"
fi
