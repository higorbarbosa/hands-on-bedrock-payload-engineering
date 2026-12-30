set -eo pipefail
python3 code/setup.py audit | awk '/starts/{print} /PAYLOADPILOT_RESULT/{i++} END {print "Model responses:",i+0}'
