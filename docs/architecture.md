# TechInsight 設計の説明

## 1. Decisions

この文書では、提出物を 2 つのversionに分けて呼ぶ。

- v1: 試験要項のタスク 1〜3 を満たす版。`main` branch にあり、`docker compose up` で起動する。採点の対象。
- v2: v1 を基にした追加の提出。より大きな規模を想定したデータ基盤の構成を、別の branch で実装する。

### 1-1. 記事モデルデータ更新から vector 更新処理の技術選定

- 確定事項: v1 は「PostgreSQL の中で非同期」にする。
	- 記事の保存を先に commit し、別の process (embedding worker) が後から vector を作成。vector は同じ PostgreSQL の pgvector に置く。
- 変更検出: 通知ではなく状態の比較で行う。記事の本文の hash と、vector を計算したときの hash が違う記事を、worker がこのフィルタ条件で抽出。WAL も trigger も使わない。
- 理由:
    - 変更の取りこぼしが起きない。worker が止まっても、再開したときに hash の違う記事が残っているので、同じ処理で追いつく。
    - embedding model の読み込みに失敗しても、記事の作成と編集は成功する。止まるのは検索への反映だけになる。
    - 試験要項の「Database: PostgreSQL」をそのまま満たす。`docker compose up` が失敗しうる箇所は、model の取得の 1 か所が増えるだけで済む。
    - 1 万件ではこの形で足りる。件数が増えても形は変わらない。
- 受け入れたこと: 編集の直後の検索は数秒遅れる。試験要項には、編集から検索への反映までの時間の指定が無い。遅れている記事は hash の比較で API が判定できる。
- 選ばなかった案:
    - WAL からの CDC + PostgreSQL の外の vector store + 検索 service の分離: 1 万件では、この構成でないと解決できない問題が無い。service が 5〜6 個になり、起動が失敗しうる箇所が増える。
- v2 (追加の提出): v1 を基にして、WAL からの CDC・外の vector store・検索 service の分離を別の branch で実装する。この試験の規模には過剰だが、データ量と利用者が増えたとき、あるいはクラウドネイティブなデータ基盤・メッシュ型のユースケースなどを想定して、 code で示すために出す。 `docker compose up` は v1 を起動する。

### 1-2. `articles.csv` の置き場所

- 決めたこと: `data/seed/articles.csv` を repo に含める。clone して `docker compose up` を 1 回実行すれば、取り込みまで終わる。
- image の build には含めない。compose が read-only で mount する。

### 1-3. AI の利用の書き方

- 決めたこと: commit に `Co-Authored-By` の行は付けない。AI を使った範囲は README に書く。

### 1-4. embedding model

- 確定事項: `MongoDB/voyage-4-nano` を使う (Apache-2.0、local で実行、API key 不要)。
    - 版: `587d8d6dcaec029a9779c2098d6af020e4a07c01` に固定する。
    - 次元: 1,024。model の標準は 2,048 で、先頭の 1,024 を使い、長さを 1 にそろえ直す。列は `vector(1024)`。
    - 置き場所: model の file は Docker image に入れる。実行時に外へ通信しない。
    - 検索文と本文には、それぞれ model の公式の接頭辞を付ける。vector にするのは本文 (`content`) だけで、題は含めない。
- 理由: 配布された本文で 4 つの model を比べた。英語と日本語それぞれ 40 問、上位 10 件のうちテーマが合った件数 (各 400 件中)。

| model | 次元 | 英語 /400 | 日本語 /400 | 特定の記事 /6 問 | model 一式 |
|---|---:|---:|---:|---:|---:|
| all-MiniLM-L6-v2 | 384 | 323 | 39 | 4 | 91 MB |
| multilingual-e5-small | 384 | 242 | 250 | 5 | 488 MB |
| Qwen3-Embedding-0.6B | 1,024 | 267 | 275 | 4 | 1,203 MB |
| **voyage-4-nano** | **1,024** | **355** | **345** | **6** | **700 MB** |

- 次元を 1,024 にした理由: 512 では特定の記事 6 問のうち 2 問が上位 5 件に入らなかった。2,048 にしても改善が続かず、容量はほぼ倍になる。
- 検索の方法: 索引なしの全件比較 (`ORDER BY embedding <=> $1, id LIMIT 10`)。1 万行で DB の実行時間の中央値は 21.0 ms。
- 受け入れたこと: multilingual-e5-small より model が約 212 MB 大きく、検索文の変換が約 20 ms 長い。
- 注意: 正解はこの比較のために決めた物で、試験要項に検索精度の基準は無い。数値は model 単体の検証の結果で、提出版を通した確認はまだしていない。
- 切り替える条件: model の同梱や採点者の環境での起動に問題が残るときは、`multilingual-e5-small` (384 次元) にする。列と全 vector を作り直す。

## 確認した環境 (2026-12-18)

| 物 | version |
|---|---|
| Docker Compose | v5.1.2 (OrbStack) |
| Node | v25.9.0 |
| Python | 3.14.3 |
| uv | 0.11.16 |
