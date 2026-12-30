# Change tutors without starting over

A lesson stays in the workbook. Finish it, check that it saved and keep a separate backup. Close the old local session before launching the **same working file** with a different reviewer. Study Plan sends work only when you request a review. If the current lesson already has feedback, finish the next one first. A chat can explain a concept without modifying a file.

[Choose a setup](setup.md#choose-a-setup) · [Move to another device](device-transfer.md) · [Tutor contract](../.agents/skills/study-plan/references/local-tutor.md)

## Continue a course

From the extracted project, start the drawing example with a signed-in Codex CLI.

```sh
python study.py start drawing --codex
```

Complete a lesson and review it. If you switch tutors later, use the working path, here `.private/drawing.private.html`. A backup opens offline until launched with a reviewer. For a tutor that can read and return structured JSON, use [private file exchange](setup.md#review-with-another-model). Check the evidence before sharing it. Use fresh filenames for every request. A different course, a schedule change or an edit while waiting can invalidate a reply.

### Optional local Ollama example

The full project includes [an experimental Python adapter](../tools/ollama_reviewer.py). It requires a trusted local Ollama service at `127.0.0.1:11434` and an already installed model that supports [structured outputs](https://docs.ollama.com/capabilities/structured-outputs). It never installs a model. Use `ollama list` to find the exact local name. Replace `your-model:tag` below with that name.

PowerShell

```powershell
$env:STUDY_PLAN_OLLAMA_MODEL = 'your-model:tag'
python study.py resume .private/drawing.private.html --reviewer tools/ollama_reviewer.py
```

macOS or Linux shell

```sh
STUDY_PLAN_OLLAMA_MODEL='your-model:tag' python study.py resume .private/drawing.private.html --reviewer tools/ollama_reviewer.py
```

Before trying real notes, use fictional work. Read the [local adapter results](tutor-trials.md) before choosing a reviewer. In two early runs, the workbook rejected 11 of 20 proposals per run. A [later comparison](local-format-trial.md) found one overall pass with the regular adapter and none with an experimental format. Choose **Review my work** when the save completes. The adapter uses a direct local connection without proxies or redirects. It rejects names containing “cloud” and remote model metadata before sending evidence. Only use a service and model you trust. A local endpoint alone cannot guarantee how the receiving program logs or handles your data.

The adapter sends a shortened next-lesson outline, plus the submitted work, notes, profile and course evidence needed for review. It drops future timetable descriptions, scheduled prompts and answer keys from that outline. For a required adaptation, the model writes the new question once. The adapter uses that same question for the specified opening. The workbook checks the resulting JSON against the full local record. It never treats a model-generated score as learner evidence.

**Limits.** The example requests a 16,384-token context and up to 2,400 generated tokens through the [chat API](https://docs.ollama.com/api/chat). It declines compact evidence and schema above 60,000 UTF-8 bytes, incomplete results and oversized reported prompts. The launcher allows 240 seconds. Different tokenizers, long histories or large schemas can still fail. A model can follow the structure and give poor advice. If a reply fails, keep the original workbook. Try another provider, use a fresh manual request or carry on with the prepared lesson.

## What was exercised

On 30 December 2026 UTC, synthetic checks used a Windows workstation, Chromium, Codex CLI 0.180.0-alpha.5.1 with its signed-in default model and a locally installed 27B Qwen derivative through Ollama 0.40.26. The local model was a third-party quantization. These checks do not establish support for every model in either family.

| Route | Codex CLI | Local model |
| --- | --- | --- |
| Unassisted text chat | Not tested for workbook updates | Not tested for workbook updates |
| File request with a matching ID | Applied a 75,076-byte request through a scripted CLI exchange | Applied the same fixture through the adapter using file input |
| Review button | Reviewed a saved lesson and continued the other model’s course | Applied a new lesson after an earlier time-budget rejection |
| Teaching quality | Requires independent review | Experimental. One response inferred mastery from one independent attempt. |

The file and button checks used a fictional three-session course. A scripted CLI harness fed the exported packet to each model and applied its response through the normal file checks. The learner asked for a hint, corrected a profile interpretation and cut the second session from five minutes to four. One local draft still allocated five minutes. The validator rejected it and retained the saved work. A revised adapter made the remaining step budget explicit. Both orders then finished the second lesson with one assistant’s proposed exercise and used the other assistant for the next review. Both resulting files reopened offline with the original hint, correction, completed work and a five-minute final session. The resulting allocation was 4 + 4 + 5 within the 14-minute budget.

These are integration observations on a development build. Prompt wording has since been tightened to discourage unsupported claims. Recheck the chosen model on a fictional course before relying on it. For reproducible failure checks, run `python -B tests/test_review_exchange.py` and `python -B tests/test_ollama_reviewer.py`. Neither requires an account or local model.
