# 実装内容の説明（5 つの観点）

試験要項が求める 5 つの観点（UI/UX、DB、チーム開発、保守・拡張性、その他）ごとに、実装した内容と判断の理由をまとめる。各項目の末尾に、詳細を記載した設計書またはコードの場所を示す。

## 1. UI/UX

- 画面は 1 つにまとめた。記事の一覧、検索、詳細表示、作成・編集・削除を同じ画面で行い、詳細とフォームはモーダルで開く。一覧の位置（ページ、カテゴリの絞り込み）を保ったまま操作できる。（[ArticleListView.tsx](../frontend/src/views/article-list/ArticleListView.tsx)）
- 検索は 1 つの入力欄で、セマンティックとキーワードの 2 つのモードを切り替える。同じ検索語で 2 つのモードの結果を比較できる。キーワードのモード名は「キーワード（英語）」と表示し、対象言語を画面上で示した。（[SearchBox.tsx](../frontend/src/features/article-search/SearchBox.tsx)、[architecture.md 1-8.](architecture.md)）
- 保存後は「保存しました。数秒後に検索へ反映されます」と固定の案内文を表示する。検索への反映が非同期であることを、編集者に正確に伝えるためである。（[architecture.md 1-7.](architecture.md)）
- 検索結果の `score` はパーセントで表示しない。コサイン類似度は確率ではなく、「87%」のような表示は関連度の割合と誤解されるためである。（[architecture.md 1-9.](architecture.md)）
- 日時は、ブラウザのタイムゾーンによらず常に日本時間で表示する。配布 CSV と同じ時刻が表示される。（[datetime.ts](../frontend/src/shared/lib/datetime.ts)、[db_design.md「日時のタイムゾーン」](db_design.md)）
- フォームに日時の入力欄は置かない。公開日時はサーバーが設定するため、入力項目が減り、日時の形式による入力エラーも発生しない。（[architecture.md 1-11.](architecture.md)）
- 削除は確認の表示を挟み、元に戻せないことを明示する。入力エラーは項目ごとに表示し、該当する入力欄と関連付けている（`aria-invalid` / `aria-describedby`）。0 件のときは「該当する記事はありません」と表示する。（[ArticleDetailModal.tsx](../frontend/src/features/article-detail/ArticleDetailModal.tsx)、[ArticleFormModal.tsx](../frontend/src/features/article-form/ArticleFormModal.tsx)）

## 2. DB

- テーブルは `articles`（記事）と `article_embeddings`（ベクトル）の 2 つである。ベクトルを記事と別のテーブルに置くことで、ベクトルの作り直しが記事の行をロックしない。（[db_design.md](db_design.md)、[requirements.md 4-2.](requirements.md)）
- 本文の変更検出は、PostgreSQL の生成列（`content_hash`）で行う。CSV 取り込みと API のどちらから書き込んでも同じ規則でハッシュが更新され、アプリ側の更新漏れが起きない。（[architecture.md 1-5.](architecture.md)）
- ベクトルは記事 ID ごとに 1 件持つ。配布データには本文が同一の記事があるが、片方の編集・削除がもう片方に影響しないよう、行を分けた。（[requirements.md「配布データの解釈」](requirements.md)）
- 一覧は `(published_at DESC, id DESC)` のインデックスで 1 ページ分のみを読む。キーワード検索は生成列 `search_tsv` の GIN インデックスを使う。（[db_design.md](db_design.md)、[architecture.md 1-11.](architecture.md)）
- セマンティック検索はインデックスなしの全件比較とした。1 万行で DB 実行時間の中央値は 21.0 ms であり、常に正確な上位 10 件を返す。DB の検索時間が 100 ms を超える規模（比例計算で約 4.8 万件）では、v2 の構成に切り替える。（[architecture.md 1-12.](architecture.md)）
- 日時は、取り込みと API の 2 つの経路のどちらでも、タイムゾーン付きにしてから保存する。この規則がないと、同じテーブルに 9 時間ずれた記事が混ざる。（[db_design.md「日時のタイムゾーン」](db_design.md)）
- 初期データは `articles` が空のときだけ取り込む。再起動しても、画面からの編集・削除は残る。取り込みは 1 つのトランザクションで行い、不正な行が 1 行でもあれば 1 件も保存しない。（[seed.py](../backend/app/seed.py)、[db_design.md「初期データの取り込み」](db_design.md)）

## 3. チーム開発

- バックエンドは 4 層（`domain` / `application` / `infrastructure` / `presentation`）、フロントエンドは Feature-Sliced Design に分け、依存の方向を固定した。変更する場所が層と機能で決まるため、担当を分けやすい。（[architecture.md 2.](architecture.md)）
- 検索のモジュールは、記事書き込みのコードをインポートしない。検索の担当と記事管理の担当が互いのコードに触れずに変更でき、v2 では検索のディレクトリだけを別サービスへ切り出せる。（[architecture.md 2.](architecture.md)）
- DB 設計書と API 設計書を、担当間で共有する契約とした。API の詳細は実装から生成した OpenAPI 定義であり、提出前に、実際の DB と稼働中の API に対して設計書との差分がないことを確認した。（[db_design.md](db_design.md)、[api_design.md](api_design.md)、[openapi.json](openapi.json)）
- 検索のレスポンスは、v2 のストアが保持できる 7 項目に最初から固定した。フロントエンドは v1 と v2 のどちらに対しても同じコードで動く。（[architecture.md 1-9.](architecture.md)）
- 環境は `docker compose up` の 1 回で再現できる。マイグレーション、初期データの取り込み、モデルの同梱までを含み、開発者ごとの手作業がない。（[compose.yaml](../compose.yaml)、[README.md](../README.md)）
- 設計上の判断は、決定事項・理由・許容事項・見直す条件の形で記録した。後から参加した人が、なぜその形なのかを設計書から追える。（[architecture.md 1.](architecture.md)）
- AI の利用: コミットに `Co-Authored-By` 行は付けない。AI を利用した範囲は、v2 の完成時に README と本書に記載する。（[architecture.md 1-3.](architecture.md)、[README.md](../README.md)）

## 4. 保守・拡張性

- ベクトル生成が止まっても、記事の作成・編集は成功する。影響する範囲は検索への反映のみである。（[architecture.md 1-1.](architecture.md)）
- ワーカーはイベントではなく状態の比較（ベクトル未作成、または本文のハッシュ不一致）で対象を抽出する。停止しても、再開時に同じ条件で未反映の記事を検出するため、取りこぼしがなく、再実行用のテーブルも要らない。（[embedding_worker.py](../backend/app/embedding_worker.py)、[db_design.md「操作ごとのデータ更新」](db_design.md)）
- 埋め込みモデルはリビジョンを固定し、Docker イメージに同梱した。実行時に外部へ通信せず、同じモデルが常に使われる。（[architecture.md 1-4.](architecture.md)、[architecture.md 1-10.](architecture.md)）
- 規模ごとの見積もり（1,000 件、1 万件、100 万件）と、構成を切り替える条件を設計書に記載した。各項目に、切り替えるきっかけとなる数値または出来事を示している。（[architecture.md 4.](architecture.md)）
- v2（追加提出）は、同じ URL と同じ JSON のまま、変更の検出を WAL からの CDC へ、ベクトルの格納先を LanceDB へ、検索を独立したサービスへ置き換える構成である。（[architecture.md 3.](architecture.md)）
- 書き込みの多いサービスでは、全件のベクトルの作り直しが記事の DB と資源を競合する。この理由から、v2 の構成は比較的早い段階で採用する方がよいと考える。（[requirements.md 4-2.](requirements.md)）
- 実装しなかった機能は、省いた理由、v1 での代わり、導入を検討する条件を表にまとめた。（[requirements.md 4.](requirements.md)）

## 5. その他

- 自動テストは 40 件あり、実 PostgreSQL（アプリとは別のテスト用データベース）と実物の埋め込みモデルに対して実行する。DB の mock は使わない。（[test_list.md](test_list.md)）
- 書かなかったテストも、その理由とともに一覧に記載した。（[test_list.md](test_list.md)）
- 埋め込みモデルは、配布された本文を用いて 4 つのモデルを比較して選んだ。英語・日本語の各 40 問で、上位 10 件のテーマの一致を数えた。日本語の検索語で英語の記事を検索できる。（[architecture.md 1-4.](architecture.md)）
- 実測値と見積もりを区別して記載した。v1 では 1 万件の検証データによる計測は行っていない。件数を増やした計測は、v2 の構成を実装した後に約 10 万件で行う。（[architecture.md 4-1.](architecture.md)、[architecture.md 1-12.](architecture.md)）
- キーワード検索は英語専用である。日本語の検索語では 0 件が返る。日本語の検索語にはセマンティック検索を使う。（[README.md](../README.md)、[architecture.md 1-8.](architecture.md)）
- 手元の閉じた環境での利用を前提としている。ログインはなく、DB のパスワードはリポジトリに含まれる。外部へ公開する前に、認証と権限の確認が必要である。（[requirements.md 4.](requirements.md)）
- 検索結果を人が読んで確認するスクリプトと、作成・編集・削除が検索へ反映されることを確認するスクリプトを用意した。（[search_check.py](../scripts/search_check.py)、[crud_check.py](../scripts/crud_check.py)）
