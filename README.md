# techinsight_test_toukubo

STAR UP のコーディング試験「AI 搭載型ナレッジベース TechInsight」の実装用 repo (下書き。提出前に書き直す)。

## folder の案

```
backend/      FastAPI (Python)
frontend/     Next.js (TypeScript / React)
data/seed/    提供された articles.csv を置く場所。image の build には含めず、compose が mount する
docs/         簡易 DB 設計書・簡易 API 設計書・設計の説明
compose.yaml  docker compose up で DB・API・画面が起動する
```

## 検索仕様の補足（第一版・提出前に調整）

検索エンドポイントは `mode=semantic`（意味検索）と `mode=keyword`（キーワード検索）の 2 モードを提供する。

- **キーワード検索（`mode=keyword`）は英語専用（v1）**
  - PostgreSQL の英語全文検索（`to_tsvector('english', ...)` / `websearch_to_tsquery('english', ...)`）を使用している。
  - 配布データ（`data/seed/articles.csv`）の記事本文は英語であり、PostgreSQL 既定のパーサは日本語を分かち書きしない。そのため、**キーワード検索で日本語クエリを入力した場合は 0 件が返る**（不具合ではなく仕様）。
  - 英語の語形変化（例: `optimizing queries` と `query optimization`）に一致し、記事と同一トランザクションでインデックスを更新するため、編集直後の記事も即時に検索へ反映される。
- **日本語クエリには意味検索（`mode=semantic`）を使用する**
  - ローカル実行する多言語埋め込みモデル（`MongoDB/voyage-4-nano`）により、日本語クエリから英語記事を検索できる。
  - 記事の作成・編集後は非同期ワーカーがベクトルを更新するため、検索への反映まで数秒の遅延が生じる。
- **今後の拡張**
  - 日本語記事を対象にキーワード検索を行う段階では、PostgreSQL の拡張（`PGroonga` または `pg_bigm`）の導入を想定している。

