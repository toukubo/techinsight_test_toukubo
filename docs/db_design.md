# DB 設計

## テーブル一覧

| テーブル名 | 役割 |
|---|---|
| `articles` | 記事本体を管理するテーブル（1 記事 1 行）。 |
| `article_embeddings` | 記事ごとのベクトルを管理するテーブル（1 記事 1 行 = 1:1。ベクトル未作成の記事は行を持たない）。 |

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


### category を文字列型とした理由

- `category` は 4 値だが、PostgreSQL の enum 型も、別テーブルも使わない。
- 値検証は API 層の責務とした。型は `Literal["AI/ML", "Backend", "Frontend", "DevOps"]`（`backend/app/domain/article.py`）であり、4 値以外の入力は `422` となる。
- CSV の取り込みも、作成 API と同じ Pydantic モデル（`ArticleCreate`）で全行を検証する。そのため、API を通らない経路から 4 値以外が入ることはない。
- enum 型を使わない理由: PostgreSQL の enum 型は値の削除が難しく、値を変えるたびにマイグレーションの作業が発生する。文字列列であれば、値を増やすときの変更は `Literal` の 1 行で済む。

### search_tsv tsvector column 
- column name
    - search_tsv
- 用途
    - full text searchをpostgres の標準機能で実装する。
    - generated columnであり、値はpostgresによって機械生成される。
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

## 初期データの取り込み（`articles.csv`）

### v2 での変更

v2 では CSV 全行を検証した後、最大 10,000 行ずつ別のトランザクションで取り込む。標準の 1,000 行は 1 回で取り込む。検証エラーなら 1 件も保存しない。

- 複数回に分ける場合、取り込み中だけ PostgreSQL に `seed_progress` を置く。検証済みデータのハッシュと次の行位置を記事と同じトランザクションで記録し、最終回でテーブルを削除する。中断時は同じ内容の CSV で再開できる。完了後の再起動では利用者による編集や削除を維持する。
- CDC ワーカーはコミット済みの変更を読み、LanceDB への反映と全文索引の更新に成功した後でレプリケーションスロットを進める。途中で落ちると、最後に進めた位置以降の処理をやり直す。分割は初期投入に限られ、他の経路で作られた大きなトランザクションは分割しない。

### v1 の取り込みの流れ

- Compose の `migrate` サービスが、`docker compose up` のたびに、マイグレーションに続けて取り込み処理（`python -m app.seed`）を実行する。API とワーカーは、この処理が正常終了してから起動する。
- CSV の全行を、作成 API と同じ Pydantic モデル（`ArticleCreate`）で検証する。検証を通った行を一時テーブルへ `COPY` で一括投入し、そこから `articles` へ挿入する。
- 全体を 1 つのトランザクションで実行する。不正な行が 1 行でもあれば、その行番号を表示して停止し、1 件も保存しない。
- CSV の ID（1〜1000）を保持して取り込み、採番を最大 ID の次（1001）へ進める。
- 取り込み処理はベクトルを作成しない。ベクトルは、起動後にワーカーが未作成の記事を検出して作成する。

### v1 の 2 回目以降の起動

- 取り込み処理は起動のたびに実行されるが、`articles` が空のときだけ CSV を取り込む。
- そのため、利用者が記事を編集・削除した後に再起動しても、その変更は残る。
- 全記事を削除してから再起動した場合だけ、CSV の内容がもう一度取り込まれる。
- 取り込みの履歴を持つテーブルは作らない。取り込むファイルが 1 つで、取り込みが 1 回だけのこの規模では不要と判断した。取り込むファイルが複数になり、繰り返し届くようになった時点で追加する。

### 日時のタイムゾーン（`published_at`）

- `published_at` が DB に入る経路は 2 つある。CSV の取り込みと、作成 API（画面からの記事作成）である。
- 2 つの経路で日時の扱いが揃っていないと、同じテーブルの中に 9 時間ずれた記事が混ざる。そのため、どちらの経路でも「タイムゾーン付きの日時にしてから DB に保存する」という 1 つの規則に統一した。
- CSV の取り込み: 配布 CSV の `published_at` にはタイムゾーンの指定がない（例: `2025-09-19 22:00:00`）。試験要項にも指定がないため、日本時間（`Asia/Tokyo`、`+09:00`）として読む。取り込み処理が Python 側で `+09:00` を付けてから DB に渡す。DB のセッションの既定のタイムゾーン（コンテナでは UTC）には依存しない。
- 作成 API: `published_at` が無いリクエストには、サーバーが作成時刻を `+09:00` で設定する。画面のフォームに日時の入力欄はない。値を指定する場合はオフセット付きの値だけを受け付け（Pydantic の `AwareDatetime`）、オフセットの無い値は `422` を返す。オフセットの無い値を DB に渡すと、DB のタイムゾーン（UTC）の時刻として保存され、取り込んだデータと 9 時間ずれるためである。
- 編集（`PATCH`）は `published_at` を変更しない。
- 日本には夏時間が無いため、オフセットは常に `+09:00` で固定してよい。
- 読み出し: API は日時を常に `+09:00` 付きの ISO 8601（例: `2025-09-19T22:00:00+09:00`）で返す。画面は `Asia/Tokyo` を指定して表示するため、ブラウザのタイムゾーンによらず CSV と同じ時刻が表示される。

### 件数が 1 万件になった場合（見積もり、未計測）

- 配布 CSV は 1,000 行で約 419 KB（1 行あたり約 420 バイト）である。1 万行でも約 4 MB にとどまる。
- 挿入は `COPY` による一括投入であり、1 万行でも 1 秒未満と見積もっている。この値は見積もりであり、v1 では計測していない（architecture.md 1-11.）。
- 時間がかかるのは挿入ではなく、各記事のベクトルの計算である（1,000 件で約 30 秒、architecture.md 1-7.）。
- そのため、取り込み処理はベクトルの計算を待たずに終了する。アプリはすぐに起動し、記事の一覧・作成・編集・キーワード検索は使える状態になる。セマンティック検索の対象は、ワーカーがベクトルを作成した記事から順に増える。
