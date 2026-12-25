# Security Policy

Blinky is an early-stage open-source project. We take reports of security issues seriously and appreciate responsible disclosure.

## Reporting a vulnerability

**Please do not disclose suspected vulnerabilities in public GitHub issues, discussions, or pull requests.**

Use GitHub's private vulnerability reporting feature for this repository:

1. Open the repository's **Security** tab.
2. Select **Report a vulnerability** (if private vulnerability reporting is enabled).
3. Include clear reproduction steps, the affected version or commit, and the potential impact.

If private vulnerability reporting is not available, contact the repository maintainers privately through the contact method listed on the GitHub organization profile. Do not post exploit details publicly while seeking a contact.

Please do not include real customer data, credentials, access tokens, or other secrets in a report. Use synthetic test data wherever possible.

## What to include

- A concise description of the issue and its impact.
- Steps to reproduce, including relevant configuration.
- A proof of concept where safe and practical.
- Any suggested mitigation, if known.

## Scope and priorities

Examples of issues we want to hear about include:

- Authentication, authorization, or tenant-isolation bypasses.
- Exposure of uploaded documents, prompts, conversations, or secrets.
- Unsafe file parsing, path traversal, or arbitrary file access.
- Server-side request forgery or unsafe outbound connections.
- Injection or prompt-injection paths that cross security boundaries.
- Unsafe integration behavior that causes unintended external side effects.
- Dependency or build-chain vulnerabilities that materially affect users.

## Response

The maintainers will acknowledge reports as soon as reasonably practical, investigate the issue, and coordinate remediation and disclosure with the reporter. We cannot guarantee a particular response or fix timeline while the project is in early development.

Please act in good faith, avoid privacy violations and service disruption, and give maintainers a reasonable opportunity to investigate and address a report before public disclosure.
