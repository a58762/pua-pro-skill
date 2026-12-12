#!/bin/bash
# R17 find-skills 多查询词搜 harness 类技能（零 WB 算力）
OUT=/workspace/r17_find_raw.txt
: > $OUT
for q in "harness" "agent harness" "harness engineering" "context engineering" "context compaction" "subagent orchestration" "agent reliability" "self improving agent" "agent evaluation" "skill creator" "tool schema" "agent evals" "hooks agent" "scaffold agent" "verification agent" "prompt compression" "context window" "agent memory"; do
  echo "=== QUERY: $q ===" >> $OUT
  timeout 45 npx --yes skills find "$q" 2>&1 | sed 's/\x1b\[[0-9;]*m//g' | grep -E "@|skills.sh" >> $OUT
  echo "" >> $OUT
done
echo DONE >> $OUT
