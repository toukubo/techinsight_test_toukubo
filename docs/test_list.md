# テスト一覧

2026-12-19 時点。back end の自動テストは 40 件。all passed(`40 passed`)。

テストは docker compose 上で稼働中の実 PostgreSQL(pgvector image )を対象にしている。データベースの mock は使わない。アプリのデータベース `techinsight` には触れず、テスト専用のデータベース `techinsight_test` 環境を作成して実施。各テストの前に `articles` を空にし、id の採番も最初に戻す(`backend/tests/conftest.py`)。ベクトルを使うテストは、docker image に入っている実物の埋め込みモデルで動く。

## 1. 書いたテスト

### 1-1. CSV の取り込み(`backend/tests/test_seed.py`、3 件)

| テスト | 守っていること |
|---|---|
| `test_seed_twice_keeps_1000_rows` | 取り込みを 2 回実行しても 1,000 件のまま。2 回目は何も入れない(再起動で画面からの編集が消えない) |
| `test_seed_bad_date_saves_nothing` | 日付の壊れた行が 1 つあれば、その行番号を出して止まり、1 件も保存しない(全体が 1 つの transaction) |
| `test_next_id_after_seed_is_1001` | CSV の id を保ったまま取り込んだ後、次に作る記事の id は 1001 になる(採番を CSV の後ろに進めている) |

この 3 件を選んだ理由: `docker compose up` を 2 回実行する、画面から記事を 1 件作る、という操作は利用者が最初に行う。そこで起きやすい不具合(件数の重複、途中まで保存された状態、id の衝突)を先に防ぐ。`COPY`、`ON CONFLICT`、id の採番の動きは実際の PostgreSQL でしか確かめられないため、mock は使わない。

### 1-2. 埋め込み worker(`backend/tests/test_worker.py`、4 件)

| テスト | 守っていること |
|---|---|
| `test_round_fills_missing_vectors` | ベクトルのない記事を worker の 1 巡で埋める。次の巡では何もしない |
| `test_body_edit_rebuilds_one_vector` | 本文を編集した記事だけベクトルを作り直す。同じ本文を持つ別の記事のベクトルは変わらない |
| `test_author_edit_rebuilds_nothing` | 本文以外(著者)の編集ではベクトルを作り直さない |
| `test_delete_removes_vector` | 記事を消すとそのベクトルも消える。同じ本文を持つ別の記事のベクトルは残る |

### 1-3. 記事 API(`backend/tests/test_articles_api.py`、21 件)

| テスト | 守っていること |
|---|---|
| `test_list_total_counts_all_pages` | `total` は今のページの件数ではなく、条件に合う全件の数 |
| `test_list_is_newest_first_and_larger_id_first_at_the_same_time` | 一覧は `published_at` の新しい順。同じ時刻なら id の大きい順(順序が毎回同じ) |
| `test_list_per_page_is_20_by_default` | `per_page` を省くと 20 件 |
| `test_list_page_2_has_the_rest` | ページを進めても記事の重複や抜けがない |
| `test_list_per_page_100_is_allowed_and_101_is_422` | `per_page` の上限は 100。101 は 422 |
| `test_list_category_filter` | `category` を指定すると、そのカテゴリの記事だけが返り、`total` もその件数になる |
| `test_list_unknown_category_is_422` | 4 つ以外のカテゴリでの絞り込みは 422(黙って 0 件にしない) |
| `test_detail_returns_the_article` | 詳細は本文の全文を返す。作成時の応答と同じ内容 |
| `test_detail_unknown_id_is_404` | 存在しない id の詳細は 404 |
| `test_create_without_published_at_sets_now_in_jst` | `published_at` を省くと、作成した時刻が `+09:00` 付きで入る |
| `test_create_keeps_a_time_with_an_offset` | offset 付きの時刻は同じ瞬間として保存され、応答は常に `+09:00` で表す |
| `test_create_time_without_offset_is_422` | offset のない時刻は 422。記事は作られない(時刻を推測しない) |
| `test_create_unknown_category_is_422` | 4 つ以外のカテゴリでの作成は 422。記事は作られない |
| `test_create_empty_title_is_422` | 空のタイトルは 422 |
| `test_update_changes_only_the_sent_fields` | PATCH は送った項目だけを変える。他の項目はそのまま |
| `test_update_never_changes_published_at` | 編集で `published_at` は変わらない。client が送っても無視する |
| `test_update_unknown_id_is_404` | 存在しない id の更新は 404 |
| `test_update_unknown_category_is_422` | 4 つ以外のカテゴリへの更新は 422。記事は変わらない |
| `test_delete_then_detail_is_404` | 削除の後、詳細は 404 になり、一覧の `total` も減る |
| `test_delete_unknown_id_is_404` | 存在しない id の削除は 404 |
| `test_create_after_the_import_gets_the_id_1001` | CSV を取り込んだ後に API で作った記事の id は 1001(CSV の id と衝突しない) |

### 1-4. 検索 API(`backend/tests/test_search_api.py`、12 件)

`test_each_result_has_the_7_fields_and_no_other` は semantic と keyword の 2 つのモードで 1 回ずつ動くので、2 件と数える。

| テスト | 守っていること |
|---|---|
| `test_each_result_has_the_7_fields_and_no_other`(semantic) | 検索結果の 1 件は 7 項目だけを持つ。本文の全文は返さない |
| `test_each_result_has_the_7_fields_and_no_other`(keyword) | 同上。2 つのモードで応答の形が同じ |
| `test_snippet_is_the_first_200_characters_of_the_body` | `snippet` は本文の先頭 200 文字 |
| `test_semantic_is_the_default_mode_and_orders_by_score` | `mode` を省くと semantic。`score` の大きい順に並び、score による足切りはない。データベースの速度についての質問で、PostgreSQL の記事が 1 位になる |
| `test_semantic_does_not_find_an_article_with_no_vector_yet` | ベクトルがまだない記事は semantic 検索に出ない(エラーにもならない) |
| `test_keyword_orders_by_score` | keyword は `score` の大きい順。タイトルにある語は本文にある語より重い |
| `test_at_most_10_results` | 12 件が当たっても、返すのは 10 件まで |
| `test_keyword_finds_another_form_of_the_words` | 本文が "Query optimization" の記事を、"optimizing queries" で見つける(英語の語形と語順の違いを吸収する) |
| `test_keyword_with_a_japanese_query_finds_nothing` | keyword に日本語の query を渡すと 0 件(エラーにならない) |
| `test_unknown_mode_is_422` | 2 つ以外の `mode` は 422 |
| `test_empty_query_is_422` | 空の `q` は 422 |
| `test_search_does_not_import_the_code_that_writes_articles` | 検索の module は、記事を書き込む code(記事の repository、use case、worker、取り込み)を import しない。検索を別の service に切り出せる境界を守る |

## 2. 今回実装しなかったが、プロダクションレベルで追加すべきテスト

| テスト | 書かなかった理由 |
|---|---|
| 画面の自動テスト(Playwright で 一覧 → 検索 → 詳細 → 投稿 → 編集 → 削除) | install と保守の手間に対して、v1 の画面は 1 枚で操作も少ない。手動確認を 4. のシナリオとして残した |
| 検索の品質(決めた query に対して、上位に主題の合う記事が来るか) | 閾値を決める根拠になる評価がまだない。v1 では `scripts/search_check.py` の出力を人が読む。評価の後に 1 件を足す予定 |
| 同時に多数の書き込み(同じ記事への PATCH が重なる、worker の巡回中の編集) | v1 は書き込む人が少ない想定で、排他の仕組みを入れていない。後から来た更新が勝つ。worker は本文の hash を比べ直すので、巡回中に編集された記事は次の巡で作り直される |
| 多数の利用者による負荷テスト | 作っていない。v1 の規模(1,000 件、想定 1 万件)では、件数による計測で判断が変わらない。件数を増やした計測は、v2 の構成を実装した後に約 10 万件で行う(`docs/architecture.md` 1-12.) |
| token の上限より長い本文 | 上限(1,024 token)で切ってから埋め込む実装はあるが、提供された CSV の本文は最も長いもので 334 文字(45 語)で、切られる記事がない |
| worker が巡回の途中で止まる | ベクトルは batch ごとに保存し、次の巡で残りを拾う作りだが、途中で process を止めるテストは仕組みが大きくなる。4 件の worker のテストは「足りないベクトルを次の巡で埋める」ことまでを守る |
| 2 つ以上の worker を同時に動かす | compose の worker は 1 つ。増やす場合は行の lock が要る |
| migration を戻す(downgrade) | migration は 1 つだけで、v1 では戻す運用をしない |
| スマートフォンの幅での画面 | 手でも確認していない。対象は PC の browser |
| CORS(許可していない origin からの呼び出し) | 設定は 1 行(`http://localhost:3000` のみ)で、FastAPI の middleware に任せている |
| 壊れた CSV の他の形(列の不足、重複した id、空のタイトル) | 列の不足と空のタイトルは `read_rows` で `BadRow` になり、日付の壊れた行と同じく全体を保存しない。一方、重複した id は `read_rows` で止めず、`INSERT ... ON CONFLICT (id) DO NOTHING` で重複分を飛ばして残りを保存する |

## 3. test run 

repo の root で実行する。データベースの container が起動していなければ、一緒に起動する。

```
docker compose --profile test run --rm test pytest
```

1 つの file だけ実行する場合:

```
docker compose --profile test run --rm test pytest tests/test_search_api.py
```

テストの code を変えた後は、image を作り直す。

```
docker compose --profile test build test
```

動いているアプリに対して API を一巡する確認用の script もある(Python の標準 library のみ)。

```
python3 scripts/crud_check.py     # 作成 → 取得 → 編集 → 検索 → 削除 → 取得
python3 scripts/search_check.py   # 決めておいた 4 つの query の検索結果を出す
```

## 4. 画面の確認シナリオ(手動)

画面の自動テストはない。2026-12-19 に `http://localhost:3000` で次の手順を手で行い、問題がないことを確認した。操作のたびにページを再読み込みして、表示がデータベースの状態と合うことを見る。

1. 一覧を開く。記事が新しい順に 20 件出る。
2. 「次へ」で 2 ページ目に進み、「前へ」で戻る。
3. 「カテゴリ」で 1 つ選ぶ。そのカテゴリの記事だけになり、1 ページ目に戻る。
4. 「記事を投稿」から記事を 1 件作る。form が閉じ、一覧の先頭にその記事が出る。
5. その記事のタイトルを押して詳細を開く。本文の全文が出る。
6. 「編集」で本文を変えて保存する。詳細と一覧に変更が出る。
7. 数秒待ってから、変えた本文の語で検索する。その記事が出る。
8. 「削除」を押し、確認で「削除する」を選ぶ。一覧からその記事が消える。
