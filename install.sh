#!/usr/bin/env bash
#
# install.sh - Install Corporate Coding Skills for Claude Code, OpenAI Codex and Gemini CLI.
#
# Usage:
#   ./install.sh [--claude] [--codex] [--gemini] [--all] [--project DIR] [--link] [--only a,b] [--uninstall] [--dry-run]
#
# Targets:
#   --claude        User scope for Claude Code:        ~/.claude/skills/ and ~/.claude/agents/
#   --codex         User scope for Codex CLI:          ~/.agents/skills/   (also read by Gemini CLI)
#   --gemini        User scope for Gemini CLI:         ~/.agents/skills/   (alias of --codex location)
#   --all           All of the above (default when no target is given)
#   --project DIR   Repository scope: DIR/.claude/skills, DIR/.claude/agents and DIR/.agents/skills, plus AGENTS.md,
#                   CLAUDE.md and GEMINI.md if they do not already exist
#
# Options:
#   --link          Symlink skills instead of copying (stays in sync with this checkout)
#   --only LIST     Comma-separated skill names to install (default: all)
#   --uninstall     Remove previously installed ccs-* skills and agents from the selected targets
#   --dry-run       Print actions without changing anything
#   -h, --help      Show this help

set -Eeuo pipefail

REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly REPO_DIR
readonly SKILLS_SRC="${REPO_DIR}/skills"
readonly AGENTS_SRC="${REPO_DIR}/agents"

log() { printf '%s\n' "$*" >&2; }
die() { log "error: $*"; exit 1; }

usage() { sed -n '3,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

want_claude=false
want_agents=false
project_dir=""
mode="copy"
only=""
uninstall=false
dry_run=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --claude) want_claude=true ;;
    --codex | --gemini) want_agents=true ;;
    --all) want_claude=true; want_agents=true ;;
    --project) [[ $# -ge 2 ]] || die "--project needs a directory"; project_dir="$2"; shift ;;
    --link) mode="link" ;;
    --only) [[ $# -ge 2 ]] || die "--only needs a list"; only="$2"; shift ;;
    --uninstall) uninstall=true ;;
    --dry-run) dry_run=true ;;
    -h | --help) usage; exit 0 ;;
    *) usage; die "unknown option: $1" ;;
  esac
  shift
done

if [[ "${want_claude}" == false && "${want_agents}" == false && -z "${project_dir}" ]]; then
  want_claude=true
  want_agents=true
fi

run() {
  if [[ "${dry_run}" == true ]]; then
    log "[dry-run] $*"
  else
    "$@"
  fi
}

selected_skills() {
  local name
  if [[ -n "${only}" ]]; then
    IFS=',' read -r -a names <<<"${only}"
    for name in "${names[@]}"; do
      [[ -f "${SKILLS_SRC}/${name}/SKILL.md" ]] || die "unknown skill: ${name}"
      printf '%s\n' "${name}"
    done
  else
    for dir in "${SKILLS_SRC}"/*/; do
      name="$(basename -- "${dir}")"
      [[ -f "${dir}SKILL.md" ]] && printf '%s\n' "${name}"
    done
  fi
}

install_into() {
  local dest="$1" name count=0
  run mkdir -p -- "${dest}"
  while IFS= read -r name; do
    local target="${dest}/${name}"
    if [[ -e "${target}" || -L "${target}" ]]; then
      run rm -rf -- "${target}"
    fi
    if [[ "${mode}" == "link" ]]; then
      run ln -s -- "${SKILLS_SRC}/${name}" "${target}"
    else
      run cp -R -- "${SKILLS_SRC}/${name}" "${target}"
    fi
    count=$((count + 1))
  done < <(selected_skills)
  log "installed ${count} skills into ${dest} (${mode})"
}

uninstall_from() {
  local dest="$1" target count=0
  [[ -d "${dest}" ]] || return 0
  for target in "${dest}"/ccs-*; do
    [[ -e "${target}" || -L "${target}" ]] || continue
    run rm -rf -- "${target}"
    count=$((count + 1))
  done
  log "removed ${count} skills from ${dest}"
}

write_if_absent() {
  local src="$1" dest="$2"
  if [[ -e "${dest}" ]]; then
    log "kept existing ${dest}"
  else
    run cp -- "${src}" "${dest}"
    log "created ${dest}"
  fi
}

apply() {
  local dest="$1"
  if [[ "${uninstall}" == true ]]; then uninstall_from "${dest}"; else install_into "${dest}"; fi
}

# Claude Code subagents (agents/*.md). Codex and Gemini CLI use the skills only.
apply_agents() {
  local dest="$1" file count=0
  [[ -d "${AGENTS_SRC}" ]] || return 0
  if [[ "${uninstall}" == true ]]; then
    [[ -d "${dest}" ]] || return 0
    for file in "${dest}"/ccs-*.md; do
      [[ -e "${file}" || -L "${file}" ]] || continue
      run rm -f -- "${file}"
      count=$((count + 1))
    done
    log "removed ${count} agents from ${dest}"
    return 0
  fi
  run mkdir -p -- "${dest}"
  for file in "${AGENTS_SRC}"/ccs-*.md; do
    [[ -f "${file}" ]] || continue
    if [[ "${mode}" == "link" ]]; then
      run ln -sfn -- "${file}" "${dest}/$(basename -- "${file}")"
    else
      run cp -- "${file}" "${dest}/"
    fi
    count=$((count + 1))
  done
  log "installed ${count} agents into ${dest} (${mode})"
}

[[ -d "${SKILLS_SRC}" ]] || die "skills directory not found at ${SKILLS_SRC}"

if [[ "${want_claude}" == true ]]; then
  apply "${HOME}/.claude/skills"
  apply_agents "${HOME}/.claude/agents"
fi
if [[ "${want_agents}" == true ]]; then
  apply "${HOME}/.agents/skills"
fi
if [[ -n "${project_dir}" ]]; then
  [[ -d "${project_dir}" ]] || die "project directory does not exist: ${project_dir}"
  project_dir="$(cd -- "${project_dir}" && pwd)"
  apply "${project_dir}/.claude/skills"
  apply_agents "${project_dir}/.claude/agents"
  apply "${project_dir}/.agents/skills"
  if [[ "${uninstall}" == false ]]; then
    write_if_absent "${REPO_DIR}/context/STANDARDS.md" "${project_dir}/AGENTS.md"
    write_if_absent "${REPO_DIR}/templates/CLAUDE.md" "${project_dir}/CLAUDE.md"
    write_if_absent "${REPO_DIR}/templates/GEMINI.md" "${project_dir}/GEMINI.md"
  fi
fi

log "done. Restart your agent (or run /skills reload in Gemini CLI) to pick up changes."
