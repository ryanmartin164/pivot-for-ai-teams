# Reporting a security issue in PIVOT

Use **Security → Report a vulnerability** in this GitHub repository to
contact the maintainers privately. See [GitHub's reporting instructions](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately).
If the option is unavailable, open an issue asking for a private reporting
channel. Keep the sensitive details out of the issue.

Include the PIVOT version, operating system, expected behavior and the
smallest synthetic example that demonstrates the problem. Never include
access tokens, role keys, project records, real customer data or private
conversation logs.

PIVOT assumes a single trusted controller. Keep its files and role keys
outside worker checkouts. Use independent access controls for the host,
test runners and publishing accounts. See the [trust boundaries](docs/architecture.md).
