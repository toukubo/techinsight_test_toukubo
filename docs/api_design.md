# API 設計

対象: TechInsight API 1.0.0

## エンドポイント一覧

| メソッド | パス | 概要 | 成功時のステータスコード |
|---|---|---|---|
| `GET` | `/articles` | 記事一覧を新着順で取得する | `200` |
| `POST` | `/articles` | 記事を作成する | `201` |
| `GET` | `/articles/{article_id}` | 記事を 1 件取得する | `200` |
| `PATCH` | `/articles/{article_id}` | 指定されたフィールドのみ更新する | `200` |
| `DELETE` | `/articles/{article_id}` | 記事を削除する | `204` |
| `GET` | `/search` | 記事を検索する | `200` |

## 共通事項

- 日時の形式: `ArticleCreate.published_at` および `ArticleOut.published_at` / `SearchResult.published_at` は ISO 8601 の日時文字列である。レスポンスの `published_at` は常に `+09:00` オフセット付きで返す。リクエストで指定する場合はオフセット（例: `+09:00`）が必須であり、オフセットが無い値は `422` となる (architecture.md 1-11.)。
- カテゴリ: `"AI/ML"` / `"Backend"` / `"Frontend"` / `"DevOps"` の 4 値をとる。
- 省略と `null`: 型に `| null` が付くフィールドやパラメータは省略できる。`ArticleUpdate` では `null` を送っても「送られていない」と同じ扱いになる。
- エラーの形: `ErrorMessage`（`404` など、`detail` が文字列のエラー本文）と `HTTPValidationError`（`422`、FastAPI 標準のバリデーションエラー）の 2 つのみ。

## 詳細

パラメータ、リクエストボディ、レスポンスの各フィールドは、実装から機械的に生成した次の 2 ファイルに記載する。

| ファイル | 内容 |
|---|---|
| [`api.html`](api.html) | ReDoc の画面。クローン後にブラウザで開く。 |
| [`openapi.json`](openapi.json) | OpenAPI 3.1 の定義。FastAPI がコードから生成したもの。 |

起動中は、同じ内容を API の `/docs`（Swagger UI）でも確認できる。上記のapi.htmlはredocという類似の別ツールで静的ファイルとして生成したものです。htmlをダブルクリックでブラウザで開きます。

再生成の手順（`backend/` のイメージ内で定義を出力し、HTML を作り直す）:

```
docker run --rm --network none techinsight-backend:probe python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2, ensure_ascii=False))" > docs/openapi.json
npx @redocly/cli build-docs docs/openapi.json -o docs/api.html
```
