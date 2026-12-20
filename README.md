# TechInsight

STAR UP のコーディング試験「AI 搭載型ナレッジベース TechInsight」の提出物。技術記事 1,000 件の一覧・作成・編集・削除と、自然言語によるセマンティック検索およびキーワード検索を提供する。

## v1

※ 提出の最低要件を満たす v1 と、より幅広い要件を想定した v2 がある。

事前にインストールが必要なものは Docker（Docker Compose v2）のみ

```
git clone https://github.com/toukubo/techinsight_test_toukubo.git
cd techinsight_test_toukubo
docker compose up --build
```

| URL | 内容 |
|---|---|
| http://localhost:3000 | 画面（記事の一覧・検索・作成・編集・削除） |
| http://localhost:8000/docs | API（Swagger UI） |

- 起動時に、マイグレーションと初期データ（`data/seed/articles.csv`、1,000 件）の取り込みが自動で実行される。手動の操作はない。
- 初回ビルドは、埋め込みモデル（約 700 MB）をイメージに同梱する時間がイメージダウンロードに加えてかかる。
  - イメージの大きさは、バックエンドが約 2 GB、フロントエンドが約 0.8 GB、PostgreSQL が約 0.5 GB 。
- 一覧とキーワード検索は、起動の直後からアクセス可能。
	- セマンティック検索は、ワーカーが全記事のベクトルを作り終えると 1,000 件すべてが対象になる。ワーカーの起動から約 30 秒で完了する（開発機での実測値）。それまでの間は、ベクトルを作成済みの記事だけが検索結果に出る。
- 実行時に外部への通信は行わない。API キーも不要。
- 動作を確認した環境は Apple Silicon の Mac（Docker Compose v5.1.2、OrbStack）。
  - x86-64（linux/amd64）向けのバックエンドのイメージも、ビルドと埋め込みモデルの読み込みを確認済み（Apple Silicon 上のエミュレーション）。

## システム操作方法（テストシナリオ例）

1. http://localhost:3000 を開く。記事が新しい順に 20 件表示される。
2. 検索欄に `how to manage state in React` と入力し、「セマンティック」で検索する。React の状態管理に関する記事が上位に出る。
3. 同じ検索語のまま、モードを「キーワード（英語）」に切り替える。語が一致する記事だけが出る。
4. 日本語で `データベースのクエリを速くする方法` と入力し、「セマンティック」で検索する。英語の記事が出る。
5. 記事を 1 件開き、「編集」で本文を別の話題（例: Kubernetes のデプロイ）に書き換えて保存する。「保存しました。数秒後に検索へ反映されます」と表示される。
6. 数秒待ってから `deploy to Kubernetes with no downtime` （この例の場合）で検索する。編集した記事が結果に出る。
7. 「記事を投稿」で記事を作成し、詳細の「削除」で削除する。削除した記事は、一覧と検索結果からすぐに消える。

## 検索の 2 つのモード

検索エンドポイント（`GET /search`）は、`mode=semantic`（セマンティック検索、既定）と `mode=keyword`（キーワード検索）の 2 つのモードを提供する。どちらも上位 10 件を返す。

- **セマンティック検索（`mode=semantic`）**
  - ローカルで実行する多言語の埋め込みモデル（`MongoDB/voyage-4-nano`）で、検索語と記事本文の意味の近さを比較する。日本語の検索語で英語の記事を検索できる。
  - 記事の作成・編集の後、非同期のワーカーがベクトルを更新する。検索への反映まで数秒の遅れがある。
  - 該当する記事がない検索語（例: `a recipe for sourdough bread`）でも、常に近い順の 10 件を返す。スコアによる足切りは行わない。
- **キーワード検索（`mode=keyword`）は英語専用**
  - PostgreSQL の英語全文検索（`to_tsvector('english', ...)` / `websearch_to_tsquery('english', ...)`）を使用する。
  - 配布データの記事本文は英語であり、PostgreSQL の既定のパーサは日本語を分かち書きしない。そのため、**日本語の検索語では 0 件が返る**（不具合ではなく仕様である）。日本語の検索語にはセマンティック検索を使用する。
  - 英語の語形変化（例: `optimizing queries` と `query optimization`）に一致する。インデックスは記事と同じトランザクションで更新されるため、編集直後の記事もすぐに検索へ反映される。
- **今後の拡張**: 日本語の記事をキーワード検索の対象にする段階では、PostgreSQL の拡張（`PGroonga` または `pg_bigm`）の導入で対応できるように設計されている。

## データ

- 配布 CSV の `published_at` にはタイムゾーンの指定がない。日本時間（JST、`+09:00`）として取り込む。画面と API も、日時を常に日本時間で扱う。
- 初期データは、`articles` テーブルが空のときだけ取り込む。再起動しても、画面から行った作成・編集・削除は残る。
- 初期データからやり直す場合は、次のコマンドでデータベースのボリュームを削除してから起動する。

```
docker compose down -v
docker compose up --build
```

## テスト

バックエンドの自動テストは 40 件ある。実際の PostgreSQL（アプリとは別のテスト用データベース）と、実物の埋め込みモデルに対して実行する。

```
docker compose --profile test run --rm test pytest
```

稼働中のアプリに対して API を一巡する確認用スクリプトもある（Python の標準ライブラリのみで動く）。

```
python3 scripts/crud_check.py     # 作成 → 取得 → 編集 → 検索 → 削除 → 取得
python3 scripts/search_check.py   # 4 つの検索語の結果を、2 つのモードで出力する
```

## ドキュメント

| ファイル | 内容 |
|---|---|
| [docs/db_design.md](docs/db_design.md) | 簡易 DB 設計書。テーブル、インデックス、初期データの取り込み、日時の扱い |
| [docs/api_design.md](docs/api_design.md) | 簡易 API 設計書。詳細は [docs/api.html](docs/api.html)（ReDoc）と [docs/openapi.json](docs/openapi.json) |
| [docs/implementation_notes.md](docs/implementation_notes.md) | 実装内容の説明（UI/UX、DB、チーム開発、保守・拡張性、その他の 5 つの観点） |
| [docs/architecture.md](docs/architecture.md) | 設計の判断と理由、ディレクトリ構成、想定する規模ごとの変更点 |
| [docs/requirements.md](docs/requirements.md) | 要件と機能の一覧、実装しなかった機能とその理由、導入を検討する条件 |
| [docs/test_list.md](docs/test_list.md) | テストの一覧、書かなかったテストとその理由、画面の確認手順 |

## ディレクトリ

```
backend/      FastAPI（Python 3.12）。API、埋め込みワーカー、マイグレーション、CSV の取り込み、テスト
frontend/     Next.js（TypeScript / React）
data/seed/    配布された articles.csv。イメージには含めず、Compose が読み取り専用でマウントする
docs/         設計書と説明
scripts/      稼働中のアプリに対する確認用スクリプト
compose.yaml  db / migrate / api / worker / frontend の 5 つのサービス
```

## 制限事項

- 手元の閉じた環境での利用を前提としている。ログインと権限の確認はなく、画面に接続できる人は誰でも記事を変更できる。
- データベースのパスワードは `compose.yaml` に記載した固定値である。データベースのポートはホストに公開していない。
- キーワード検索は英語専用である（上記）。
- 画面は PC のブラウザを対象としている。

## AI を利用した範囲

独自に開発したハーネスで作業手順と確認結果を管理し、生成 AI をコパイロットとして利用した。設計案の比較、実装、テスト、動作検証、文書作成の一部を AI に依頼した。[実装内容の説明](docs/implementation_notes.md#開発時の-ai-利用)に、判断と作業の分担を記載した。

## v2（追加提出）

**採点対象は `main` ブランチの v1（タグ `v1.0`）である。** v2 は、記事の保存と検索を疎結合化した追加実装である。データ基盤でのパイプライン処理や、データ量の増加への対応を想定している。PostgreSQL に保存された記事の変更を CDC ワーカーが読み取り、LanceDB に反映する。キーワード検索とセマンティック検索の両方がこの反映を待つため、保存直後は記事の詳細と検索結果が異なる場合がある。

### v2 の起動方法

v1 と v2 は同じポートを使うため、v1 が起動中なら v1 のディレクトリで `docker compose stop` を実行する。次に、v1 と v2 でデータベースを分けるため、リポジトリの親ディレクトリから別名のフォルダにクローンする。

```sh
git clone https://github.com/toukubo/techinsight_test_toukubo.git techinsight-v2
cd techinsight-v2
git switch v2 && docker compose up --build
```

[画面](http://localhost:3000)と[記事 API](http://localhost:8000/docs)の URL は v1 と同じである。v2 の[検索 API](http://localhost:8001/docs) はポート 8001 で動作する。初回はワーカーが記事を取り込むまで検索結果が空になることがある。

- [v1.0 と v2.0 の差分](https://github.com/toukubo/techinsight_test_toukubo/compare/v1.0...v2.0)
- [v2 の設計と 10 万件での計測結果](https://github.com/toukubo/techinsight_test_toukubo/blob/v2/docs/v2_architecture.md)
- [34 問で比較した v1・v2 の検索評価](https://github.com/toukubo/techinsight_test_toukubo/blob/v2/docs/search_evaluation.md)
- [v2 の未対応事項と、v2 に追従していない資料](https://github.com/toukubo/techinsight_test_toukubo/blob/v2/README.md#v2-の未対応事項とv2-に追従していない資料)
