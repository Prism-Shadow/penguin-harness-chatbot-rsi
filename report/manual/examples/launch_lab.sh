launch_lab() {
  sudo python3 -B "$CONTROL_SOURCE/controller/launch_wsl.py" \
    --optimizer "$OPT_USER" --evaluator "$EVAL_USER" \
    --source "$OPT_SOURCE" --source-tag "$RSI_TAG" \
    --optimizer-root "$OPT_RUNS" --evaluation-root "$EVAL_RUNS" \
    --sealed "$SEALED" --token-file "$DEV_TOKEN" \
    --preflight "$PREFLIGHT" --run-id "$RUN_ID" \
    --parallel 4 --passes 4 --requests 256 "$@"
}
launch_lab --check-only
