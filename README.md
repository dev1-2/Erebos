# 🕯️ Erebos

A dark, atmospheric text adventure inspired by the novel *Erebos*. Instead of numbered menus you simply **type what you want to do**, and a **local LLM** running on your own machine interprets your input and narrates the world in real time.

```
> I sneak into the forest
> I attack the wolf with my sword
> What was that noise?
```

## Features

- Free-text input interpreted by an LLM via **[Ollama](https://ollama.com)**, fully offline, no API keys
- Rich world context injected into the system prompt every turn, so the AI stays in character
- A mysterious game "observer" that knows your real username
- Works without AI too, falling back to classic numbered menus
- Desktop UI (`erebos_ui.py`) and a web front end (`web/`)

## Quick start

```bash
pip install -r requirements.txt

# optional, for AI mode
ollama pull llama3.2:3b
ollama serve

python erebos.py
```

On Windows you can also just double-click `starten.bat`.

| Model | RAM | Quality | Speed |
| --- | --- | --- | --- |
| `llama3.2:3b` | ~3 GB | good | very fast |
| `mistral:7b` | ~5 GB | very good | medium |
| `phi4:14b` | ~9 GB | excellent | slow |

More details (German): [KI_EINRICHTEN.md](KI_EINRICHTEN.md)
