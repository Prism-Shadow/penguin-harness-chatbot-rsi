"""Generate all 5 bilingual report figures and compile the Chinese and English 5-page PDFs."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(cmd: list[str], cwd: Path = HERE) -> None:
    subprocess.run(cmd, cwd=str(cwd), check=True)


def main() -> None:
    run([sys.executable, "make_figures.py"], cwd=HERE)
    for tex in ("Chatbot-RSI-v1.0-Report-ZH-CN.tex", "Chatbot-RSI-v1.0-Report-EN.tex"):
        for _ in range(2):
            run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", tex], cwd=HERE)
        stem = Path(tex).stem
        for ext in (".aux", ".log", ".out"):
            aux_file = HERE / f"{stem}{ext}"
            if aux_file.exists():
                aux_file.unlink()
    print("Built bilingual figures and PDF reports in report/ successfully.")


if __name__ == "__main__":
    main()
