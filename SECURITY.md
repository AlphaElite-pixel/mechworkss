# Security notes

- Configure a unique `MECHWORKS_ADMIN_PASSWORD` of at least 12 characters before first launch.
- Use HTTPS and a trusted reverse proxy when exposing the app outside a private network.
- Restrict network access; Streamlit is not a multi-tenant enterprise security boundary.
- Keep database backups encrypted and access-controlled.
- Rotate credentials if exposed. Never commit `.env`, secrets or database files.
- Review dependencies and update pinned versions through a tested change process.
- This release adds password hashing and role-gated administration, but has not undergone an independent penetration test.
