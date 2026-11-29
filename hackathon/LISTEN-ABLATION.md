# What acoustic evidence adds to Listen

We tested nine scripted cases using four combinations of evidence. All four conditions for a case used its exact Whisper transcript. Each acoustic condition used measurements from the same recording, and each context condition used the same transcribed prior turn. The cases, intended meanings and scoring rubric were written before running the comparison. [Cases and rubric](../empath/listen-ablation-cases.json) · [Runner](../empath/evaluate_listen.py)

The first comparison records stage commit `0739f5e`. The pitch and context-first follow-up records `7468c66`. Later wording fixes preserve intentionally empty local questions, so a replay on newer code can differ.

## Local suggestions

One reviewer scored meaning and clarification separately, each from 0 to 2 per case. A full clarification score means a specific, neutral question when one is warranted or no extra question on a clear exchange. A flagged case can have more than one issue.

| Evidence | Meaning out of 18 | Clarification out of 18 | Cases with a concern out of 9 |
| --- | ---: | ---: | ---: |
| Transcript | 9 | 6 | 4 |
| Transcript and context | 9 | 7 | 4 |
| Transcript and acoustics | 9 | 6 | 4 |
| Transcript, context and acoustics | 9 | 7 | 4 |

Adding acoustics changed the delivery notes and produced **zero changes to the meaning or question in 18 matched comparisons**. Adding context changed the review in three of the nine cases, at both acoustic settings.

| Case | What the local rules produced |
| --- | --- |
| “Okay” after an offer to practise in the hall | With the offer, the question became “Would you like to go ahead, wait, or skip it?” Without it, the question asked what should happen next. |
| “That’s wonderful” after a setback | The prior printer failure changed the question to “Does that work for you?” The review identified a possible mismatch and left the nature of the concern open. |
| “That’s wonderful” after a successful retry | Mentioning a failure that had already been resolved added an unwarranted ambiguity hedge. This and two other clear praise cases received an unnecessary question in all four conditions. |
| “This room is a little bright” and “The plan is still up in the air” | All conditions returned a generic request to rephrase. |
| “Could you double-check the blue label before noon?” | All conditions added an unnecessary question despite the explicit action and deadline. |
| “Please don’t move my bag” | All four conditions respected the boundary and left the question blank. |

The synthetic flat and animated “That’s wonderful” clips had Praat pitch spans of **0.06** and **8.23 semitones**, measured over voiced 15th–85th percentiles. EMpath estimated **12.4** and **7.0 semitones** for these recordings. It measured **2.0** and **3.1 words per second**. This discrepancy matters for interpreting the local acoustic result. The engine received an overstated pitch range for the deliberately flattened clip.

Whisper preserved the spoken words of all nine current turns. It changed two verb inflections in the prior turn about an unrelated copier jam. Every case was retained. A repeat captured the same transcripts, PCM hashes, acoustic measurements and 36 local outputs.

## Optional AI suggestions

We replayed the same evidence through the production feedback request with GPT‑6.2 Sol at medium reasoning. A reviewer scored the 36 outputs in shuffled order, with the evidence configuration and reply source masked. There was one generation per eligible case and condition. The provider returned 31 accepted suggestions out of 32 requests. The remaining request used the local fallback. The explicit boundary used the local path in all four conditions.

| Evidence | Meaning out of 18 | Clarification out of 18 | Cases with a concern out of 9 |
| --- | ---: | ---: | ---: |
| Transcript | 12 | 9 | 3 |
| Transcript and context | 16 | 16 | 1 |
| Transcript and acoustics | 12 | 7 | 4 |
| Transcript, context and acoustics | 13 | 11 | 3 |

Adding acoustics left both scores equal in 13 of the 18 matched comparisons. Five scored lower on at least one axis.

- With context, “Okay” led to “Are we practicing in the hall?” Adding acoustics produced “Okay likely means yes” and dropped the clarification.
- The model understood the explicit blue-label request and noon deadline in every condition. The conditions with acoustics added “What should I check on the blue label?”
- With context and acoustics, one answer used an unrelated copier jam to suggest that the speaker might mean the opposite of “That’s wonderful.” The context condition for that case had used the local fallback.
- Every condition identified dimming the lights as a useful check. Acoustics left that result unchanged.

A single pass through a hosted model can also vary across calls. These scores measure this run of the feedback workflow, including its fallback. The acoustic branch showed no score improvement in this set.

## Reproduce on the Mac

Use the project Python environment, macOS Samantha voice, FFmpeg and the cached Whisper model. The command produces generated WAVs and JSON containing the exact inputs and review text for every condition.

```sh
python3 empath/evaluate_listen.py \
  --model .build/hackathon/offline-runtime/cache/whisper/tiny.en.pt \
  --out .build/empath-listen-ablation/local.json
```

To repeat the optional provider comparison with a configured key, run the hosted replay on that generated report. It sends the scripted transcripts and derived measurements.

```sh
EMPATH_LLM_ENABLED=1 EMPATH_LLM_MODEL=gpt-6.2-sol python3 empath/evaluate_listen.py \
  --hosted-from .build/empath-listen-ablation/local.json \
  --out .build/empath-listen-ablation/hosted.json
```

These are scripted engineering cases with stipulated speaker intentions and synthetic delivery. A small test of one voice and one reviewer leaves acoustic benefit on natural speech and usefulness to intended users open. The live-caption browser interface uses its own local cue path. The comparison exercised the turtle’s intentional Listen path.

## Pitch investigation and context-first rehearsal

The flattened clip had 40 legacy pitch estimates. Eight landed at **81.6 Hz**, roughly half of Praat’s **163 Hz** at the same frame centers. At 0.08 s, the legacy estimator’s 4 kHz lag grid gave a correlation of 0.984 for the two-period lag and 0.888 near one period. That lower value missed the selector’s 93% relative cutoff. Running the same selector on the original 16 kHz frames recovered about 163 Hz in all eight. The legacy and Praat voicing decisions agreed at the flattened clip’s matched frame centers. On the animated clip, one legacy frame was voiced where Praat marked it unvoiced, and three went the other way.

The Praat path uses raw autocorrelation from the existing Parselmouth 0.4.7 runtime with a 75–450 Hz search range. Praat follows pitch candidates across frames and marks unvoiced frames separately. Pitch stays unavailable for heavy clipping, fewer than 0.20 seconds of selected voiced frames, or an unavailable Praat runtime. The RMS and timing measurements remain available. [Praat autocorrelation](https://www.fon.hum.uva.nl/praat/manual/pitch_analysis_by_raw_autocorrelation.html) · [Parselmouth API](https://parselmouth.readthedocs.io/en/stable/api_reference.html)

| Synthetic delivery | Legacy pitch span | Praat pitch span before display rounding |
| --- | ---: | ---: |
| Flattened | 12.4 semitones | 0.06 semitones |
| Animated | 7.0 semitones | 8.23 semitones |

Before the change, the legacy estimator also failed an independent regression with a known 181 Hz fundamental and changing harmonics. It estimated a mean of 272.7 Hz. The Praat path recovered 181 Hz and passed checks for real pitch changes, noise, short voicing and clipping.

The new comparison kept the nine cases, audio hashes and Whisper transcripts fixed. Context-first sends the transcript and available conversation context to semantic inference. Acoustic-enhanced also sends the measurements. The same delivery notes are available in both modes. With the legacy tracker and acoustic-enhanced inference, all 36 local meaning and question pairs and all acoustic measurements matched the earlier run exactly. With Praat, the existing flat-and-slow rule changed the flattened clip’s local question in the acoustics-only condition without context.

| Mode with Praat pitch | Local meaning / clarification | GPT‑6.2 Sol meaning / clarification | Hosted suggestions accepted |
| --- | ---: | ---: | ---: |
| Context-first | 9/18 · 7/18 | 12/18 · 10/18 | 5/8 |
| Acoustic-enhanced | 9/18 · 7/18 | 15/18 · 12/18 | 7/8 |

All nine local pairs returned the same meaning and question. The hosted columns use one medium-reasoning generation per eligible case and mode, with scores assigned before revealing the mode and reply source. Two of the three score differences involved a local fallback in context-first, including the unresolved idiom. In the other case, both modes read “Okay” as likely agreement. The acoustic-enhanced reply also asked whether to go to the hall now. Adding acoustics left both scores equal in six cases. Both modes added an unnecessary question to the clear blue-label request. The explicit boundary stayed on the local path in both modes. These runs show how the two configurations behaved on scripted examples. Hosted variation and fallback make the acoustic effect uncertain, and natural-speech and participant evaluation remain open.

To reproduce the Praat run, add `--pitch-method praat` to the local benchmark command above. The hosted replay accepts that report. Its `transcript_context` and `transcript_context_acoustics` rows are the two modes compared here.

New turtle servers default to Praat and context-first. Use a separate port to rehearse while the recording server is running.

```sh
EMPATH_LISTEN_INFERENCE=context-first EMPATH_LISTEN_PITCH=praat EMPATH_LLM_ENABLED=0 \
  python3 empath/server.py --port 8768
```

Set `EMPATH_LISTEN_INFERENCE=acoustic-enhanced` and `EMPATH_LISTEN_PITCH=legacy` to restore the earlier stage configuration. The two settings can be tried independently. The stage checkout reference is `0739f5efd35e6102cc8f2d9d755fb5f6b84ae0cf`. Praat and context-first passed serial loopback with real Whisper, a local test provider and local fallback. Physical testing of this configuration remains open.
