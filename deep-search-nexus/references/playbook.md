# 实战手册（Playbook）

## 场景 A：找某个视频/UP主的链接

```bash
# 1. 先 probe（本会话首次）
python3 scripts/nexus.py probe

# 2. 有明确特征词 → search，多语种
python3 scripts/nexus.py search "仮面ライダーゼッツ 徹底批判" --langs ja,zh,en --json

# 3. 拿到视频ID → noembed 确认标题/频道（search 已自动做硬门）
python3 scripts/nexus.py meta u-Bu48Sip2Q

# 4. 要播放量/日期 → 唯一需额度的动作，最后用
firecrawl scrape "https://www.youtube.com/watch?v=u-Bu48Sip2Q" -o /tmp/v.json --json
```

## 场景 B：穷尽搜某人本人的采访视频（实战：黄正利）

```bash
python3 scripts/nexus.py deep "黄正利" \
  --variants "黄正利,Hwang Jang Lee,황정리,ファン・ジャンリー,黄正利 腿王" \
  --intents "采访,interview,인터뷰,インタビュー,다큐" \
  --langs zh,en,ja,ko \
  --authoritative "KBS,Kung Fu Kingdom,한국문화원,근황올림픽" \
  --limit 40 --json > /workspace/黄正利采访_scan.json
```

输出含 findings（线索+已验证视频）、omissions（噪声剔除/未确认ID）、residual_risks（权威白名单需人工确认）。
实战中此矩阵从 6 条扩到 11 条已验证本人采访，含 `f2Vxkrjk-Aw` 等。

## 场景 C：省配额的连续调研

引擎默认全走零额度通道 + 磁盘缓存。观察节省量：
```bash
python3 scripts/nexus.py cache        # 看 entries/hits/misses
python3 scripts/nexus.py search "同一关键词"  # 24h 内二次命中缓存，不重复请求
python3 scripts/nexus.py cache --clear       # 需要刷新时清理
```

## 场景 D：音译名搜不到

"马鲁奇"搜不到 → 从封面/截图反推原文 `まるっちーの` → 用原文重搜。
不要死磕音译变体，中文二次译名在索引里通常不存在。

## 交付三件套检查（每次深度搜索结论都要带）

1. **evidence**：每条结论的通道/HTTP/len/cached
2. **omissions**：试了什么、哪些被过滤/未覆盖、矩阵覆盖率
3. **residual_risks**：权威判断需人工确认、非 YouTube 平台待单独核验

禁止只报"找到 N 条"就交差（#36）。
