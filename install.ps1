#Requires -Version 7.0
<#
.SYNOPSIS
    Installs Corporate Coding Skills for Claude Code, OpenAI Codex and Gemini CLI on Windows, macOS or Linux.
.DESCRIPTION
    Copies (or symlinks) the ccs-* skills into the user-level skill folders of each agent, or into a
    project repository. Project installs also create AGENTS.md, CLAUDE.md and GEMINI.md when absent.
.PARAMETER Target
    One or more of: Claude, Codex, Gemini, All. Default: All.
.PARAMETER ProjectPath
    Install into a repository instead of (or in addition to) the user folders.
.PARAMETER Link
    Create symbolic links instead of copies.
.PARAMETER Only
    Names of specific skills to install.
.PARAMETER Uninstall
    Remove installed ccs-* skills from the selected targets.
.EXAMPLE
    ./install.ps1 -Target Claude,Codex
.EXAMPLE
    ./install.ps1 -ProjectPath C:\src\billing-api -WhatIf
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [ValidateSet('Claude', 'Codex', 'Gemini', 'All')]
    [string[]] $Target = @(),

    [string] $ProjectPath,

    [switch] $Link,

    [string[]] $Only,

    [switch] $Uninstall
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repoDir = $PSScriptRoot
$skillsSrc = Join-Path $repoDir 'skills'
if (-not (Test-Path -LiteralPath $skillsSrc -PathType Container)) {
    throw "skills directory not found at $skillsSrc"
}

if ($Target.Count -eq 0 -and -not $ProjectPath) { $Target = @('All') }
$homeDir = [Environment]::GetFolderPath('UserProfile')

function Get-SelectedSkill {
    $all = Get-ChildItem -LiteralPath $skillsSrc -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'SKILL.md') }
    if ($Only) {
        foreach ($name in $Only) {
            if (-not ($all.Name -contains $name)) { throw "unknown skill: $name" }
        }
        return $all | Where-Object { $Only -contains $_.Name }
    }
    return $all
}

function Install-SkillSet {
    param([Parameter(Mandatory)] [string] $Destination)
    if ($PSCmdlet.ShouldProcess($Destination, 'Install skills')) {
        New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    }
    $count = 0
    foreach ($skill in Get-SelectedSkill) {
        $dest = Join-Path $Destination $skill.Name
        if ($PSCmdlet.ShouldProcess($dest, 'Install skill')) {
            if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force }
            if ($Link) {
                New-Item -ItemType SymbolicLink -Path $dest -Target $skill.FullName | Out-Null
            }
            else {
                Copy-Item -LiteralPath $skill.FullName -Destination $dest -Recurse
            }
        }
        $count++
    }
    Write-Information "installed $count skills into $Destination" -InformationAction Continue
}

function Uninstall-SkillSet {
    param([Parameter(Mandatory)] [string] $Destination)
    if (-not (Test-Path -LiteralPath $Destination)) { return }
    $items = Get-ChildItem -LiteralPath $Destination -Filter 'ccs-*'
    foreach ($item in $items) {
        if ($PSCmdlet.ShouldProcess($item.FullName, 'Remove skill')) {
            Remove-Item -LiteralPath $item.FullName -Recurse -Force
        }
    }
    Write-Information "removed $($items.Count) skills from $Destination" -InformationAction Continue
}

function Invoke-Target {
    param([Parameter(Mandatory)] [string] $Destination)
    if ($Uninstall) { Uninstall-SkillSet -Destination $Destination } else { Install-SkillSet -Destination $Destination }
}

$doClaude = $Target -contains 'Claude' -or $Target -contains 'All'
$doAgents = $Target -contains 'Codex' -or $Target -contains 'Gemini' -or $Target -contains 'All'

if ($doClaude) { Invoke-Target -Destination (Join-Path $homeDir '.claude/skills') }
if ($doAgents) { Invoke-Target -Destination (Join-Path $homeDir '.agents/skills') }

if ($ProjectPath) {
    if (-not (Test-Path -LiteralPath $ProjectPath -PathType Container)) { throw "project directory does not exist: $ProjectPath" }
    $project = (Resolve-Path -LiteralPath $ProjectPath).Path
    Invoke-Target -Destination (Join-Path $project '.claude/skills')
    Invoke-Target -Destination (Join-Path $project '.agents/skills')
    if (-not $Uninstall) {
        $files = @{
            'AGENTS.md' = Join-Path $repoDir 'context/STANDARDS.md'
            'CLAUDE.md' = Join-Path $repoDir 'templates/CLAUDE.md'
            'GEMINI.md' = Join-Path $repoDir 'templates/GEMINI.md'
        }
        foreach ($entry in $files.GetEnumerator()) {
            $dest = Join-Path $project $entry.Key
            if (Test-Path -LiteralPath $dest) {
                Write-Information "kept existing $dest" -InformationAction Continue
            }
            elseif ($PSCmdlet.ShouldProcess($dest, 'Create file')) {
                Copy-Item -LiteralPath $entry.Value -Destination $dest
                Write-Information "created $dest" -InformationAction Continue
            }
        }
    }
}

Write-Information 'done. Restart your agent (or run /skills reload in Gemini CLI) to pick up changes.' -InformationAction Continue
