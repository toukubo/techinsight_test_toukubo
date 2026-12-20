# TechInsight

STAR UP のコーディング試験「AI 搭載型ナレッジベース TechInsight」の提出物。技術記事 1,000 件の一覧・作成・編集・削除と、自然言語によるセマンティック検索およびキーワード検索を提供する。

## v2（このブランチ）

**このブランチ（`v2`）の README は、追加提出の v2 について記載している。採点対象は `main` ブランチの v1（タグ `v1.0`）である。** v1 の説明は [main の README](https://github.com/toukubo/techinsight_test_toukubo/blob/main/README.md)、変更点は [v1.0 と v2.0 の差分](https://github.com/toukubo/techinsight_test_toukubo/compare/v1.0...v2.0) にある。

**v2 には未対応の事項がある。また、一部の資料と確認用スクリプトは v1 の内容のままで、v2 に追従していない。** 一覧は「[v2 の未対応事項と、v2 に追従していない資料](#v2-の未対応事項とv2-に追従していない資料)」に記載した。

※ 提出の最低要件を満たす v1 と、より幅広い要件を想定した v2 がある。

事前にインストールが必要なものは Docker（Docker Compose v2）のみ。v1 と同じポートを使うため、v1 が起動中なら v1 のディレクトリで `docker compose stop` を実行し、データベースを分けるため別名のフォルダにクローンする。

```sh
git clone https://github.com/toukubo/techinsight_test_toukubo.git techinsight-v2
cd techinsight-v2
git switch v2 && docker compose up --build
```

| URL | 内容 |
|---|---|
| http://localhost:3000 | 画面（記事の一覧・検索・作成・編集・削除） |
| http://localhost:8000/docs | 記事 API（Swagger UI） |
| http://localhost:8001/docs | 検索 API（Swagger UI） |

- 起動時に、マイグレーションと初期データ（`data/seed/articles.csv`、1,000 件）の取り込みが自動で実行される。手動の操作はない。
- 初回ビルドは、埋め込みモデル（約 700 MB）をイメージに同梱する時間がイメージダウンロードに加えてかかる。
  - イメージの大きさは、検索（`search/`、埋め込みモデルを含む）が約 2.3 GB、記事 API（`backend/`、モデルを含まない）が約 0.3 GB、フロントエンドが約 0.8 GB、PostgreSQL が約 0.5 GB 。
- 一覧は、起動の直後からアクセス可能。
	- キーワード検索とセマンティック検索は、どちらも CDC ワーカーが記事を LanceDB に取り込み終えると 1,000 件すべてが対象になる。それまでの間は、検索結果が空になるか、取り込み済みの記事だけが出る。v2 では、この取り込みにかかる時間を計測していない。
- 実行時に外部への通信は行わない。API キーも不要。
- 動作を確認した環境は Apple Silicon の Mac（Docker Compose v5.1.2、OrbStack）。
  - x86-64（linux/amd64）向けの確認は v1 のイメージで行った。v2 のイメージでは確認していない。

## システム操作方法（テストシナリオ例）

1. http://localhost:3000 を開く。記事が新しい順に 20 件表示される。
2. 検索欄に `how to manage state in React` と入力し、「セマンティック」で検索する。React の状態管理に関する記事が上位に出る。
3. 同じ検索語のまま、モードを「キーワード（英語）」に切り替える。語が一致する記事だけが出る。
4. 日本語で `データベースのクエリを速くする方法` と入力し、「セマンティック」で検索する。英語の記事が出る。
5. 記事を 1 件開き、「編集」で本文を別の話題（例: Kubernetes のデプロイ）に書き換えて保存する。「保存しました。数秒後に検索へ反映されます」と表示される。
6. 数秒待ってから `deploy to Kubernetes with no downtime` （この例の場合）で検索する。編集した記事が結果に出る。
7. 「記事を投稿」で記事を作成し、詳細の「削除」で削除する。削除した記事は、一覧からすぐに消える。検索結果には、CDC ワーカーが削除を反映するまで残る（確認時は 0.47 秒後に反映）。画面は削除の直後に検索結果を読み直すため、この時点では残って見えることがある。もう一度検索すると消える。

## 検索の 2 つのモード

検索エンドポイント（`GET /search`）は、`mode=semantic`（セマンティック検索、既定）と `mode=keyword`（キーワード検索）の 2 つのモードを提供する。どちらも上位 10 件を返す。v2 では、このエンドポイントは検索 API（ポート 8001）にある。記事 API（ポート 8000）に `/search` はない。

- **セマンティック検索（`mode=semantic`）**
  - ローカルで実行する多言語の埋め込みモデル（`MongoDB/voyage-4-nano`）で、検索語と記事本文の意味の近さを比較する。日本語の検索語で英語の記事を検索できる。
  - 記事の作成・編集の後、CDC ワーカーが非同期に LanceDB のベクトルを更新する。検索への反映まで数秒の遅れがある。
  - 該当する記事がない検索語（例: `a recipe for sourdough bread`）でも、常に近い順の 10 件を返す。スコアによる足切りは行わない。
- **キーワード検索（`mode=keyword`）は英語専用**
  - LanceDB の全文検索（英語の語幹処理とストップワードの除去）を使用する。対象はタイトルと本文の先頭 200 文字である（v1 は本文全体）。
  - 配布データの記事本文は英語であり、この全文検索は日本語を分かち書きしない。そのため、**日本語の検索語では 0 件が返る**（不具合ではなく仕様である）。日本語の検索語にはセマンティック検索を使用する。
  - 英語の語形変化（例: `optimizing queries` と `query optimization`）に一致する。索引は CDC ワーカーが非同期に更新するため、セマンティック検索と同じく、編集から検索への反映まで数秒の遅れがある。
- **日本語のキーワード検索**: v2 では未対応である。v1 で想定した PostgreSQL の拡張（`PGroonga` または `pg_bigm`）は、LanceDB の全文検索には適用できない。

## データ

- 配布 CSV の `published_at` にはタイムゾーンの指定がない。日本時間（JST、`+09:00`）として取り込む。画面と API も、日時を常に日本時間で扱う。
- 初期データは、`articles` テーブルが空のときだけ取り込む。再起動しても、画面から行った作成・編集・削除は残る。
- 初期データからやり直す場合は、次のコマンドでデータベースのボリュームを削除してから起動する。

```
docker compose down -v
docker compose up --build
```

## テスト

自動テストは 2 か所にある。記事 API（`backend/tests`）は 25 件で、実際の PostgreSQL（アプリとは別のテスト用データベース）に対して実行する。検索側（`search/tests`）は 8 件（引数の違いを数えると 10 ケース）で、ネットワークのないコンテナで実行する。

```
docker compose --profile test run --rm test pytest
docker compose --profile test run --rm --build search-test pytest
```

- 記事 API のテストは、`docker compose up --build` を一度実行した後に実行する。新しいボリュームで先にテストを実行すると、その後の起動で CDC ワーカーが動かなくなる（下の「起動と CDC ワーカー」を参照）。
- PostgreSQL → CDC ワーカー → LanceDB を通しで確認する自動テストはない。通しの確認は手作業で行い、結果を [docs/v2_architecture.md](docs/v2_architecture.md) の「4. 動作確認」に記載した。

稼働中の v1 または v2 に対して、検索の精度と反映時間を計測するスクリプトがある（Python の標準ライブラリのみで動く）。計測の最後に、一時的な記事を 1 件作成・編集・削除する。

```
python3 eval/run_eval.py --search-url http://localhost:8001 --article-url http://localhost:8000
```

`scripts/crud_check.py` と `scripts/search_check.py` は v1 用のままである。v2 では検索の呼び出しが 404 になり、最後まで実行できない（下の一覧を参照）。

## ドキュメント

| ファイル | 内容 |
|---|---|
| [docs/v2_architecture.md](docs/v2_architecture.md) | v2 の設計。v1 からの変更点、自作 CDC が扱う範囲と復旧の条件、動作確認、10 万件での計測結果 |
| [docs/db_design.md](docs/db_design.md) | 簡易 DB 設計書。テーブル、インデックス、初期データの取り込み、日時の扱い |
| [docs/api_design.md](docs/api_design.md) | 簡易 API 設計書。詳細は [docs/api.html](docs/api.html)（ReDoc）と [docs/openapi.json](docs/openapi.json)。**v1 の内容のままで、v2 の検索 API（ポート 8001）を反映していない** |
| [docs/implementation_notes.md](docs/implementation_notes.md) | 実装内容の説明（UI/UX、DB、チーム開発、保守・拡張性、その他の 5 つの観点） |
| [docs/architecture.md](docs/architecture.md) | 設計の判断と理由、ディレクトリ構成、想定する規模ごとの変更点 |
| [docs/requirements.md](docs/requirements.md) | 要件と機能の一覧、実装しなかった機能とその理由、導入を検討する条件 |
| [検索評価](docs/search_evaluation.md) | 34 問で比較した v1・v2 の検索精度、編集の反映時間、応答時間 |
| [docs/test_list.md](docs/test_list.md) | テストの一覧、書かなかったテストとその理由、画面の確認手順。**v1 の内容のままで、v2 のテストを反映していない** |

## ディレクトリ

```
backend/      FastAPI（Python 3.12）。記事 API、マイグレーション、CSV の取り込み、テスト。埋め込みモデルは含まない
search/       FastAPI（Python 3.12）。CDC ワーカー、LanceDB の読み書き、検索 API、テスト。埋め込みモデルを含む
frontend/     Next.js（TypeScript / React）
eval/         検索評価の 34 問と計測スクリプト
data/seed/    配布された articles.csv。イメージには含めず、Compose が読み取り専用でマウントする
docs/         設計書と説明
scripts/      稼働中のアプリに対する確認用スクリプト（v1 用のまま）と、件数を増やした CSV を作るスクリプト
compose.yaml  db / migrate / api / cdc-worker / search / frontend の 6 つのサービス（migrate は起動時だけ動く）と、テスト用の 2 つのサービス
```

## 制限事項

- 手元の閉じた環境での利用を前提としている。ログインと権限の確認はなく、画面に接続できる人は誰でも記事を変更できる。
- データベースのパスワードは `compose.yaml` に記載した固定値である。データベースのポートはホストに公開していない。
- キーワード検索は英語専用である（上記）。
- 画面は PC のブラウザを対象としている。

## v2 の未対応事項と、v2 に追従していない資料

v2 は追加提出であり、Docker Compose で動くローカル構成の範囲で実装と確認を行った。以下には対応していない。設計として範囲の外に置いた事項（本文が TOAST に格納された記事の更新、再試行と自動の再構築、`backend/` と `search/` の定義の重複）と復旧の条件は、[docs/v2_architecture.md](docs/v2_architecture.md) の 2. と 3. に理由を記載した。

### v2 に追従していない資料とスクリプト

次の資料とスクリプトは v1 の内容のままである。v2 の実装は反映していない。

| 対象 | v2 との違い |
|---|---|
| [docs/test_list.md](docs/test_list.md) | テストを 40 件と記載し、v2 で削除した `backend/tests/test_worker.py` と `backend/tests/test_search_api.py` を含む。`search/tests`、`backend/tests/test_seed.py` に追加した取り込みの再開のテスト、`eval/test_search_quality.py` の記載がない |
| [docs/api_design.md](docs/api_design.md)、[docs/openapi.json](docs/openapi.json)、[docs/api.html](docs/api.html) | 記事 API（ポート 8000）に `GET /search` がある前提で書かれている。v2 の検索 API（ポート 8001）の仕様がない。v2 の検索 API の仕様は、起動後に http://localhost:8001/docs で確認できる |
| `scripts/crud_check.py`、`scripts/search_check.py` | 接続先が 1 つ（既定は `http://localhost:8000`）で、そこへ `/search` を呼ぶ。v2 では 404 になり、最後まで実行できない |

### 起動と CDC ワーカー

- **テストを先に実行すると、CDC ワーカーが動かなくなる**: レプリケーションスロット `articles_slot` は、PostgreSQL のクラスタ全体で 1 つである。新しいボリュームで、`docker compose up` より先に記事 API のテストを実行すると、スロットがテスト用データベースの側に作られる。その後に起動しても、CDC ワーカーはこのスロットを読めない。コードを読んで見つけた問題で、再現は確認していない。この状態になった場合は、`docker compose down -v` の後に `docker compose up --build` で作り直す。
- **起動直後のキーワード検索**: 初回の起動で、CDC ワーカーが最初の取り込みと全文検索の索引の作成を終える前にキーワード検索を呼ぶと、空の結果ではなく HTTP 500 が返る場合がある。これもコードを読んで見つけた問題で、再現は確認していない。
- **CDC ワーカーは、止まると自動では再開しない**: ワーカーには、終了シグナル（`SIGTERM`）の処理と、例外の後の再試行がない。`compose.yaml` にも再起動の設定（`restart:`）がない。データベースとの接続が一時的に切れた場合や、扱っていない種類の変更（例: `TRUNCATE articles`）を受け取った場合、ワーカーは停止する。その間も記事 API は動き、検索は停止前の内容を返す。`TRUNCATE` の場合は、再起動しても同じ変更を読んで再び停止する。

### 検索用のデータ（LanceDB）

- **ベクトル索引を作成していない**: v2 のセマンティック検索も、v1 と同じく全件との比較である（IVF-PQ や HNSW の索引はない）。10 万件での計測値は、この方式での値である。
- **全文検索の索引を毎回作り直す**: CDC ワーカーは、変更を 1 回処理するたびに、全文検索の索引を全件分作り直す。件数が多い状態で編集が続く場合の負荷は計測していない。
- **定期的な整理がない**: 更新と削除で増える断片ファイルの圧縮（`optimize()`）と、旧バージョンの削除は実装していない。
- **保存先は単一ホストの共有ボリュームである**: 書き込みは CDC ワーカーだけ、検索 API は読み取り専用で、同じボリュームを共有する。複数のホストでの構成は確認していない。

### PostgreSQL に残っている v1 の構造

- v2 の PostgreSQL には、v1 のマイグレーションで作られる pgvector の拡張、`article_embeddings` テーブル、`search_tsv` 列（生成列）とその GIN 索引が残っている。v2 の検索はこれらを使わない。ただし、記事を書き込むたびに `search_tsv` と GIN 索引の更新が行われる。
- `search/` のイメージは CDC ワーカーと検索 API で共有するため、検索 API のコンテナにも PostgreSQL のドライバ（`psycopg`）が入っている。検索 API はこれを import せず、接続先（`DATABASE_URL`）も受け取らない。

## AI を利用した範囲

独自に開発したハーネスで作業手順と確認結果を管理し、生成 AI をコパイロットとして利用した。設計案の比較、実装、テスト、動作検証、文書作成の一部を AI に依頼した。[実装内容の説明](docs/implementation_notes.md#開発時の-ai-利用)に、判断と作業の分担を記載した。
