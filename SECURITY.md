# Security Policy

## Supported versions

REKA is currently a pre-release MVP project (`0.x` versions, alpha pre-release stage). Only the latest release and `main` receive security fixes. Do not expose REKA directly to the public internet in its current state.

## Reporting a vulnerability

Please report security vulnerabilities **privately** using GitHub's private vulnerability reporting on this repository (`Security` tab -> `Report a vulnerability`) or by contacting the repository owner [@Ziad-Amr1](https://github.com/Ziad-Amr1) privately.

Please include:

- A clear description of the issue and affected component
- Steps to reproduce or a proof-of-concept (using non-confidential data)
- Potential impact and any suggested mitigation

Do not open public GitHub issues for unpatched vulnerabilities. Do not attach proprietary BIM models or third-party confidential files.

## Current security posture (pre-release)

Public testers and self-hosters should be aware of the following before deployment:

- **No built-in authentication or multi-tenant authorization yet.** Anyone who can reach the API can create projects, upload models, and read project data. Run locally or behind an authenticated reverse proxy/VPN only.
- **Upload size limit is enforced at the HTTP boundary** (HTTP `413` above `REKA_MAX_UPLOAD_SIZE_MB`, default 500 MB), and IFC content is checked for a STEP header and non-empty body. However, upload bytes are still materialized in memory (`bytes`) before storage write and parsing, so set conservative size limits and reverse-proxy body limits (`client_max_body_size` in nginx).
- **Local file storage is hardened against path traversal:** relative normalized keys, containment checks against the configured `storage` root, rejection of symlinks and absolute/parent-traversal paths, and atomic writes. Legacy absolute file URIs are accepted for reads only if they resolve inside `storage_dir`.
- **CORS defaults** allow `http://localhost:3000` and `http://127.0.0.1:3000`. Set `REKA_CORS_ORIGINS` explicitly when deploying behind a real origin.
- **Secrets:** never commit `.env` files, database credentials, or tokens. `.env*` is gitignored except `.env.example`.
