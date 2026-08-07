# Contributing

Contributions should preserve the project's vendor neutrality and privacy
boundary. Use synthetic fixtures or material you are authorized to publish.
Do not submit manuscripts, customer data, credentials, proprietary prompts, or
private benchmark answers.

Before opening a change:

```bash
python -m unittest discover -s tests -v
python -m pubassure audit-release .
```

New metrics must document what they measure, what they do not measure, how they
fail, and whether they are deterministic, model-judged, or human-rated.

