---
name: ccs-powershell
description: PowerShell 7+ standard - Verb-Noun advanced functions, strict mode, error handling, PSScriptAnalyzer, Pester. Use when writing or reviewing PowerShell.
---

# PowerShell Standard

PowerShell is object-oriented automation. Write advanced functions that behave like built-in cmdlets: discoverable, pipeline-friendly, safe by default.

## Baseline

| Concern | Standard |
| --- | --- |
| Version | PowerShell 7.6 LTS or later (`#Requires -Version 7.6`; 7.4 LTS and 7.5 went out of support 2026-11-10); Windows PowerShell 5.1 only for legacy modules that require it |
| Lint | PSScriptAnalyzer (pin the version, 1.25.0 as of 2026-03) with zero warnings; custom settings file committed |
| Format | Invoke-Formatter or VS Code PowerShell extension formatting (OTBS brace style), 4-space indent |
| Tests | Pester 6 for new suites (5.x only for suites not yet migrated; 6 needs Windows PowerShell 5.1 or 7.4+); pin the exact version in CI (`Install-Module -Name Pester -RequiredVersion 6.3.0` or `Install-PSResource -Name Pester -Version 6.3.0`) |
| Packaging | Modules (`.psm1` + `.psd1` manifest) for reusable code; publish to an internal repository |
| Secrets | `Microsoft.PowerShell.SecretManagement` with a vault (Azure Key Vault, SecretStore) |

## Naming

- Functions: `Verb-Noun` with **approved verbs** (`Get-Verb`), singular nouns, `PascalCase`, module prefix on nouns to avoid collisions: `Get-AcmeInvoice`, `New-AcmeUser`, `Remove-AcmeStaleBackup`.
- Parameters `PascalCase`, consistent with built-in cmdlets (`-Path`, `-Name`, `-Force`, `-Credential`).
- Variables `camelCase` for locals, `PascalCase` for parameters and script-scope constants.
- No aliases in scripts and modules (`Get-ChildItem`, not `gci`/`ls`); full parameter names, no positional ambiguity.

## Advanced function template

```powershell
#Requires -Version 7.6
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Remove-AcmeStaleBackup {
    <#
    .SYNOPSIS
        Removes backup files older than a retention period.
    .DESCRIPTION
        Finds files matching *.bak under Path older than RetentionDays and removes them.
        Supports -WhatIf and -Confirm.
    .PARAMETER Path
        Root directory containing backups.
    .PARAMETER RetentionDays
        Files older than this many days are removed.
    .EXAMPLE
        Remove-AcmeStaleBackup -Path D:\Backups -RetentionDays 30 -WhatIf
    #>
    [CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
    [OutputType([pscustomobject])]
    param(
        [Parameter(Mandatory, ValueFromPipelineByPropertyName)]
        [ValidateScript({ Test-Path -LiteralPath $_ -PathType Container })]
        [string] $Path,

        [ValidateRange(1, 3650)]
        [int] $RetentionDays = 30
    )

    process {
        $cutoff = (Get-Date).ToUniversalTime().AddDays(-$RetentionDays)
        Get-ChildItem -LiteralPath $Path -Filter '*.bak' -File -Recurse |
            Where-Object { $_.LastWriteTimeUtc -lt $cutoff } |
            ForEach-Object {
                $file = $_   # inside catch, $_ becomes the error record
                if ($PSCmdlet.ShouldProcess($file.FullName, 'Remove backup')) {
                    try {
                        Remove-Item -LiteralPath $file.FullName -ErrorAction Stop
                        [pscustomobject]@{ Path = $file.FullName; Removed = $true; Error = $null }
                    }
                    catch {
                        Write-Error -Message "Failed to remove $($file.FullName): $($_.Exception.Message)" -ErrorAction Continue
                        [pscustomobject]@{ Path = $file.FullName; Removed = $false; Error = $_.Exception.Message }
                    }
                }
            }
    }
}
```

## Rules

- `[CmdletBinding()]` on every function; comment-based help (`.SYNOPSIS`, `.DESCRIPTION`, `.PARAMETER`, `.EXAMPLE`).
- Strong typing and validation attributes on parameters (`[ValidateNotNullOrEmpty()]`, `[ValidateSet()]`, `[ValidatePattern()]`, `[ValidateRange()]`).
- `SupportsShouldProcess` for anything that changes state, so `-WhatIf` and `-Confirm` work; `ConfirmImpact = 'High'` for destructive actions.
- Output **objects**, not formatted text: `[pscustomobject]` or classes; never `Write-Host` for data (it bypasses the pipeline). Use `Write-Verbose`, `Write-Debug`, `Write-Warning`, `Write-Information` for messages.
- Do not use `return` to emit pipeline output from the middle of loops unintentionally; be explicit about what is output; suppress unwanted output with `$null = ...`.
- Use `-LiteralPath` for user-supplied paths (no wildcard interpretation).
- `Set-StrictMode -Version Latest` in scripts and modules.

## Error handling

- `$ErrorActionPreference = 'Stop'` at script scope (or `-ErrorAction Stop` on individual calls) so non-terminating errors can be caught.
- `try { } catch [SpecificException] { } finally { }`; catch specific exception types first; rethrow with `throw` to preserve the error record.
- Use `$PSCmdlet.ThrowTerminatingError()` in advanced functions for terminating errors with proper error records; `Write-Error` for non-terminating errors the caller may continue past.
- Check `$LASTEXITCODE` after calling native executables (they do not throw); set `$PSNativeCommandUseErrorActionPreference = $true` (PowerShell 7.4+, default `$false`) so a non-zero exit follows `$ErrorActionPreference`; turn it off locally for tools such as robocopy whose non-zero codes are not errors.
- Never empty `catch {}` blocks.

## Modules

- One module per domain; public functions in `Public/`, private in `Private/`, dot-sourced by the `.psm1`; explicit `FunctionsToExport` in the manifest (no wildcards).
- Manifest with version, author, `RequiredModules` with versions, `CompatiblePSEditions`, `PowerShellVersion`.
- Semantic versioning; publish via pipeline to an internal feed (Azure Artifacts, Nexus, PSResourceGet repository).
- Pin dependency versions with `#Requires -Modules @{ ModuleName = 'Az.Accounts'; RequiredVersion = '3.0.0' }` (`ModuleVersion` is only a minimum) or `RequiredModules`.

## Secrets and credentials

- Never hardcode passwords, keys or connection strings; never `ConvertTo-SecureString -AsPlainText` with literal secrets in scripts.
- Retrieve secrets at runtime with `Get-Secret` (SecretManagement) or managed identities (`Connect-AzAccount -Identity`), certificate-based app authentication for Microsoft Graph, or workload identity federation in CI.
- `PSCredential` parameters (`[System.Management.Automation.Credential()]`) for interactive credentials.
- Do not log secrets or full objects that may contain tokens; avoid `Start-Transcript` when secrets are in scope.

## Security

- Execution policy `RemoteSigned` or `AllSigned` on servers; sign production scripts and modules with a code-signing certificate.
- Avoid `Invoke-Expression` (equivalent to `eval`); build commands with splatting (`& $exe @arguments`).
- Validate all input; use `-LiteralPath`; quote and escape when constructing filters for AD/LDAP or Graph queries (prefer parameterized cmdlet filters).
- Remoting over WinRM HTTPS or SSH; Just Enough Administration (JEA) endpoints for delegated admin tasks; constrained language mode where applicable.
- Script Block Logging and transcription enabled on servers per security policy.

## Logging

- Structured output objects for results; `Write-Verbose` for progress; for scheduled automation, write JSON lines logs (`ConvertTo-Json -Compress`) with timestamp, level, action and target, excluding sensitive data.

## Testing

- Pester tests (`Describe`, `Context`, `It`, `BeforeAll`, `Mock`) for every public function; mock external cmdlets (`Mock Remove-Item`), use `TestDrive:` for file operations, assert `Should -Invoke` for side effects (`Assert-MockCalled` is removed in Pester 6). In Pester 6 each test file must be self-contained, a `Mock` with no matching `-ParameterFilter` no longer calls the real command, and duplicate `BeforeAll` blocks in one block throw.
- Run PSScriptAnalyzer and Pester in CI on Windows and Linux if cross-platform.

```powershell
Describe 'Remove-AcmeStaleBackup' {
    BeforeAll { . $PSScriptRoot/../Public/Remove-AcmeStaleBackup.ps1 }
    It 'does not delete anything with -WhatIf' {
        $old = New-Item -Path TestDrive:/old.bak -ItemType File
        $old.LastWriteTimeUtc = (Get-Date).ToUniversalTime().AddDays(-60)
        Remove-AcmeStaleBackup -Path TestDrive:/ -RetentionDays 30 -WhatIf
        Test-Path TestDrive:/old.bak | Should -BeTrue
    }
}
```

## Review checklist

- [ ] Approved Verb-Noun names with prefix; no aliases; full parameter names.
- [ ] `CmdletBinding`, help, typed and validated parameters; `ShouldProcess` for changes.
- [ ] Objects output, not formatted text; no `Write-Host` for data.
- [ ] Strict mode, `ErrorActionPreference = 'Stop'`, specific catches, native exit codes checked.
- [ ] Secrets from SecretManagement or managed identity; no `Invoke-Expression`.
- [ ] PSScriptAnalyzer clean; Pester tests pass.

## Common rationalizations

| Excuse | Reality |
| --- | --- |
| "`Write-Host` shows the result nicely." | It cannot be piped, captured or tested. Output objects and let formatting happen at the end. |
| "Aliases are faster to type." | Scripts are read more than typed, and aliases differ across platforms. Use full names. |
| "The password is only in this internal script." | Scripts get copied, shared and committed. Use a vault or managed identity. |
