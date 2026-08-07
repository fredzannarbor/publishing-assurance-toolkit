# Adapter contract

An adapter is any executable that accepts:

```text
adapter --request REQUEST_JSON --output OUTPUT_DIRECTORY
```

The runner invokes it without a shell. The adapter must exit with status zero
and write `submission.json` in the supplied output directory.

## Request

```json
{
  "request_version": "pubassure-adapter-request/1.0-draft",
  "challenge": {
    "id": "classification.example.v1",
    "title": "Example",
    "task_type": "classification",
    "input": {}
  },
  "challenge_root": "/local/path/to/challenge/directory"
}
```

`challenge_root` is local execution context, not report metadata. A relative
asset such as `assets/source.txt` is resolved below that directory.

The request deliberately excludes checks, thresholds, and answer keys.

## Submission

```json
{
  "schema_version": "pubassure-submission/1.0-draft",
  "challenge_id": "classification.example.v1",
  "system": {
    "name": "Example Publishing System",
    "version": "2026.08",
    "components": [
      {"name": "generator", "version": "provider-declared-id"}
    ]
  },
  "execution": {
    "started_at": "2026-08-07T12:00:00Z",
    "elapsed_seconds": 42,
    "network_access": "provider API only",
    "human_intervention": "none"
  },
  "outputs": [
    {
      "id": "manuscript",
      "path": "artifacts/manuscript.md",
      "media_type": "text/markdown; charset=utf-8"
    }
  ],
  "predictions": {},
  "human_ratings": [],
  "disclosures": []
}
```

Output paths must be relative and remain inside the submission directory. The
evaluator rejects traversal outside that directory.

## Reproducibility disclosures

An adapter should report everything needed to interpret a run, but must not
write secrets. Useful fields include:

- public model or component identifiers;
- nonsecret generation parameters;
- prompt-template version or hash;
- source/retrieval collection version or hash;
- tool and plugin versions;
- whether caches were warm;
- network policy;
- human interventions; and
- known failures or retries.

Never include API keys, unpublished prompts that the operator elects to keep
private, personal identifiers, or confidential source material in a public
submission. Hashes can bind private evidence without exposing its contents.

