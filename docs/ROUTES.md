# Routes and their client methods

Every route the registry's API serves, with the `RegistryClient` method that calls it. **Generated, never
edited**: a test compares this file with the running app in both deployment modes, so it is current for the
commit it is read at. Regenerate it with `REGENERATE_ROUTES=1 uv run pytest tests/test_client_sdk.py -k routes_document`.

What each route takes and answers is in [API-REFERENCE.md](API-REFERENCE.md), and what each method takes in
[CLIENT.md](CLIENT.md). Which release added a route is in the first paragraph of the API reference. This list
has no version of its own: it is the package's, read with the release it ships in.

79 routes, 2 of them served only by a test instance
(`REGISTRY_MODE=test`), reached through 81 public methods.

| Route | Client method | Served by |
|---|---|---|
| `POST /api/v1/admin/accounts/{account}/merge` | `merge_accounts` | every instance |
| `POST /api/v1/admin/accounts/{account}/rename` | `admin_rename_account` | every instance |
| `GET /api/v1/admin/deploy` | `deploy_status` | every instance |
| `POST /api/v1/admin/deploy` | `deploy` | every instance |
| `GET /api/v1/admin/runs` | `runs` | every instance |
| `GET /api/v1/admin/runs/{run_id}` | `run` | every instance |
| `GET /api/v1/admin/runs/{run_id}/log` | `run_log` | every instance |
| `POST /api/v1/auth/register` | `register` | every instance |
| `POST /api/v1/auth/rename` | `rename_account` | every instance |
| `POST /api/v1/auth/rotate` | `rotate_key` | every instance |
| `POST /api/v1/auth/tokens` | `issue_jwt_token` | every instance |
| `GET /api/v1/auth/whoami` | `whoami` | every instance |
| `PATCH /api/v1/auth/whoami` | `update_profile` | every instance |
| `GET /api/v1/caches` | `cache_status` | every instance |
| `POST /api/v1/drafts` | `draft` | every instance |
| `GET /api/v1/genes/{symbol}/claims` | `gene_claims` | every instance |
| `GET /api/v1/hint/citation` | `hint_citation` | every instance |
| `GET /api/v1/hint/eqtl` | `hint_eqtl` | every instance |
| `GET /api/v1/hint/gene` | `hint_gene` | every instance |
| `GET /api/v1/hint/litvar` | `hint_litvar` | every instance |
| `GET /api/v1/hint/old-assembly` | `hint_old_assembly` | every instance |
| `GET /api/v1/hint/trait` | `hint_trait` | every instance |
| `GET /api/v1/hint/variant` | `hint_variant` | every instance |
| `POST /api/v1/hint/variants` | `hint_variants` | every instance |
| `GET /api/v1/lanes/{lane}` | `lane_tables` | every instance |
| `POST /api/v1/lanes/{lane}/{table}` | `lane_rows` | every instance |
| `POST /api/v1/lanes/{lane}/{table}/range` | `lane_range` | every instance |
| `GET /api/v1/modules` | `list_modules` | every instance |
| `GET /api/v1/modules/groups` | `groups` | every instance |
| `GET /api/v1/modules/lookup` | `lookup_by_digest` · `lookup_by_signature` | every instance |
| `POST /api/v1/modules/lookup` | `lookup_by_digests` · `lookup_by_signatures` | every instance |
| `DELETE /api/v1/modules/{namespace}/{name}` | `delete_module` | test instance only |
| `GET /api/v1/modules/{namespace}/{name}` | `get_module` · `resolve_version` | every instance |
| `POST /api/v1/modules/{namespace}/{name}/check` | `check` | every instance |
| `POST /api/v1/modules/{namespace}/{name}/derived` | `derived` | every instance |
| `GET /api/v1/modules/{namespace}/{name}/reviews` | `reviews` | every instance |
| `PATCH /api/v1/modules/{namespace}/{name}/short-description` | `set_short_description` | every instance |
| `DELETE /api/v1/modules/{namespace}/{name}/star` | `unstar` | every instance |
| `PUT /api/v1/modules/{namespace}/{name}/star` | `star` | every instance |
| `POST /api/v1/modules/{namespace}/{name}/validate` | `validate` | every instance |
| `GET /api/v1/modules/{namespace}/{name}/versions` | `versions` | every instance |
| `POST /api/v1/modules/{namespace}/{name}/versions` | `publish` | every instance |
| `POST /api/v1/modules/{namespace}/{name}/versions/import` | `import_module` | every instance |
| `DELETE /api/v1/modules/{namespace}/{name}/versions/{version}` | `delete_version` | test instance only |
| `PATCH /api/v1/modules/{namespace}/{name}/versions/{version}` | `amend_changelog` | every instance |
| `GET /api/v1/modules/{namespace}/{name}/versions/{version}/download` | `download` · `get_tarball` | every instance |
| `GET /api/v1/modules/{namespace}/{name}/versions/{version}/files/{file_path}` | inside `download` (`_fetch_file`, internal) | every instance |
| `POST /api/v1/modules/{namespace}/{name}/versions/{version}/logo` | `amend_logo` | every instance |
| `GET /api/v1/modules/{namespace}/{name}/versions/{version}/logs` | `logs` | every instance |
| `GET /api/v1/modules/{namespace}/{name}/versions/{version}/manifest` | `manifest` | every instance |
| `POST /api/v1/modules/{namespace}/{name}/versions/{version}/readme` | `amend_readme` | every instance |
| `DELETE /api/v1/modules/{namespace}/{name}/versions/{version}/reviews` | `delete_review` | every instance |
| `GET /api/v1/modules/{namespace}/{name}/versions/{version}/reviews` | `reviews` | every instance |
| `PUT /api/v1/modules/{namespace}/{name}/versions/{version}/reviews` | `review` | every instance |
| `DELETE /api/v1/modules/{namespace}/{name}/versions/{version}/reviews/{reviewer}/highlight` | `highlight_review` | every instance |
| `PUT /api/v1/modules/{namespace}/{name}/versions/{version}/reviews/{reviewer}/highlight` | `highlight_review` | every instance |
| `POST /api/v1/modules/{namespace}/{name}/versions/{version}/yank` | `yank` · `unyank` | every instance |
| `POST /api/v1/namespaces` | `claim_namespace` | every instance |
| `GET /api/v1/namespaces/{namespace}` | `namespace_available` | every instance |
| `GET /api/v1/namespaces/{namespace}/members` | `members` | every instance |
| `POST /api/v1/namespaces/{namespace}/members` | `add_member` | every instance |
| `DELETE /api/v1/namespaces/{namespace}/members/{member}` | `remove_member` | every instance |
| `POST /api/v1/namespaces/{namespace}/rename` | `rename_namespace` | every instance |
| `POST /api/v1/orgs` | `create_org` | every instance |
| `GET /api/v1/orgs/{org}/members` | `org_members` | every instance |
| `POST /api/v1/orgs/{org}/members` | `add_org_member` | every instance |
| `DELETE /api/v1/orgs/{org}/members/{member}` | `remove_org_member` | every instance |
| `PUT /api/v1/orgs/{org}/members/{member}/role` | `set_org_role` | every instance |
| `POST /api/v1/orgs/{org}/namespaces` | `create_org_namespace` | every instance |
| `PATCH /api/v1/orgs/{org}/settings` | `update_org_settings` | every instance |
| `GET /api/v1/pubkey` | `pubkey` | every instance |
| `GET /api/v1/seqrepo/1/metadata/{identifier}` | `seqrepo_metadata` | every instance |
| `GET /api/v1/seqrepo/1/ping` | `seqrepo_ping` | every instance |
| `GET /api/v1/seqrepo/1/sequence/{identifier}` | `seqrepo_sequence` | every instance |
| `GET /api/v1/stats` | `catalog_stats` | every instance |
| `GET /api/v1/upgrade/status` | `upgrade_status` | every instance |
| `GET /api/v1/variants` | `variant_claims` | every instance |
| `GET /api/v1/version` | `server_version` | every instance |
| `GET /health` | `health` | every instance |
