# 多语言多语种策略（15 语区）

> 纪律 #3：跨语区并行，单语种换词 ≤2 轮必换语种。均匀取样保证广度（不能前 N 条都来自同一语区）。

## 一、15 语区代码

`zh, en, ja, ko, ru, de, fr, es, pt, hi, tr, vi, id, th, ar`
（中/英/日/韩/俄/德/法/西/葡/印地/土/越/印尼/泰/阿）

## 二、语言→引擎默认映射（LANG_ENGINE）

| 语种 | 默认引擎顺序 | 理由 |
|---|---|---|
| zh | baidu, sogou, bing | 中文索引 + 微信/PTT 转载 |
| ja | bing, naver, yandex | Niconico/5ch 直连断，靠索引；Naver 收录日文 YouTube |
| ko | naver, bing | Naver 是韩国最强索引 |
| ru | yandex, bing | Yandex 俄语索引 |
| de/fr/es/pt/id | ecosia, bing | 欧洲语境 + Bing 补充 |
| hi/tr/vi/th/ar | bing / yandex | 覆盖为主 |

## 三、名字变体构造法（搜人/搜特定视频，deep 用）

同一对象的多语种写法要列全，这是 `deep --variants` 的核心输入：

**以黄正利为例**（实战验证）：
```
zh: 黄正利 / 黃正利 / 黄正利 腿王 / 腿王 黄正利 / 黄正利 九段
en: Hwang Jang Lee / Hwang Jang-Lee / Hwang Jeong-ri / Silver Fox Hwang
ko: 황정리 / 황정리 인터뷰
ja: 黄正利 / ファン・ジャンリー / ワン・ジャンリー
ru: Хван Чан Ли
```

**构造原则**：
1. 先想本名原文（韩国人→韩文名优先，别只用英文）
2. 加绰号/头衔（腿王、Silver Fox）
3. 加语种转写（日文片假名、俄文西里尔）
4. 加繁简/旧译

## 四、意图词构造法（deep --intents）

区分"本人受访"vs"解说二创"，按场景列意图词：
```
采访场景: 采访 / 专访 / interview / exclusive interview / 인터뷰 / インタビュー / интервью
评价场景: 评价 / 评测 / 批判 / review / 問題点 / 感想
纪录片  : documentary / 다큐 / ドキュメンタリー
```

## 五、语义过滤（#58 反 gaming）

`deep` 默认开启语义过滤：
- **强信号**（名字/绰号/头衔命中）→ 直接放行
- **弱信号**（采访/评价等意图词）→ 需配合权威来源（白名单）才放行
- **非视频链接** → 保留为线索交人工判断
- **纯噪声**（Forex/舞蹈/泛 interview 等）→ 剔除并记 omission

用 `--no-filter` 可关闭（只要原始线索时）。

## 六、均匀取样算法

`deep --limit N` 不是取前 N 条，而是每轮从每个语区各取一条，轮询直到 N 条，保证语区覆盖广度。
矩阵总组合数记入 omissions（如"矩阵=64 组合，实跑=24 查询"），透明说明覆盖与遗漏。
