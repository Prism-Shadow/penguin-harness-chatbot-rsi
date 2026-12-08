"""Execute exported candidate code with only a dialogue stream and an isolated Python runtime."""
import json
import sys

from bot import Bot


def main():
    request = json.load(sys.stdin)
    answers, routed = [], []
    for history in request["fixed"]:
        bot = Bot()
        answers.append(bot.reply(history.copy()))
        routed.append(getattr(bot, "last_module", "bot"))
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
    if any(not isinstance(name, str) or not name or len(name) > 64 for name in routed):
        raise ValueError("Malformed route attribution")
    json.dump({"fixed": answers, "live": live, "routed": routed}, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
