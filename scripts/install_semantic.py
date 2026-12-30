"""run.bat install-semantic: install the small meaning-matching model (~90 MB).

Optional, once per machine. The model lands in models/ inside the project and
is used offline from then on."""
import subprocess
import sys

from datacapture import settings


def main() -> int:
    settings.load_env()
    settings.bootstrap_tls()
    try:
        import fastembed  # noqa: F401
    except ImportError:
        if subprocess.call([sys.executable, "-m", "pip", "install", "fastembed==0.10.0"]):
            print("\nFAILED: pip could not install fastembed. See the message above.")
            return 1
    from datacapture.mapping import semantic
    if semantic.available():
        return check(semantic)
    from fastembed import TextEmbedding
    print(f"Model {settings.semantic_model()} -> {settings.MODEL_DIR}")
    try:
        TextEmbedding(settings.semantic_model(), cache_dir=str(settings.MODEL_DIR))
    except Exception as exc:
        folder = settings.MODEL_DIR / settings.semantic_model().split("/")[-1]
        print(f"\nFAILED: the model could not be downloaded ({exc}).\n"
              "If the office network blocks huggingface.co, ask IT to allow it, or "
              "for these files\nfrom huggingface.co/Qdrant/all-MiniLM-L6-v2-onnx:\n"
              "  model.onnx  tokenizer.json  tokenizer_config.json  "
              "special_tokens_map.json  config.json\n"
              f"Put them in {folder}\nand run this again.\n"
              "Everything works without it: names are then compared by their letters.")
        return 1

    semantic._model.cache_clear()
    if not semantic.available():
        print("\nFAILED: downloaded, but it does not load (or SEMANTIC_SEARCH=off).")
        return 1
    return check(semantic)


def check(semantic) -> int:
    names = ["RBI Key Lending Rate", "Savings Deposit Rate", "Nifty 50"]
    print("\nTest: how close is each to 'Policy Repo Rate'?")
    for name, value in zip(names, semantic.similarity("Policy Repo Rate", names)):
        print(f"  {value:.2f}  {name}")
    print("\nOK. Nothing else to do: the next run uses it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
