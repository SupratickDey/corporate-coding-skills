# Standards and Sources

The skills in this repository are original text that distils the public standards and open-source practices below. Consult the originals for authoritative detail.

## Agent skill design

- Agent Skills open format: https://agentskills.io
- Anthropic skills: https://github.com/anthropics/skills
- Claude Code skills and plugins: https://code.claude.com/docs/en/skills and https://code.claude.com/docs/en/plugins-reference
- OpenAI Codex skills: https://developers.openai.com/codex/skills
- Gemini CLI skills and extensions: https://geminicli.com/docs/cli/skills/ and https://geminicli.com/docs/extensions/reference
- obra/superpowers, MIT License (workflow skills: planning, TDD, systematic debugging, verification; the subagent-driven-development, dispatching-parallel-agents and using-git-worktrees skills informed `ccs-subagent-driven-development`, and the receiving-code-review and requesting-code-review skills informed `ccs-review-feedback` and `ccs-code-review`, reviewed at commit 522986d): https://github.com/obra/superpowers
- Claude Code subagents (frontmatter fields, nested spawning, `isolation: worktree`, `maxTurns`, models): https://code.claude.com/docs/en/sub-agents
- Claude Code skills (listing budget, description cap, skill content after compaction): https://code.claude.com/docs/en/skills
- Token-saving and code-intelligence tools reviewed for `ccs-token-efficiency`: Tokenade (https://tokenade.net), codegraph (https://github.com/colbymchenry/codegraph), code-review-graph (https://github.com/tirth8205/code-review-graph), Serena (https://github.com/oraios/serena), tokensave (https://crates.io/crates/tokensave), claude-context (https://github.com/zilliztech/claude-context)
- Karpathy-inspired coding guidelines (think before coding, simplicity, surgical changes, goal-driven execution): https://github.com/forrestchang/andrej-karpathy-skills
- addyosmani/agent-skills (production engineering skills, anti-rationalization tables): https://github.com/addyosmani/agent-skills
- mattpocock/skills: https://github.com/mattpocock/skills
- trailofbits/skills (security-focused skills): https://github.com/trailofbits/skills

## Language and framework style

- Python: PEP 8 https://peps.python.org/pep-0008/, PEP 20, Ruff https://docs.astral.sh/ruff/, mypy https://mypy.readthedocs.io
- Go: Effective Go https://go.dev/doc/effective_go, Go Code Review Comments https://go.dev/wiki/CodeReviewComments, Google Go Style https://google.github.io/styleguide/go/, Uber Go Style Guide https://github.com/uber-go/guide
- TypeScript and JavaScript: TypeScript handbook https://www.typescriptlang.org/docs/, typescript-eslint https://typescript-eslint.io, Node.js best practices https://github.com/goldbergyoni/nodebestpractices
- React: https://react.dev/learn, Next.js https://nextjs.org/docs
- HTML and CSS: WHATWG HTML https://html.spec.whatwg.org, MDN https://developer.mozilla.org, WAI-ARIA Authoring Practices https://www.w3.org/WAI/ARIA/apg/
- Java: Google Java Style https://google.github.io/styleguide/javaguide.html, Effective Java (Bloch), Spring Boot reference https://docs.spring.io/spring-boot/
- Kotlin: Kotlin coding conventions https://kotlinlang.org/docs/coding-conventions.html, Android Kotlin style https://developer.android.com/kotlin/style-guide
- C#: .NET coding conventions https://learn.microsoft.com/dotnet/csharp/fundamentals/coding-style/coding-conventions, Framework Design Guidelines https://learn.microsoft.com/dotnet/standard/design-guidelines/
- Rattle and AnTT: official repository, guide, reference, threat model and skills (commit 3237c149, Apache-2.0) https://github.com/anthropics/rattle
- Blood: official repository, guide, security policy and bundled skill (release 0.0.27, commit 635fdfc3; guide text read at commit 5724a54d; MIT) https://github.com/anomalyco/blood
- Rust: Rust API Guidelines https://rust-lang.github.io/api-guidelines/, Clippy https://doc.rust-lang.org/clippy/
- C: SEI CERT C Coding Standard https://wiki.sei.cmu.edu/confluence/display/c, MISRA C https://misra.org.uk
- C++: C++ Core Guidelines https://isocpp.github.io/CppCoreGuidelines/
- PHP: PHP-FIG PSR and PER https://www.php-fig.org, PHP The Right Way https://phptherightway.com
- Ruby: Ruby Style Guide https://rubystyle.guide, Rails Style Guide https://rails.rubystyle.guide
- Swift: Swift API Design Guidelines https://www.swift.org/documentation/api-design-guidelines/
- Dart and Flutter: Effective Dart https://dart.dev/effective-dart, Flutter architecture guide https://docs.flutter.dev/app-architecture
- Scala: Scala style guide https://docs.scala-lang.org/style/
- Elixir: Elixir docs and library guidelines https://hexdocs.pm/elixir/library-guidelines.html, Credo https://hexdocs.pm/credo
- R: tidyverse style guide https://style.tidyverse.org, R Packages https://r-pkgs.org
- Shell: Google Shell Style Guide https://google.github.io/styleguide/shellguide.html, ShellCheck https://www.shellcheck.net
- PowerShell: approved verbs https://learn.microsoft.com/powershell/scripting/developer/cmdlet/approved-verbs-for-windows-powershell-commands, PSScriptAnalyzer
- Terraform: Terraform style guide https://developer.hashicorp.com/terraform/language/style, OpenTofu https://opentofu.org/docs/

## Data platforms

- BigQuery best practices https://cloud.google.com/bigquery/docs/best-practices-performance-overview and Dataform https://cloud.google.com/dataform/docs
- Snowflake documentation https://docs.snowflake.com
- ClickHouse best practices https://clickhouse.com/docs/best-practices
- dbt best practice guides https://docs.getdbt.com/best-practices
- SQLFluff https://docs.sqlfluff.com

## Documents and visual design

- WCAG 2.2 https://www.w3.org/TR/WCAG22/ (contrast: success criteria 1.4.3 and 1.4.11)
- Microsoft: make your PowerPoint presentations accessible https://support.microsoft.com/office/6f7772b2-2f33-4bd2-8ca7-dae3b2b3ef25
- python-pptx https://python-pptx.readthedocs.io, python-docx https://python-docx.readthedocs.io, openpyxl https://openpyxl.readthedocs.io, matplotlib https://matplotlib.org/stable/
- OKLab colour space https://bottosson.github.io/posts/oklab/; Machado, Oliveira and Fernandes (2009), A Physiologically-based Model for Simulation of Color Vision Deficiency
- Awesome Claude Skills https://github.com/ComposioHQ/awesome-claude-skills (scope and the idea of a shared theme catalogue). Its docx, pptx, xlsx and pdf skills have a licence that forbids copies and derivative works, so nothing was taken from them; themes, scripts and text here are original.

## Security and compliance

- OWASP Top 10 https://owasp.org/Top10/, API Security Top 10 https://owasp.org/API-Security/, Top 10 for LLM Applications https://genai.owasp.org, ASVS https://owasp.org/www-project-application-security-verification-standard/, SAMM https://owaspsamm.org, Cheat Sheet Series https://cheatsheetseries.owasp.org
- NIST SP 800-218 Secure Software Development Framework https://csrc.nist.gov/pubs/sp/800/218/final
- NIST Cybersecurity Framework 2.0 https://www.nist.gov/cyberframework
- NIST AI Risk Management Framework https://www.nist.gov/itl/ai-risk-management-framework
- ISO/IEC 27001 and 27002 https://www.iso.org/standard/27001
- AICPA SOC 2 Trust Services Criteria https://www.aicpa-cima.com
- PCI DSS 4.0.1 https://www.pcisecuritystandards.org
- SLSA https://slsa.dev
- CIS Benchmarks and Controls https://www.cisecurity.org
- GDPR https://gdpr-info.eu, India DPDP Act 2023 https://www.meity.gov.in, CCPA https://oag.ca.gov/privacy/ccpa, HIPAA https://www.hhs.gov/hipaa
- FIRST CVSS https://www.first.org/cvss/, EPSS https://www.first.org/epss/, CISA KEV https://www.cisa.gov/known-exploited-vulnerabilities-catalog

## Engineering practice and architecture

- Conventional Commits https://www.conventionalcommits.org
- Semantic Versioning https://semver.org
- Keep a Changelog https://keepachangelog.com
- RFC 9457 Problem Details https://www.rfc-editor.org/rfc/rfc9457
- Google API Improvement Proposals https://google.aip.dev
- CloudEvents https://cloudevents.io
- OpenTelemetry https://opentelemetry.io
- Google SRE books https://sre.google/books/
- AWS Well-Architected https://aws.amazon.com/architecture/well-architected/, Google Cloud Architecture Framework https://cloud.google.com/architecture/framework, Azure Well-Architected https://learn.microsoft.com/azure/well-architected/
- The Twelve-Factor App https://12factor.net
- ISO/IEC 25010 product quality model https://iso25000.com/index.php/en/iso-25000-standards/iso-25010
- ISO/IEC/IEEE 29119 software testing https://www.iso.org/standard/81291.html
- WCAG 2.2 https://www.w3.org/TR/WCAG22/
- ITIL 4 https://www.axelos.com/certifications/itil-service-management
- DORA research https://dora.dev
- Martin Fowler, Refactoring (2nd ed.) and articles on strangler fig and branch by abstraction https://martinfowler.com
- Michael Feathers, Working Effectively with Legacy Code
- Eric Evans, Domain-Driven Design; Sam Newman, Building Microservices
- Chris Richardson, microservice patterns (saga, outbox) https://microservices.io
- Backstage software catalog https://backstage.io, OpenLineage https://openlineage.io
