# Analysis behavior and credibility scoring

`POST /api/analyze` accepts 30–8,000 characters and requires a signed-in user. Gemini call 1 extracts up to five factual claims and records opinions separately for extraction purposes. Retrieved evidence is fetched from Google Fact Check Tools and the English Wikipedia API. Gemini call 2 receives only those claims and retrieved evidence, then returns verdicts, source IDs, reasoning, language flags, and a summary. The backend maps source IDs to retrieval records; model-provided URLs are never accepted.

Google Search grounding is deliberately not used for the default free Gemini API tier. Google's [grounding documentation](https://ai.google.dev/gemini-api/docs/google-search) lists a monthly free search allowance, while [Google developer forum guidance](https://discuss.ai.google.dev/t/gemini-3-8-flash-returns-429-despite-available-free-tier-quota/203617) clarifies that Gemini 3 Search grounding requests from Free-tier API projects are unavailable and return quota errors. Revisit this only if the project's billing tier and active quota are confirmed. Sources shown in reports are Google Fact Check reviews and Wikipedia search results; Wikipedia is assigned lower evidence quality and should not be treated as a primary source.

## Score formula

For each non-Unverified claim, map the verdict to a value: True = 100, Misleading = 35, False = 0. Let `V` be the mean of these verdict values. For cited retrieved sources, Google Fact Check review quality is 1.0 and Wikipedia quality is 0.45; let `Q` be their mean. Language penalties are bias = 2, clickbait = 4, emotional manipulation = 4, logical fallacy = 3, capped at 25.

```text
score = clamp(round(0.75 * V + 25 * Q - language_penalties), 0, 100)
```

When there are no claims or more than half of claims are Unverified, `score` is `null` and `label` is `Not enough evidence`. This avoids presenting a low-information result as a confident score. Otherwise labels are Higher credibility (80–100), Mixed credibility (60–79), or Low credibility (0–59). This is a transparent heuristic, not a calibrated probability.

## Limits and persistence

The daily per-user analysis allowance is reserved atomically in a MongoDB usage bucket before provider calls. It counts attempts, including failed analyses. Each Gemini call has a configured estimated prompt token cap and a hard output token cap. Prompt token estimation uses UTF-8 byte length as a conservative approximation rather than provider token counting; the second prompt includes at most four retrieved passages per claim, truncated to 500 characters each. Reports are stored with the user's MongoDB ObjectId; list, detail, and delete queries always include that owner ID.
