"""Execute exported candidate code with only a dialogue stream and an isolated Python runtime."""
import json
import sys

from bot import Bot


def main():
    request = json.load(sys.stdin)
    answers = []
    for history in request["fixed"]:
        answers.append(Bot().reply(history.copy()))
    live = []
    for users in request["live"]:
        bot, history, replies = Bot(), [], []
        for user in users:
            history.append(user)
            reply = bot.reply(history.copy())
            replies.append(reply)
            history.append(reply)
        live.append(replies)
    if any(not isinstance(text, str) or len(text) > 1500 for text in answers + [r for turns in live for r in turns]):
        raise ValueError("Malformed or excessive reply")
    json.dump({"fixed": answers, "live": live}, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
