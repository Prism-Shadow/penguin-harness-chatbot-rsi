"""Capture the report's public benchmark example with a local Chromium browser."""
import argparse
from html import escape
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CASE_ID = "development-pair-reference-004-b"
WIDTH, HEIGHT = 886, 383


def replay():
    sys.path.insert(0, str(ROOT / "results" / "bot-final"))
    from bot.bot import Bot

    cases = json.loads((ROOT / "benchmark" / "development.json").read_text(encoding="utf-8"))
    case = next(row for row in cases if row["id"] == CASE_ID)
    history, question = case["history"], case["prompt"]
    answer = Bot().reply(tuple([*history, question]))
    return history[-2], history[-1], question, answer


def replay_page(previous, acknowledgement, question, answer):
    # Emphasis is markup only. The displayed turns come verbatim from the run.
    result = escape(answer)
    for phrase in ("203室", "50元"):
        if phrase not in answer:
            raise ValueError(f"Unexpected reply for {CASE_ID}: {answer}")
        result = result.replace(phrase, f"<strong>{phrase}</strong>")
    return f"""<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Chatbot-RSI · 本地回放</title>
<style>
:root {{
  --ink: #3d4a5c;
  --paper: #faf9f7;
  --user-blue: 66, 106, 143;
  --sage: 168, 197, 184;
  --border: rgba(61, 74, 92, .10);
}}
* {{ box-sizing: border-box; }}
body {{
  width: {WIDTH}px; height: {HEIGHT}px; margin: 0; color: var(--ink); background: var(--paper);
  font-family: "SimSun", "Songti SC", "FandolSong", "Noto Serif CJK SC", serif;
}}
main {{
  height: calc(100% - 12px); margin: 5px 6px 7px; display: flex; flex-direction: column;
  border: 1px solid var(--border); border-radius: 24px; overflow: hidden; background: #fff;
  box-shadow: 0 2px 8px rgba(61, 74, 92, .04);
}}
header {{
  margin: 0 27px; padding: 15px 0 13px; border-bottom: 1px solid var(--border);
}}
header strong {{
  display: block; font: 400 24px/1.35 "SimHei", "FandolHei", "Noto Sans CJK SC", sans-serif;
}}
header small {{ display: block; color: #616a74; font-size: 16px; font-weight: 400; margin-top: 2px; }}
article {{ display: grid; align-content: space-between; flex: 1; gap: 11px; padding: 17px 27px 21px; }}
.turn {{ display: flex; gap: 10px; align-items: end; }}
.outgoing {{ flex-direction: row-reverse; }}
.avatar {{
  position: relative; flex: 0 0 34px; height: 34px; border-radius: 50%;
  display: grid; place-items: center; border: 1px solid var(--border);
  background: rgba(var(--sage), .29); color: var(--ink);
  font: 600 13px Consolas, monospace;
}}
.outgoing .avatar {{ background: rgba(var(--user-blue), .15); color: #42617c; }}
.person::before, .person::after {{ content: ""; position: absolute; background: currentColor; }}
.person::before {{ width: 8px; height: 8px; border-radius: 50%; top: 7px; }}
.person::after {{ width: 15px; height: 8px; border-radius: 9px 9px 4px 4px; top: 17px; }}
.bubble {{
  width: fit-content; max-width: calc(100% - 44px); margin: 0; padding: 7px 15px;
  border-radius: 17px 17px 17px 6px; background: #f5f6f4;
  font-size: 22px; font-weight: 400; line-height: 1.46; color: #2d3948;
}}
.outgoing .bubble {{ border-radius: 17px 17px 6px 17px; background: rgba(var(--user-blue), .10); }}
.question .bubble {{ font-size: 24px; font-weight: 500; }}
.answer .bubble {{ font-size: 24px; background: rgba(var(--sage), .32); }}
.answer strong {{ font-weight: 500; color: #2e5246; white-space: nowrap; }}
</style>
<main>
  <header>
    <div><strong>社团器材借用</strong><small>前文提到三脚架和收音麦的领取地点与押金</small></div>
  </header>
  <article aria-label="公开开发题节录">
    <div class="turn outgoing" aria-label="用户">
      <span class="avatar person" aria-hidden="true"></span><p class="bubble">{escape(previous)}</p>
    </div>
    <div class="turn" aria-label="程序的历史答复">
      <span class="avatar" aria-hidden="true">&lt;/&gt;</span><p class="bubble">{escape(acknowledgement)}</p>
    </div>
    <div class="turn outgoing question" aria-label="用户">
      <span class="avatar person" aria-hidden="true"></span><p class="bubble">{escape(question)}</p>
    </div>
    <div class="turn answer" aria-label="程序的本次答复">
      <span class="avatar" aria-hidden="true">&lt;/&gt;</span><p class="bubble">{result}</p>
    </div>
  </article>
</main>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", required=True, type=Path, help="Path to Chrome or Edge")
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "assets" / "motivation_replay.png")
    args = parser.parse_args()
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    previous, acknowledgement, question, answer = replay()
    with TemporaryDirectory(prefix="chatbot-rsi-replay-") as work:
        directory = Path(work)
        html = directory / "replay.html"
        html.write_text(replay_page(previous, acknowledgement, question, answer), encoding="utf-8")
        screenshot = directory / "replay.png"
        subprocess.run([
            str(args.browser), "--headless", "--no-first-run", "--disable-background-networking",
            f"--user-data-dir={directory / 'profile'}", f"--window-size={WIDTH},{HEIGHT}",
            "--force-device-scale-factor=2", "--hide-scrollbars",
            f"--screenshot={screenshot}", html.as_uri(),
        ], check=True, timeout=45, capture_output=True)
        output.write_bytes(screenshot.read_bytes())
    print(f"{CASE_ID}: {answer}")


if __name__ == "__main__":
    main()
