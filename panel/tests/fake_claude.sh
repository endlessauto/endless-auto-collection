#!/bin/sh
echo "ARGS: $@"
[ -n "$FAKE_STDERR" ] && echo "$FAKE_STDERR" >&2
[ -n "$FAKE_SLEEP" ] && sleep "$FAKE_SLEEP"
exit "${FAKE_EXIT:-0}"
