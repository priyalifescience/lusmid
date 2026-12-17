# Local language model: example files

These files belong to the guide "Set up a private, fixed AI model on your own computer" in `docs/`.

| File | What it is |
|---|---|
| `Modelfile` | Example settings for a frozen helper model in Ollama |
| `questions.json` | Three made-up questions. Replace them with your own approved test questions |
| `static_check.py` | Records the model, its settings and its answers, and later checks that nothing changed |

The script is tested against a small stand-in for Ollama, not against a real model. Try it on your own computer first.
A frozen language model is still a language model: it can be wrong, and it must not decide anything in GMP.

**At your own risk.** These files are free and provided "as is", without warranty. To the fullest extent the law allows, Priya Life Science is not
liable for any loss or damage. The full notices are in `LEGAL_NOTICES.md`.
