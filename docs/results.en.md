# Outputs & Pending Recovery

[Project home](../README.en.md) · [简体中文](results.md)

## Identify the failed operation

| Symptom | Action |
| --- | --- |
| SQLite committed but legacy TXT export failed | The account is saved. Check the database record and export directory permissions before doing anything else |
| Primary save failed and a normal pending entry exists | Back up the queue. The command below restores TXT records. A subsequent legacy scan handles database import |
| Both writes failed | Downstream publishing stops. Check disk space, permissions and logs. An entry that was never queued cannot be recovered from that queue |
| Quarantine write failed | Keep risk pending separate from the normal queue |
| CPA or Grok2API warning | Check that integration separately. The committed account remains saved |

> A positive risk match sends the result to quarantine and skips downstream integrations. A failed request or missing risk fields can leave the check inconclusive while saving continues. A saved record alone does not establish that screening succeeded.

## File locations

[SQLite](storage.md) is the primary record. The default database is `./data/grok-register.sqlite3`. Registration diagnostics live in `diagnostics/registration/` beside that file. See [Docker](docker.en.md) for volume paths.

| File / Directory | Contents |
| --- | --- |
| `accounts_*.txt` | Successfully saved accounts, passwords, and SSO tokens |
| `<sso_risk_rejected_file>` | SSO records quarantined due to `botFlagSource=1/2` or `policy=deny`; default `./sso_risk_rejected.txt` |
| `mail_credentials.txt` | Temporary email addresses and email credentials created during registration. Email credentials are persisted before registration submission immediately after mailbox creation, so this file may include attempts that later failed, were retried, or ended with an uncertain outcome |
| `accounts_*.txt.pending.jsonl` | Recovery queue for primary persistence failures; successfully queued results can be recovered with `retry-pending` |
| `<sso_risk_rejected_file>.pending.jsonl` | Separate risk pending queue used when a quarantined account cannot be written to the main quarantine file; do not recover with the normal `retry-pending` command |
| `<grok2api_local_token_file>` | Optional local grok2api token pool; defaults to `data/token.json` in the project directory when left empty. A legacy root-level `token.json` is migrated on the first write |
| `<cpa_auth_dir>/xai-*.json` | Optional CPA xAI OIDC credentials; default directory `./cpa_auths` |
| `<cpa_auth_dir>/cpa_auth_failed.txt` | CPA export failure records |
| `screenshots/` | CPA browser failure-debugging screenshots |

## Recover pending results

```bash
python grok_register_ttk.py retry-pending <pending-file> [output-file]
```

Recovery uses file locks, deduplication, and atomic replacement. Repeating the operation does not write the same successfully recovered account more than once.

> `retry-pending` is **only for normal account-result pending files** such as `accounts_*.txt.pending.jsonl`. It does not apply to `<sso_risk_rejected_file>.pending.jsonl`. Risk pending is a separate quarantine queue; after successful recovery it should be written to the configured `sso_risk_rejected_file`. There is currently no corresponding CLI subcommand; the internal recovery entry point is `sso_risk.retry_sso_risk_pending_file()`.
