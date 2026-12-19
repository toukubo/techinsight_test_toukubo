


## テーブル一覧

| テーブル名 | 役割 |
|---|---|
| `articles` | 記事本体を管理するテーブル（1 記事 1 行）。 |
| `article_embeddings` | 記事ごとのベクトルを管理するテーブル（1 記事 1 行。ベクトル未作成の記事は行を持たない）。 |

## articles

| 列 | 型 | NULL | 説明 |
|---|---|---|---|
| `id` | `SERIAL` | `NOT NULL` | 主キー（自動採番）。配布 CSV の ID（1〜1000）をそのまま取り込み、次回採番値は 1001 から開始する。 |
| `title` | `TEXT` | `NOT NULL` | 記事タイトル。 |
| `content` | `TEXT` | `NOT NULL` | 記事本文。ベクトル化の対象は本列のみ。 |
| `author` | `TEXT` | `NOT NULL` | 著者名。 |
| `category` | `VARCHAR` | `NOT NULL` | カテゴリ。DB 側では通常の文字列列とし、enum 型や CHECK 制約は設けない。許可値（`AI/ML` / `Backend` / `Frontend` / `DevOps` の 4 値）の検証は API 層（Pydantic）で行う。 |
| `published_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL` | 公開日時。タイムゾーン表記のない配布 CSV の日時は、`Asia/Tokyo`（`+09:00`）として取り込む。 |
| `content_hash` | `TEXT` | `NOT NULL` | 生成列（`GENERATED ALWAYS AS (md5(content)) STORED`）。現在本文の MD5 ハッシュ（アプリからの直接書き込み不可）。ワーカーが `article_embeddings.content_hash` と比較し、再計算対象の記事を抽出する。 |
| `search_tsv` | `TSVECTOR` | `NOT NULL` | 生成列（`GENERATED ALWAYS AS (setweight(to_tsvector('english', title), 'A') \|\| setweight(to_tsvector('english', content), 'B')) STORED`）。キーワード検索用。タイトルにラベル A、本文にラベル B を付与し、`ts_rank` の PostgreSQL 既定値（A = 1.0、B = 0.4）で順位付けする。詳細は tsvector column の節を参照。 |

**キー**

- 主キー: `PRIMARY KEY (id)`

**インデックス**

| インデックス名 | 対象 | 用途 |
|---|---|---|
| `ix_articles_published_at_id` | `(published_at DESC, id DESC)` | 記事一覧の固定ソート（公開日時の降順、同一日時は ID の降順）およびページング用。カテゴリ絞り込み時にも利用。 |
| `ix_articles_search_tsv` | `USING gin (search_tsv)` | キーワード検索用の GIN インデックス。 |


### search_tsv tsvector column 
- column name
    - search_tsv
- 用途
    - full text searchをpostgres の標準機能で実装する。
    - generated columnであり、値はposgresによって機械生成される。
- sql標準ではない
- 要件より、言語は`english`のみ対応
- articles の title,contentカラムに重みを設定
- GIN インデックスを設定

## article_embeddings

| 列 | 型 | NULL | 説明 |
|---|---|---|---|
| `article_id` | `INTEGER` | `NOT NULL` | 主キー兼 `articles(id)` への外部キー（`ON DELETE CASCADE` 指定）。 |
| `embedding` | `VECTOR(1024)` | `NOT NULL` | 本文から算出した 1,024 次元ベクトル。 |
| `content_hash` | `TEXT` | `NOT NULL` | ベクトル算出時点の本文ハッシュ。同一本文の記事を許容するため、一意制約は設けない。 |

**キー**

- 主キー: `PRIMARY KEY (article_id)`
- 外部キー: `FOREIGN KEY(article_id) REFERENCES articles (id) ON DELETE CASCADE`

**インデックス**

| インデックス名 | 対象 | 用途 |
|---|---|---|
| （なし） | `embedding` | ベクトル列へのインデックスは未設定。v1 のセマンティック検索は全件比較（`ORDER BY embedding <=> $1, id LIMIT 10`）で実行。追加条件は architecture.md 1-12. を参照。 |

- モデル名やリビジョンを保持する列は設けない（architecture.md 1-5.）。
- ワーカーによるベクトル生成の対象は、`article_embeddings` に行が存在しない記事、または `articles.content_hash` と `article_embeddings.content_hash` が不一致の記事の 2 条件のみ。5 秒間隔で確認し、1 回あたり最大 16 件を処理する（architecture.md 1-7.）。

## 操作ごとのデータ更新

| 操作 | `articles` | `article_embeddings` |
|---|---|---|
| 記事の新規作成 | 1 行挿入（`content_hash` と `search_tsv` は PostgreSQL が自動生成）。 | 作成時は行なし。後続のワーカーが 1 行挿入する。挿入完了までは一覧・キーワード検索の対象となるが、セマンティック検索にはヒットしない。 |
| 本文の編集 | 該当行の `content` を更新。`content_hash` と `search_tsv` は PostgreSQL が自動再計算。 | 即時更新なし。ワーカーがハッシュ不一致を検出し、`embedding` と `content_hash` を上書きする。反映までは旧ベクトルでセマンティック検索される。 |
| タイトルのみの編集 | 該当行の `title` を更新し、`search_tsv` のみ自動再計算。`content_hash` は不変。 | 変更なし（ベクトル再計算なし）。 |
| 著者またはカテゴリのみの編集 | 該当列のみ更新。`content_hash`・`search_tsv` ともに不変。 | 変更なし。 |
| 記事の削除 | 該当行を削除。 | `ON DELETE CASCADE` により該当行も連動削除。 |
| 同一本文の記事が 2 件存在する場合 | 2 行保持され、`content_hash` は同一値となる。片方の編集・削除は他方に影響しない。 | 記事ごとに 1 行ずつ計 2 行を保持。片方の編集・削除は他方に影響しない。 |
| ワーカーの途中停止 | 影響なし。記事の作成・編集は継続可能。 | 停止前にコミット済みの行は保持され、未処理分は行未作成またはハッシュ不一致のまま残る。再開時に通常の抽出条件で再検出・処理されるため、再実行用の別テーブルや状態管理は不要。 |
| 埋め込みモデルの変更（本試験の対象外） | 変更なし。 | 全行削除することで、ワーカーが全記事のベクトルを再作成する。次元数が変わる場合は、マイグレーションで `embedding` 列の型も変更する。 |

- 記事の一覧取得・詳細取得・検索は参照系処理であり、行の更新は発生しない。
- 1 万件規模での読み取り特性: 一覧取得は `ix_articles_published_at_id` を用いて 1 ページ分のみ走査する。キーワード検索は `ix_articles_search_tsv` を使用する。セマンティック検索は `article_embeddings` の全行（1 万行）を比較する。考え方と見直し条件は architecture.md 1-11. および 1-12. を参照。
