# Silent turns: mistakes an AI tutor's report doesn't mention

I said 35 test sentences to Sarah, Stimuler's AI English tutor, over three recorded calls on 21 and 23 December 2026. Twenty contained a grammar mistake: 19 planted and one accidental. I then read the report after each call.

**The report left most planted mistakes unmentioned.** In the third call the app said "The analysis is complete. Turn 13 of 13", but showed feedback on 3 of the 11 test sentences.

| | Result | 95% interval |
|---|---|---|
| Planted mistakes caught with a right fix | 5 of 19 (26%) | 12% to 49% |
| Turns with no feedback shown | 18 of 35 (51%) | 36% to 67% |
| Turns with no feedback that had a mistake | 11 of 18 (61%) | 39% to 80% |
| Corrections shown that were right | 6 of 8 (75%) | 41% to 93% |

Of the other 14 planted mistakes, 12 were never mentioned, one got a wrong fix ("since 20 years ago"), and one was transcribed as already correct ("grow" became "grew").

## Three examples

- "There is many good companies in Bangalore" got no feedback on 23 December. In an earlier call, which I did not screen-record and left out of the scores, the report corrected the same sentence.
- "After college, I want to become a data scientist" is correct. The report changed "want" to "wanted" because "'After college' refers to a past event".
- "If it will rain tomorrow, we will stay at home" got the live reply "Yes, that's correct!" Sarah was probably agreeing with the idea, but a learner could take it as approval of the grammar.

## Measuring it at scale

1. **Silent-turn rate.** The share of learner turns with no feedback, per call. This needs only logs.
2. **Missed mistakes.** A judge reads each silent turn and flags likely mistakes. People check a sample, which gives an estimated miss rate with an interval.
3. **Consistency.** Run the same audio through the report several times and count how often the feedback changes.
4. **Release test.** Keep a fixed set of recordings with known mistakes and run it before each change to the prompt or model.

Step 2 is built in `audit/silent.py`. The judge sees only the sentence, not the answer key or the report. Using a local 4B model and one untuned prompt, on these 35 sentences:

| Judge | Result | 95% interval |
|---|---|---|
| Mistakes found | 19 of 20 (95%) | 76% to 99% |
| Correct sentences wrongly flagged | 2 of 15 (13%) | 4% to 38% |
| Flags on silent turns that were real mistakes | 10 of 12 (83%) | 55% to 95% |

## Limits

- One speaker, three short calls and scripted sentences. The intervals treat sentences as independent, which they are not quite.
- I can see what the app showed, not what it computed. A silent turn may have been skipped, or checked and passed.
- The planted mistakes are clear, common ones. Real learner speech is messier, so the judge will probably do worse on it.
- The judge read the sentences as I said them. In production it would read a transcript, and speech recognition can remove a mistake before any check sees it.
- An AI assistant helped write the sentences and code and made the first-pass labels.

## Run it

Needs Python 3.10+, Ollama, `rapidfuzz`, and `faster-whisper` for recordings.

```
python -m pytest
python -m audit.silent
```

Set `AUDIT_MODEL` to use another Ollama model. The scores above are for a community Qwen3.5 4B fine-tune, [mradermacher/Qwen3.5-4B-SOMPOA-heresy-v2-GGUF](https://huggingface.co/mradermacher/Qwen3.5-4B-SOMPOA-heresy-v2-GGUF) at Q4_K_M, run under the local name `heretic4b`. Sentences and outcomes are in `data/turns.json`. The recordings and screenshots are not in the repository.
