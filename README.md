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
