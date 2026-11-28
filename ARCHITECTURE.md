# Knight architecture

## Proposal and verification

The proposal job checks out the pinned W.O.M.A.N commit. A provider run or deterministic canary produces a change in that checkout. Knight snapshots the final working tree against the pinned base using a temporary Git index. It allows at most five ordinary Python files under `woman_revamp/` and at most 300 changed lines, including deletions. Changes to tests, packaging and workflow files fail the policy check.

The verification job starts in a fresh checkout of the same commit. It applies and rechecks the candidate patch, then builds the baseline and candidate wheels. Both wheels are tested away from the source tree, against the baseline tests and the same installed dependencies. An empty patch follows the verification path and records `no_change`. Provider errors, policy rejections and failed tests stop the run before a verified artifact is uploaded.

The workflow does not have cross-repository write credentials. GitHub may disable inactivity-bound schedules for public repositories. A successful manual dispatch proves the workflow can run. Check Actions separately for a successful scheduled event.

## Promote a reviewed candidate

Use an authenticated operator checkout of W.O.M.A.N. Review the patch and choose a successful provider run from Knight's trusted default-branch workflow. Use canary artifacts only for a rehearsal against a disposable destination. Run these checks before moving the compatibility tag:

1. Download the run's `verified-candidate` artifact. Confirm its run ID, `mode: provider`, `outcome: candidate_passed`, and base commit against the workflow's source. Confirm the release you intend to maintain still uses that base. Check the patch's SHA-256 against `verification.json`.
2. Apply the patch to a clean checkout of that base with `python3 scripts/candidate.py verify <woman-checkout> <base-sha> <patch>` from Knight. Compare its resulting tree ID to `verification.json`. Commit in the W.O.M.A.N checkout and record the exact candidate commit SHA.
3. Query the exact lightweight tag with `git ls-remote --refs origin refs/tags/v2-maintained`. Save the old object ID as `previous`, or set it to an empty string if the tag is absent. If an old value has no immutable snapshot, fetch and preserve it under a separately named backup tag before changing the pointer. Stop on lookup or authorization errors.
4. Use distinct immutable candidate tags for each run attempt. Set `run_id`, `run_attempt`, `candidate` and `previous` from the verified evidence. Atomically create the candidate tag and update the compatibility pointer:

   ```bash
   pointer=refs/tags/v2-maintained
   immutable="refs/tags/knight-candidate-${run_id}-${run_attempt}"
   git push --atomic --force-with-lease="$pointer:$previous" origin \
     "$candidate:$immutable" "$candidate:$pointer"
   git ls-remote --refs origin "$immutable" "$pointer"
   ```

Both refs should point at the candidate SHA. A stale lease or immutable-tag collision must leave both refs unchanged. Avoid replacing the atomic push with individual pushes. The publish command names only maintenance tags.

To roll back, use the promoted candidate SHA as the pointer lease and push the saved previous SHA to that pointer. For a previously absent pointer, use an empty source ref to delete just that pointer under the same lease. Retain the candidate tag and verify the resulting refs. Rollback authorization belongs to the operator.
