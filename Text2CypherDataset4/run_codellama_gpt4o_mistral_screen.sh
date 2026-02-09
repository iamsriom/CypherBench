#!/bin/bash
# Run Text2Cypher for codellama, gpt4o-mini, mistral in screen. Saves to util6/Text2CypherDataset4/from_*.
# Monitor: tail -f /home/ubuntu/util6/Text2CypherDataset4/run_text2cypher.log
# Or: screen -r text2cypher_dataset4

set -e
cd /home/ubuntu/util6/Text2CypherDataset4
LOG="run_text2cypher.log"
SCREEN_NAME="text2cypher_dataset4"

if screen -ls | grep -q "\.$SCREEN_NAME\s"; then
  echo "Screen session '$SCREEN_NAME' already running. Attach with: screen -r $SCREEN_NAME"
  echo "Or run full pipeline in that session. To restart: screen -S $SCREEN_NAME -X quit"
  exit 1
fi

echo "Starting Text2Cypher (codellama, gpt4o-mini, mistral) in screen '$SCREEN_NAME'. Log: $LOG"
screen -dmS "$SCREEN_NAME" bash -c "./run_text2cypher_dataset4.sh 0 codellama gpt4o-mini mistral 2>&1 | tee -a $LOG; echo 'Exit at' \$(date)"
echo "Attach to monitor: screen -r $SCREEN_NAME"
echo "Tail log: tail -f $LOG"
