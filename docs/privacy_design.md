# Privacy and private deployment

The prototype serves synthetic data in one local process, with no third-party requests. Uploads require a synthetic-data confirmation. Private production deployment should use authenticated HTTPS, a supported WSGI server, role-based access, encrypted storage, and explicit retention and backup policies.

| Personal field | Purpose | View handling |
| --- | --- | --- |
| Name | Identify the business contact or locate a deletion request | Masked in brief and previews |
| Email | Link contact evidence and derive the corporate domain | Address masked; corporate domains support lookup |
| Phone | Account lookup and identity corroboration | Last four digits in briefs; masked in raw views |
| IP | Demonstrate weak shared network evidence | Masked; zero merge weight |
| Device metadata and user agent | Synthetic channel context | Metadata masked in raw views |

In **Data privacy**, locate synthetic-0-0@vayu-group.example, confirm and delete. The app removes personal fields from matching working records, clears linked session IP and device fields, clears matching phones in external company rows, and rebuilds the graph. Orders and other non-personal data remain. Lookup is submitted in a form body; record IDs are kept in a signed session between lookup and confirmation.

Bundled synthetic fixtures remain available for repeatability. Reset restores them. The demo has no authentication, subject-verification workflow, backup erasure, disk-level secure erasure, or legal certification. Production search and access logs need identifier redaction and authorized personnel need a cross-source deletion process.
