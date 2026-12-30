# Telemeta upgrade roadmap

## Current status

The local `modernize` branch is 45 commits ahead of the fork's `master` and is
the current working baseline. `master` remains the old Telemeta 1.7/Python 2/
Django 1.8 application; do not merge or deploy this branch as a replacement
without reviewing the changes and planning data migration.

The modernize branch moves to Python 3.12, Django 5.2, PostgreSQL 16, and Redis
7. Its GitHub Actions workflow runs Django checks and pytest. Local verification
on 2026-12-30: Django checks passed; 36 tests passed and 2 were skipped; the
Docker image built; the app started with PostgreSQL and Redis; homepage, login,
members, search, API, and admin login returned HTTP 200; and Django reported no
unapplied migrations. Smoke-test containers and volumes were removed afterward.

Local-only changes on `repair/modernize-runtime` require non-empty database and
Django secrets, reject the development secret and wildcard hosts when
`DEBUG=False`, default host-published app/search ports to loopback, and update
the setup documentation. `.env` is ignored and `.env.example` contains blank
secret values. These changes have not been committed or pushed.

The smoke test used an empty database. It does not verify upgrades from Telemeta
1.7 data, audio ingest/playback, search indexing, Celery processing, or backup
and restore. OpenSearch is optional and was not tested. No public preview is
running.

## Phase 1 — Finish repair and validate archive workflows

1. Review the complete 45-commit modernization diff and migrations, especially
   archival metadata, rights/access rules, account/authentication changes, and
   seeded demo content.
2. Exercise search/OpenSearch, media ingest and byte-range playback, Celery
   analysis, permissions, exports, and metadata/API workflows with synthetic
   fixtures.
3. Establish backup/restore and migration procedures. Test an upgrade from a
   disposable, representative 1.7 database and media sample; document any
   unsupported or lossy conversion.
4. Review dependency provenance and versions, container user/permissions,
   production secret handling, TLS/proxy configuration, and operational logs.
5. Promote the modernize branch to `master` only after review, migration
   rehearsal, and approval of the user-visible and data-model changes.

**Exit gate:** Automated and manual regression checks cover the agreed archive
workflows, and a tested backup/restore plus data-migration procedure exists.

## Phase 2 — Complete runtime upgrade

1. Lock direct and transitive dependencies and container base images; automate
   security/update review.
2. Validate PostgreSQL, Redis, media codecs, and supported search versions under
   realistic load and representative data.
3. Add CI coverage for the Compose integration stack, migrations, and the
   critical workflows, not only SQLite unit tests.
4. Document supported upgrade paths, rollback limits, and deployment/backup
   operations.

**Exit gate:** A clean clone builds from locked inputs, CI covers the integration
stack, and operators can deploy, migrate, back up, and restore it repeatably.

## Phase 3 — Modernize and release

Continue reviewing the new UI and content for accessibility, responsive
behavior, multilingual support, licensing/provenance of media, and preservation
of existing workflows. Address defects with focused regression tests.

After the previous gates pass, deploy an isolated preview using synthetic or
cleared sample recordings, separate storage and credentials, TLS, restricted
administrative access, and a documented teardown/backup policy. Never copy
production archives or credentials into the preview.
