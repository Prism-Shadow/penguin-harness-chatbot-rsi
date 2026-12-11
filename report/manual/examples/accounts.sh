OPT_USER=rsiopt
EVAL_USER=rsieval
sudo -v
id "$OPT_USER" >/dev/null 2>&1 ||
  sudo adduser --disabled-password --gecos '' "$OPT_USER"
id "$EVAL_USER" >/dev/null 2>&1 ||
  sudo adduser --disabled-password --gecos '' "$EVAL_USER"
a=$(id -u "$OPT_USER"); b=$(id -u "$EVAL_USER")
test "${a:-0}" -gt 0 && test "${b:-0}" -gt 0 && test "$a" != "$b" &&
  echo "Account checks passed"
OPT_HOME=$(getent passwd "$OPT_USER" | cut -d: -f6)
EVAL_HOME=$(getent passwd "$EVAL_USER" | cut -d: -f6)
RUN_ID=chatbot-rsi-01
RSI_TAG=rsi-swarm-v1
