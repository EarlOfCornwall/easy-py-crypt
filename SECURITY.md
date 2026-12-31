# Security Policy

## About this project

easy-py-crypt implements **classical ciphers and cryptanalysis for education, history, and
puzzles**. Classical ciphers are not secure and must not be used to protect real secrets, passwords,
or personal data. For real security requirements, use modern authenticated encryption (for example
AES-GCM or XChaCha20-Poly1305) from a maintained cryptography library.

The project does take the security of its own code seriously — for example, file helpers are
designed never to overwrite a loaded source file and to avoid path races/accidental data loss.

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | Yes |
| < 0.1 | No |

## Reporting a vulnerability

If you find a security issue in this project (for example a way to overwrite a source file despite
the safety guarantees, a denial-of-service issue in analysis code, or a packaging/supply-chain
problem), please **do not open a public issue**.

Instead, use GitHub's private vulnerability reporting for this repository:

1. Open the repository's **Security** tab.
2. Click **Report a vulnerability**.
3. Describe the issue, affected version/commit, and reproduction steps.

If private reporting is unavailable, open a minimal public issue asking the maintainers for a
private contact channel without disclosing exploit details.

We aim to acknowledge reports within 7 days and to provide a remediation plan or fix as soon as
practical. Please allow reasonable time for a fix before public disclosure.
