# AI Writing Office — Foundation

Two independent execution environments: Blender 4.5 LTS for assets and Python LangGraph for AI workflows.

## GitHub Actions
Open Actions → Foundation CI → Run workflow. The Blender job generates a procedural room smoke-test scene (.blend, .glb, .png); the AI job tests a deterministic Data-to-Paper flow with SQLite checkpoints and human approval. Outputs are downloadable artifacts. Neither job requires an API key.

The room is a technical test, not the final office or rigged characters. The fixture AI mode is not a live LLM.

## Local AI
```sh
python -m venv .venv
source .venv/bin/activate
pip install -r services/ai/requirements.txt
python -m unittest discover -s services/ai/tests -v
python services/ai/demo.py
```

To use a real model locally, set OFFICE_PROVIDER=live, OFFICE_MODEL, OFFICE_BASE_URL and OFFICE_API_KEY in the shell and run the demo. Use a trusted OpenAI-compatible endpoint, e.g. https://api.groq.com/openai/v1 or https://api.openai.com/v1. The key and data are sent only to the configured endpoint. The generated text must exactly match verified fixture facts; human approval is required even if verification passes. This is a narrow test, not a general fact checker.

## Local Blender (4.5 LTS)
```sh
blender --background --factory-startup --python-exit-code 1 --python scripts/blender/build_office.py -- --output-dir build/office
python scripts/blender/validate_assets.py build/office
```

## Security / limitations
Public repo: do not commit secrets, private reports, or live model output. CI runs only synthetic fixture data; artifacts are public to authorized repo readers. No live web app, long-running worker, production auth, external research connectors, or PostgreSQL deployment yet. GitHub runners are ephemeral and CPU-only by default. Production needs a persistent worker, database and private storage.
