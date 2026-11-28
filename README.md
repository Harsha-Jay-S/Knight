# Knight

Knight proposes small changes to [W.O.M.A.N](https://github.com/Harsha-Jay-S/W.O.M.A.N) and checks them against a pinned source commit. It produces a patch and verification record for review.

## Run the workflow

Open [Actions](https://github.com/Harsha-Jay-S/Knight/actions), select **Knight verifies W.O.M.A.N candidates**, and dispatch it in one of two modes.

- **Canary** adds a deterministic comment and exercises the full patch and package verification path. Pull request checks use the same canary.
- **Provider** asks the configured OpenCode model for one small change. Scheduled runs use this mode. A provider error fails its stage, and a successful run with an empty patch records `no_change`.

The `verified-candidate` artifact contains the patch, base and candidate test reports, and `verification.json`. The record identifies the pinned commit, candidate tree, patch digest, run mode, model and test counts. Review the patch and workflow result before promotion. Update `WOMAN_BASE` in the workflow when qualifying a new W.O.M.A.N release.

## Local checks

```bash
python3 -m unittest discover -s tests -v
bash -n scripts/verify.sh
```

The canary needs no provider credentials. The workflow jobs use read-only repository permissions. See [Architecture and promotion](ARCHITECTURE.md) for the cross-repository handoff. [Design philosophy](DESIGN_PHILOSOPHY.md) and [the build tutorial](BUILD_YOUR_OWN.md) describe the original prototype.
