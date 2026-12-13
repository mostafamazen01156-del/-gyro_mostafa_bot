# MOSTAFA AI — Advanced Intelligence Foundation

This branch builds on the isolated, dependency-free Telegram utilities branch.
It preserves the current OpenRouter client and adds a lightweight task router.

## Implemented in this foundation

- Task profiles: coding, security, research, reasoning, Arabic, and general.
- Existing coding/general models remain the default.
- Optional specialist model overrides:
  - `AI_SECURITY_MODEL`
  - `AI_RESEARCH_MODEL`
  - `AI_REASONING_MODEL`
  - `AI_ARABIC_MODEL`
- Every specialist override is optional and falls back to `AI_MODEL`.
- No new runtime packages, services, database tables, or required secrets.
- Standard-library unit tests and GitHub Actions checks.

## Not enabled yet

These require separate design, dependencies, credentials, compute, or sandboxing and
must not be advertised as live features until implemented and tested:

- Multi-agent orchestration with independent specialist calls and reviewer passes.
- Real web search / retrieval tools.
- Image, audio, and document ingestion.
- Sandboxed code execution and project editing.
- Large external benchmark suites such as OpenCompass / AgentCompass.

## Safe configuration

Keep current settings unchanged to retain existing behavior. To opt into a specialist
model, set only the corresponding optional environment variable in the deployment.
Do not put API keys or bot tokens in source control.

## Validation

Run:

```bash
python -m unittest discover -s tests -v
python -m compileall -q .
```

Production deployment is intentionally not part of this branch.


## Complete AI stack integration (optional services)

The complete-ai-stack branch adds bounded multi-agent planning/review, Tavily-backed retrieval,
vision input, document extraction, optional audio transcription, and E2B sandbox execution.
These capabilities use separate optional credentials and do not silently create accounts or
spend third-party credits. Without the relevant key, that feature returns a clear disabled
message while existing text chat and commands continue to work.
