"use client";

import { useEffect, useState } from "react";
import { PER_PAGE, fetchArticles } from "@/entities/article/api";
import type { ArticleList, SearchMode } from "@/entities/article/types";
import { SearchBox } from "@/features/article-search/SearchBox";
import { SearchResults } from "@/features/article-search/SearchResults";
import { formatInTokyo } from "@/shared/lib/datetime";
import styles from "./ArticleListView.module.css";

type State =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; data: ArticleList };

export function ArticleListView() {
  const [page, setPage] = useState(1);
  const [state, setState] = useState<State>({ status: "loading" });
  // The search text that was sent. Empty: the list is shown.
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<SearchMode>("semantic");

  useEffect(() => {
    let cancelled = false;
    fetchArticles(page)
      .then((data) => {
        if (!cancelled) setState({ status: "ready", data });
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setState({
            status: "error",
            message: error instanceof Error ? error.message : String(error),
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [page]);

  const goTo = (next: number) => {
    setState({ status: "loading" });
    setPage(next);
  };

  const total = state.status === "ready" ? state.data.total : 0;
  const lastPage = Math.max(1, Math.ceil(total / PER_PAGE));

  return (
    <main className={styles.main}>
      <h1>TechInsight</h1>

      <SearchBox mode={mode} onSearch={setQuery} onModeChange={setMode} />

      {query !== "" && (
        <SearchResults key={`${mode}:${query}`} q={query} mode={mode} />
      )}

      {query === "" && state.status === "loading" && <p>読み込み中…</p>}
      {query === "" && state.status === "error" && (
        <p className={styles.error}>
          記事を取得できませんでした（{state.message}）
        </p>
      )}

      {query === "" && state.status === "ready" && (
        <>
          <p>
            全 {total} 件（{page} / {lastPage} ページ）
          </p>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>タイトル</th>
                <th>著者</th>
                <th>カテゴリ</th>
                <th>公開日時</th>
              </tr>
            </thead>
            <tbody>
              {state.data.items.map((article) => (
                <tr key={article.id}>
                  <td>{article.title}</td>
                  <td>{article.author}</td>
                  <td>{article.category}</td>
                  <td className={styles.time}>
                    {formatInTokyo(article.published_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <nav className={styles.pager}>
            <button onClick={() => goTo(page - 1)} disabled={page <= 1}>
              前へ
            </button>
            <button onClick={() => goTo(page + 1)} disabled={page >= lastPage}>
              次へ
            </button>
          </nav>
        </>
      )}
    </main>
  );
}
